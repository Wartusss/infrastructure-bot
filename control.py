from __future__ import annotations
 
import html
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
 
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    ChatMemberUpdated,
)
from telegram.constants import ChatType, ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
    ChatMemberHandler,
)
 
BOT_TOKEN = ""
 
ADMIN_CHAT_ID = 
 
TARGET_CHAT_IDS = [ADMIN_CHAT_ID]
 
ADMIN_IDS = []
 
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APPLICATIONS_FILE = os.path.join(BASE_DIR, "messages.json")
THREADS_FILE = os.path.join(BASE_DIR, "threads.json")
BLOCKED_FILE = os.path.join(BASE_DIR, "blocked.json")
 
applications: List[Dict[str, Any]] = []
thread_map = {}
blocked_user_ids = set()
 
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
 
def now_hm() -> str:
    return datetime.now().strftime("%d.%m.%Y %H:%M")
 
 
def load_applications():
    if os.path.exists(APPLICATIONS_FILE):
        try:
            with open(APPLICATIONS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
 
                if isinstance(data, list):
                    return data
 
        except Exception as e:
            print(f"Error loading applications: {e}")
 
    return []
 
 
def save_applications():
    try:
        with open(APPLICATIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(
                applications,
                f,
                ensure_ascii=False,
                indent=2
            )
 
    except Exception as e:
        print(f"Error saving applications: {e}")
 
 
def load_threads():
    global thread_map
 
    thread_map = {}
 
    if not os.path.exists(THREADS_FILE):
        return
 
    try:
        with open(THREADS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
 
        if not isinstance(data, list):
            return
 
        for rec in data:
            try:
                key = (
                    rec["chat_id"],
                    rec["message_id"]
                )
 
                thread_map[key] = {
                    "user_id": rec["user_id"],
                    "app_id": rec.get("app_id", -1)
                }
 
            except Exception:
                continue
 
    except Exception as e:
        print(f"Error loading threads: {e}")
 
 
def save_threads():
    try:
        data = []
 
        for (chat_id, message_id), info in thread_map.items():
 
            data.append({
                "chat_id": chat_id,
                "message_id": message_id,
                "user_id": info["user_id"],
                "app_id": info.get("app_id", -1)
            })
 
        with open(THREADS_FILE, "w", encoding="utf-8") as f:
            json.dump(
                data,
                f,
                ensure_ascii=False,
                indent=2
            )
 
    except Exception as e:
        print(f"Error saving threads: {e}")
 
 
def load_blocked():
    global blocked_user_ids
 
    blocked_user_ids = set()
 
    if not os.path.exists(BLOCKED_FILE):
        return
 
    try:
        with open(BLOCKED_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
 
        if isinstance(data, list):
            blocked_user_ids = set(
                int(x)
                for x in data
                if str(x).isdigit()
            )
 
    except Exception as e:
        print(f"Error loading blocked users: {e}")
 
 
def save_blocked():
    try:
        with open(BLOCKED_FILE, "w", encoding="utf-8") as f:
            json.dump(
                sorted(list(blocked_user_ids)),
                f,
                ensure_ascii=False,
                indent=2
            )
 
    except Exception as e:
        print(f"Error saving blocked users: {e}")
 
 
applications = load_applications()
 
load_threads()
 
load_blocked()
 
def next_app_id(user_id: int) -> int:
    user_apps = [a for a in applications if a.get("user_id") == user_id]
    if not user_apps:
        return 1
    return max(int(app.get("app_id", 0)) for app in user_apps) + 1
 
def register_thread_message(
    chat_id: int,
    message_id: int,
    user_id: int,
    app_id: Optional[int] = None
) -> None:
 
    thread_map[(chat_id, message_id)] = {
        "user_id": user_id,
        "app_id": app_id if app_id is not None else -1
    }
 
    save_threads()
 
def lookup_thread_info_by_reply(
    chat_id: int,
    message_id: int
) -> Tuple[Optional[int], Optional[int]]:
 
    rec = thread_map.get((chat_id, message_id))
 
    if not rec:
        return None, None
 
    uid = rec.get("user_id")
    app_id = rec.get("app_id", -1)
 
    return uid, (
        app_id
        if isinstance(app_id, int) and app_id > 0
        else None
    )
 
def last_group_anchor_for_user(
    user_id: int
) -> Optional[int]:
 
    for (chat_id, message_id), info in reversed(
        list(thread_map.items())
    ):
 
        if (
            chat_id == ADMIN_CHAT_ID
            and info.get("user_id") == user_id
        ):
            return message_id
 
    return None
 
def find_applications_by_user(user_id: int) -> List[Dict[str, Any]]:
    return [a for a in applications if a.get("user_id") == user_id]
 
def find_application_by_id(app_id: int, user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    for a in applications:
        if int(a.get("app_id", 0)) == app_id:
            if user_id is None or a.get("user_id") == user_id:
                return a
    return None
 
 
BUILDINGS = [
    "Червоний корпус",
    "Жовтий корпус",
    "Корпус факультету фізики",
    "Корпус факультету соціології та кібернетики",
    "Корпус ННІ міжнародних відносин та ННІ журналістики",
    "Корпус механіко-математичного факультету",
    "Корпус факультету радіофізики, електроніки та комп’ютерних систем та ННІ високих технологій",
    "Корпус фізичного факультету",
    "Корпус географічного факультету",
    "Корпус економічного факультету",
    "Корпус ННІ \"Інститут геології\"",
    "Корпус факультету психології",
    "Корпус ННЦ «Інститут біології та медицини»",
    "Корпус хімічного факультету",
    "Корпус факультету інформаційних технологій",
    "Корпус військового інституту",
    "Корпус Інституту післядипломної освіти",
    "Корпус Інституту управління державної охорони України",
    "Корпус ННІ публічного управління та державної служби",
]
 
def building_list_text() -> str:
    rows = [f"{i+1}. {name}" for i, name in enumerate(BUILDINGS)]
    rows.append(f"{len(BUILDINGS)+1}. Інше (вказати)")
    return "📍 *Оберіть корпус зі списку (введіть номер або назву):*\n\n" + "\n".join(rows)
 
def parse_building_input(user_text: str) -> Tuple[Optional[str], bool]:
    t = user_text.strip()
    if t.lower() in ("інше", "інше (вказати)"):
        return (None, True)
    if t.isdigit():
        idx = int(t)
        if 1 <= idx <= len(BUILDINGS):
            return (BUILDINGS[idx-1], False)
        elif idx == len(BUILDINGS) + 1:
            return (None, True)
        else:
            return (None, False)
    for name in BUILDINGS:
        if t.lower() == name.lower():
            return (name, False)
    return (None, False)
 
 
POST_ACTION = 100
 
CHOOSING_CATEGORY = 0
 
CORP_BUILDING = 1
CORP_BUILDING_CUSTOM = 2
CORP_FLOOR = 3
CORP_ROOM_TYPE = 4
CORP_ROOM_TYPE_CUSTOM = 5
CORP_PROBLEM_TYPE = 6
CORP_PROBLEM_TYPE_CUSTOM = 7
CORP_DESCRIPTION = 8
CORP_PHOTO_CONFIRM = 9
CORP_PHOTO_RECEIVE = 10
CORP_FULL_NAME = 11
CORP_CONFIRM = 12
 
DORM_NUMBER = 20
DORM_ROOM_TYPE = 21
DORM_ROOM_TYPE_CUSTOM = 22
DORM_ROOM_NUMBER = 23
DORM_CORRIDOR_SCOPE = 24
DORM_BLOCK_ROOMS = 25
DORM_CORRIDOR_FLOOR = 26
DORM_KITCHEN_FLOOR = 27
DORM_PROBLEM_TYPE = 28
DORM_PROBLEM_TYPE_CUSTOM = 29
DORM_DESCRIPTION = 30
DORM_PHOTO_CONFIRM = 31
DORM_PHOTO_RECEIVE = 32
DORM_FULL_NAME = 33
DORM_CONFIRM = 34
 
OTHER_PLACE = 40
OTHER_DESCRIPTION = 41
OTHER_PHOTO_CONFIRM = 42
OTHER_PHOTO_RECEIVE = 43
OTHER_FULL_NAME = 44
OTHER_CONFIRM = 45
 
SUP_SELECT_APP = 110
SUP_ENTER_TEXT = 111
 
FEEDBACK_INPUT = 200
 
 
def user_header(u) -> str:
    full = html.escape(u.full_name or "Користувач")
    header = f"👤 <a href=\"tg://user?id={u.id}\">{full}</a>"
    if u.username:
        header += f" (@{html.escape(u.username)})"
    header += f"  •  #id{u.id}"
    return header
 
async def send_to_targets(
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    user_id: int,
    thread_to_last: bool = True,
    parse_mode: Optional[str] = ParseMode.HTML,
    caption: bool = False,
    media: Optional[Tuple[str, str]] = None,  # (media_type, file_id)
    app_id: Optional[int] = None,
) -> Optional[int]:
    group_anchor_msg_id: Optional[int] = None
    reply_to_id = last_group_anchor_for_user(user_id) if thread_to_last else None
 
    for chat_id in TARGET_CHAT_IDS:
        try:
            if media:
                mtype, fid = media
                if mtype == "photo":
                    sent = await context.bot.send_photo(
                        chat_id=chat_id,
                        photo=fid,
                        caption=text if caption else None,
                        parse_mode=parse_mode if caption else None,
                        reply_to_message_id=reply_to_id,
                    )
                elif mtype == "video":
                    sent = await context.bot.send_video(
                        chat_id=chat_id,
                        video=fid,
                        caption=text if caption else None,
                        parse_mode=parse_mode if caption else None,
                        reply_to_message_id=reply_to_id,
                    )
                else:
                    sent = await context.bot.send_document(
                        chat_id=chat_id,
                        document=fid,
                        caption=text if caption else None,
                        parse_mode=parse_mode if caption else None,
                        reply_to_message_id=reply_to_id,
                    )
            else:
                sent = await context.bot.send_message(
                    chat_id=chat_id, text=text, parse_mode=parse_mode, reply_to_message_id=reply_to_id
                )
            register_thread_message(sent.chat_id, sent.message_id, user_id, app_id)
            if sent.chat_id == ADMIN_CHAT_ID and group_anchor_msg_id is None:
                group_anchor_msg_id = sent.message_id
        except Exception as e:
            print(f"[send_to_targets] error chat {chat_id}: {e}")
 
    for aid in ADMIN_IDS:
        try:
            if media:
                mtype, fid = media
                if mtype == "photo":
                    sent = await context.bot.send_photo(
                        chat_id=aid,
                        photo=fid,
                        caption=text if caption else None,
                        parse_mode=parse_mode if caption else None,
                    )
                elif mtype == "video":
                    sent = await context.bot.send_video(
                        chat_id=aid,
                        video=fid,
                        caption=text if caption else None,
                        parse_mode=parse_mode if caption else None,
                    )
                else:
                    sent = await context.bot.send_document(
                        chat_id=aid,
                        document=fid,
                        caption=text if caption else None,
                        parse_mode=parse_mode if caption else None,
                    )
            else:
                sent = await context.bot.send_message(chat_id=aid, text=text, parse_mode=parse_mode)
            register_thread_message(sent.chat_id, sent.message_id, user_id, app_id)
        except Exception as e:
            print(f"[send_to_targets] error admin {aid}: {e}")
 
    return group_anchor_msg_id
 
def nice_ok_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([["🔙 Повернутись назад", "❌ Скасувати"]], resize_keyboard=True)
 
def post_actions_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [["Нова заявка 📝", "Доповнити заявку ➕"], ["Звернення до СПУ 💬"], ["❌ Скасувати"]],
        resize_keyboard=True, one_time_keyboard=True
    )
 
def category_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [["Навчальний корпус"], ["Гуртожиток"], ["Інше (вказати)"], ["🔙 Повернутись назад"], ["❌ Скасувати"]],
        resize_keyboard=True, one_time_keyboard=True
    )
 
 
async def cmd_block(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    args = context.args or []
    if not args or not args[0].isdigit():
        await update.message.reply_text("Використання: /block <user_id>")
        return
    uid = int(args[0])
    if uid not in blocked_user_ids:
        blocked_user_ids.add(uid)
        save_blocked()
    await update.message.reply_text(f"✅ Користувача #{uid} заблоковано.")
 
async def cmd_unblock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    args = context.args or []
    if not args or not args[0].isdigit():
        await update.message.reply_text("Використання: /unblock <user_id>")
        return
    uid = int(args[0])
    if uid in blocked_user_ids:
        blocked_user_ids.remove(uid)
        save_blocked()
    await update.message.reply_text(f"✅ Користувача #{uid} розблоковано.")
 
async def cmd_chatid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Це чат #{update.effective_chat.id}")

# ─── helpers ──────────────────────────────────────────────────────────────────

def _group_link(msg_id: Optional[int]) -> str:
    """Посилання на повідомлення в адмін-групі або порожній рядок."""
    if not msg_id:
        return ""
    # ADMIN_CHAT_ID має вигляд -100XXXXXXXXXX → відкидаємо -100
    bare = str(ADMIN_CHAT_ID).lstrip("-")
    if bare.startswith("100"):
        bare = bare[3:]
    return f"https://t.me/c/{bare}/{msg_id}"

def _user_ref(a: Dict[str, Any]) -> str:
    """@username або ім'я з посиланням tg://user."""
    uid = a.get("user_id", "?")
    uname = a.get("username")
    if uname:
        return f'<a href="tg://user?id={uid}">@{html.escape(uname)}</a>'
    name = html.escape(a.get("full_name") or str(uid))
    return f'<a href="tg://user?id={uid}">{name}</a>'

def _app_detail_line(a: Dict[str, Any]) -> str:
    cat = a.get("category", "Невідомо")
    if cat == "Навчальний корпус":
        return f"{html.escape(a.get('building','?'))}, пов. {html.escape(a.get('floor','?'))}, {html.escape(a.get('problem_type','?'))}"
    if cat == "Гуртожиток":
        return f"гурт. {html.escape(a.get('dorm_number','?'))}, {html.escape(a.get('room_type','?'))}, {html.escape(a.get('problem_type','?'))}"
    return html.escape(a.get("place", "?"))

def _app_card(a: Dict[str, Any]) -> str:
    """Повна картка заявки."""
    app_id = a.get("app_id", "?")
    cat = a.get("category", "Невідомо")
    created = (a.get("created_at") or "")[:16].replace("T", " ")
    updates = a.get("updates", [])

    lines = [
        f"📄 <b>Заявка #{app_id}</b>  •  {_user_ref(a)}",
        f"🗓 {created}",
        f"📂 {html.escape(cat)}",
    ]

    if cat == "Навчальний корпус":
        lines += [
            f"🏢 Корпус: {html.escape(a.get('building','?'))}",
            f"🔢 Поверх: {html.escape(a.get('floor','?'))}",
            f"🚪 Приміщення: {html.escape(a.get('room_type','?'))}",
            f"🔧 Проблема: {html.escape(a.get('problem_type','?'))}",
        ]
    elif cat == "Гуртожиток":
        lines += [
            f"🏠 Гуртожиток №{html.escape(a.get('dorm_number','?'))}",
            f"🚪 Приміщення: {html.escape(a.get('room_type','?'))}",
            f"🔧 Проблема: {html.escape(a.get('problem_type','?'))}",
        ]
        if a.get("room_number"):
            lines.append(f"🔢 Кімната: {html.escape(a['room_number'])}")
        if a.get("block_rooms"):
            lines.append(f"🏘 Блок: {html.escape(a['block_rooms'])}")
    else:
        lines.append(f"📍 Місце: {html.escape(a.get('place','?'))}")

    desc = a.get("description", "")
    if desc:
        lines.append(f"\n📝 <b>Опис:</b>\n{html.escape(desc)}")

    pib = a.get("full_name_user_input") or a.get("full_name")
    if pib:
        lines.append(f"👤 ПІБ: {html.escape(pib)}")

    if a.get("media_id"):
        mtype = a.get("media_type", "файл")
        lines.append(f"📎 Вкладення: є ({mtype})")

    link = _group_link(a.get("admin_group_msg_id"))
    if link:
        lines.append(f'\n🔗 <a href="{link}">Відкрити тред у групі</a>')

    if updates:
        lines.append(f"\n🔁 <b>Оновлень: {len(updates)}</b>")
        for upd in updates:
            stamp = (upd.get("at") or "")[:16].replace("T", " ")
            lines.append(f"  • {stamp}: {html.escape(upd.get('text',''))}")

    return "\n".join(lines)

async def _send_chunks(
    update: Update,
    lines: List[str],
    sep: str = "\n\n",
    max_chars: int = 3800,
) -> None:
    """Надсилає список рядків повідомленнями, не перевищуючи max_chars."""
    buf = ""
    for line in lines:
        candidate = (buf + sep + line) if buf else line
        if len(candidate) > max_chars:
            if buf:
                await update.message.reply_text(buf, parse_mode=ParseMode.HTML)
            buf = line
        else:
            buf = candidate
    if buf:
        await update.message.reply_text(buf, parse_mode=ParseMode.HTML)


# ─── /list [user_id] ──────────────────────────────────────────────────────────

async def cmd_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /list             — усі заявки, згруповані по користувачах
    /list <user_id>   — заявки конкретного користувача
    """
    if update.effective_user.id not in ADMIN_IDS:
        return
    args = context.args or []

    filter_uid: Optional[int] = None
    if args and args[0].lstrip("-").isdigit():
        filter_uid = int(args[0])

    pool = (
        applications
        if filter_uid is None
        else [a for a in applications if a.get("user_id") == filter_uid]
    )

    if not pool:
        msg = "📭 Заявок не знайдено." if filter_uid is None else f"📭 Заявок від #id{filter_uid} не знайдено."
        await update.message.reply_text(msg)
        return

    # Групуємо по user_id, зберігаємо порядок першої появи (сортуємо за кількістю заявок)
    from collections import defaultdict
    groups: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for a in sorted(pool, key=lambda x: x.get("created_at", ""), reverse=True):
        groups[a["user_id"]].append(a)

    # Сортуємо групи: більше заявок — вище
    sorted_groups = sorted(groups.items(), key=lambda x: len(x[1]), reverse=True)

    total = len(pool)
    if filter_uid is None:
        header = f"📋 <b>Усі заявки — {total} шт. від {len(sorted_groups)} осіб</b>"
    else:
        first = sorted_groups[0][1][0]
        uname = first.get("username")
        name_str = f"@{html.escape(uname)}" if uname else f"#id{filter_uid}"
        header = f"📋 <b>Заявки від {name_str} — {total} шт.</b>"
    await update.message.reply_text(header, parse_mode=ParseMode.HTML)

    blocks: List[str] = []
    for uid, user_apps in sorted_groups:
        first = user_apps[0]
        uname = first.get("username")
        fname = html.escape(first.get("full_name") or "")
        name_display = f"@{html.escape(uname)}" if uname else fname or f"#id{uid}"
        blocked_mark = " 🚫" if uid in blocked_user_ids else ""

        # Заголовок групи — ім'я клікабельне (веде в чат з юзером)
        block_lines = [
            f'👤 <a href="tg://user?id={uid}">{name_display}</a>{blocked_mark}'
            f' <code>#{uid}</code> — <b>{len(user_apps)}</b> {"заявка" if len(user_apps)==1 else "заявок"}'
        ]

        for a in user_apps:
            app_id = a.get("app_id", "?")
            created = (a.get("created_at") or "")[:10]
            detail = _app_detail_line(a)
            upd_count = len(a.get("updates", []))
            upd_str = f" 🔁{upd_count}" if upd_count else ""

            msg_id = a.get("admin_group_msg_id")
            if msg_id:
                link = _group_link(msg_id)
                app_str = f'  <a href="{link}"><b>#{app_id}</b></a> • {created}{upd_str}'
            else:
                app_str = f"  <b>#{app_id}</b> • {created}{upd_str}"

            block_lines.append(f"{app_str}\n  {detail}")

        blocks.append("\n".join(block_lines))

    await _send_chunks(update, blocks)


# ─── /app <user_id> <app_id> ──────────────────────────────────────────────────

async def cmd_app(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /app <user_id> <app_id>  — повна картка конкретної заявки
    """
    if update.effective_user.id not in ADMIN_IDS:
        return
    args = context.args or []
    if len(args) < 2 or not args[0].lstrip("-").isdigit() or not args[1].isdigit():
        await update.message.reply_text("Використання: /app &lt;user_id&gt; &lt;app_id&gt;", parse_mode=ParseMode.HTML)
        return

    uid = int(args[0])
    app_id = int(args[1])
    a = find_application_by_id(app_id, user_id=uid)
    if not a:
        await update.message.reply_text(f"❌ Заявку #{app_id} від #id{uid} не знайдено.")
        return

    await update.message.reply_text(_app_card(a), parse_mode=ParseMode.HTML)


# ─── /users ───────────────────────────────────────────────────────────────────

async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /users  — зведена таблиця: хто скільки заявок подав
    """
    if update.effective_user.id not in ADMIN_IDS:
        return
    if not applications:
        await update.message.reply_text("📭 Заявок ще немає.")
        return

    # Aggregated per user_id
    from collections import defaultdict
    counts: Dict[int, int] = defaultdict(int)
    meta: Dict[int, Dict[str, Any]] = {}
    for a in applications:
        uid = a.get("user_id")
        if uid is None:
            continue
        counts[uid] += 1
        if uid not in meta:
            meta[uid] = {
                "username": a.get("username"),
                "full_name": a.get("full_name"),
                "blocked": uid in blocked_user_ids,
            }

    sorted_users = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    total = sum(counts.values())

    lines = [f"👥 <b>Користувачі — {len(sorted_users)} осіб, {total} заявок</b>\n"]
    for uid, cnt in sorted_users:
        m = meta[uid]
        uname = m.get("username")
        fname = m.get("full_name") or ""
        ref = f'<a href="tg://user?id={uid}">@{html.escape(uname)}</a>' if uname else f'<a href="tg://user?id={uid}">{html.escape(fname) or f"#id{uid}"}</a>'
        blocked_mark = " 🚫" if m["blocked"] else ""
        lines.append(
            f"{ref}{blocked_mark} — <b>{cnt}</b> заявок\n"
            f"  /list {uid}"
        )

    await _send_chunks(update, lines, sep="\n")


# ─── /stats ───────────────────────────────────────────────────────────────────

async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /stats  — загальна статистика: категорії, типи проблем, динаміка
    """
    if update.effective_user.id not in ADMIN_IDS:
        return
    if not applications:
        await update.message.reply_text("📭 Заявок ще немає.")
        return

    from collections import Counter, defaultdict

    total = len(applications)
    unique_users = len({a.get("user_id") for a in applications if a.get("user_id")})
    with_updates = sum(1 for a in applications if a.get("updates"))
    with_media = sum(1 for a in applications if a.get("media_id"))

    cat_counter: Counter = Counter(a.get("category", "Невідомо") for a in applications)
    problem_counter: Counter = Counter(
        a.get("problem_type", "Невідомо")
        for a in applications
        if a.get("problem_type")
    )
    # By month
    month_counter: Counter = Counter(
        (a.get("created_at") or "")[:7]
        for a in applications
        if a.get("created_at")
    )

    lines = [
        f"📊 <b>Статистика</b>",
        f"Усього заявок: <b>{total}</b>",
        f"Унікальних користувачів: <b>{unique_users}</b>",
        f"З оновленнями: <b>{with_updates}</b>",
        f"З вкладеннями: <b>{with_media}</b>",
        "",
        "📂 <b>За категоріями:</b>",
    ]
    for cat, cnt in cat_counter.most_common():
        pct = cnt * 100 // total
        lines.append(f"  {html.escape(cat)}: {cnt} ({pct}%)")

    lines += ["", "🔧 <b>Топ типів проблем:</b>"]
    for prob, cnt in problem_counter.most_common(8):
        lines.append(f"  {html.escape(prob)}: {cnt}")

    if month_counter:
        lines += ["", "📅 <b>За місяцями:</b>"]
        for month in sorted(month_counter):
            lines.append(f"  {month}: {month_counter[month]}")

    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


# ─── /search <текст> ──────────────────────────────────────────────────────────

async def cmd_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /search <текст>  — повнотекстовий пошук по заявках (корпус, проблема, опис, ПІБ)
    """
    if update.effective_user.id not in ADMIN_IDS:
        return
    args = context.args or []
    if not args:
        await update.message.reply_text("Використання: /search &lt;текст&gt;", parse_mode=ParseMode.HTML)
        return

    query = " ".join(args).lower()

    def _matches(a: Dict[str, Any]) -> bool:
        haystack = " ".join(filter(None, [
            str(a.get("building") or ""),
            str(a.get("floor") or ""),
            str(a.get("room_type") or ""),
            str(a.get("problem_type") or ""),
            str(a.get("description") or ""),
            str(a.get("full_name") or ""),
            str(a.get("full_name_user_input") or ""),
            str(a.get("username") or ""),
            str(a.get("place") or ""),
            str(a.get("dorm_number") or ""),
        ])).lower()
        return query in haystack

    found = [a for a in applications if _matches(a)]
    if not found:
        await update.message.reply_text(f"🔍 За запитом «{html.escape(query)}» нічого не знайдено.")
        return

    found_sorted = sorted(found, key=lambda a: a.get("created_at", ""), reverse=True)
    await update.message.reply_text(
        f"🔍 <b>Результати пошуку «{html.escape(query)}» — {len(found)} шт.</b>",
        parse_mode=ParseMode.HTML
    )
    lines = []
    for a in found_sorted:
        app_id = a.get("app_id", "?")
        created = (a.get("created_at") or "")[:10]
        lines.append(
            f"<b>#{app_id}</b> {_user_ref(a)} • {created}\n"
            f"  {html.escape(a.get('category','?'))} — {_app_detail_line(a)}\n"
            f"  /app {a.get('user_id',0)} {app_id}"
        )
    await _send_chunks(update, lines)
 
async def on_my_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm: ChatMemberUpdated = update.my_chat_member
    if cm.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        try:
            await context.bot.send_message(
                chat_id=cm.chat.id,
                text="✅ Бот активовано в цьому чаті."
                     "Адміни можуть відповідати на них через *Reply*.",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            print(f"[on_my_chat_member] {e}")
 
 
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_user.id in blocked_user_ids:
        await update.message.reply_text(
        "❌ Ви не можете надсилати повідомлення через цього бота. Вас заблоковано адміністратором"
        "\n\nЯкщо Ви вважаєте, що це помилка — зверніться до заступника Голови Студентського парламенту @bar4nka"
        )
        return ConversationHandler.END
    context.user_data.clear()
    context.user_data["state_history"] = []
    await update.message.reply_text(
        "Привіт! 👋\n\nТи на зв’язку з ботом Студентського парламенту Університету!\n\n"
        "Я створений для збирання інформації щодо стану приміщеннь та моніторингу умов в навчальних корпусах і гуртожитках 💬\n\nЗвертайся :)",
        reply_markup=post_actions_keyboard()
    )
    return POST_ACTION
 
 
async def post_action_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    ch = (update.message.text or "").strip()
    if ch == "Нова заявка 📝":
        await update.message.reply_text("📌 Де виникла проблема? Оберіть категорію:", reply_markup=category_keyboard())
        return CHOOSING_CATEGORY
    elif ch == "Доповнити заявку ➕":
        return await supplement_start(update, context)
    elif ch == "Звернення до СПУ 💬":
        await update.message.reply_text(
            "✉️ Напишіть ваше звернення у довільній формі. "
            "Ви також можете натиснути «🔙 Повернутись назад» або «❌ Скасувати».",
            reply_markup=ReplyKeyboardMarkup([["🔙 Повернутись назад"], ["❌ Скасувати"]], resize_keyboard=True, one_time_keyboard=True)
        )
        return FEEDBACK_INPUT
    elif ch == "❌ Скасувати":
        return await cancel(update, context)
    else:
        await update.message.reply_text("⚠️ Будь ласка, оберіть дію за допомогою кнопок нижче.", reply_markup=post_actions_keyboard())
        return POST_ACTION
 
async def to_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Головне меню. Оберіть дію:", reply_markup=post_actions_keyboard())
    return POST_ACTION
 
 
async def choose_category(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_user.id in blocked_user_ids:
        await update.message.reply_text(
        "❌ Ви не можете надсилати повідомлення через цього бота. Вас заблоковано адміністратором"
        "\n\nЯкщо Ви вважаєте, що це помилка — зверніться до заступника Голови Студентського парламенту @bar4nka"
        )
        return ConversationHandler.END
 
    choice = update.message.text.strip()
    context.user_data.setdefault("state_history", []).append(CHOOSING_CATEGORY)
 
    if choice == "Навчальний корпус":
        await update.message.reply_text(
            "🏫 Чудово. Тепер вкажіть корпус.\n\n" + building_list_text(),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=nice_ok_reply_keyboard()
        )
        return CORP_BUILDING
 
    elif choice == "Гуртожиток":
        await update.message.reply_text(
            "🏠 Вкажіть, будь ласка, *номер гуртожитку* (лише число).",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=nice_ok_reply_keyboard()
        )
        return DORM_NUMBER
 
    elif choice == "Інше (вказати)":
        await update.message.reply_text(
            "🗺️ Вкажіть місце (коротко), де виникла проблема:",
            reply_markup=nice_ok_reply_keyboard()
        )
        return OTHER_PLACE
 
    elif choice == "🔙 Повернутись назад":
        return await to_main_menu(update, context)
 
    elif choice == "❌ Скасувати":
        return await cancel(update, context)
 
    else:
        await update.message.reply_text(
            "⚠️ Будь ласка, скористайтесь кнопками нижче, щоб продовжити.",
            reply_markup=category_keyboard()
        )
        return CHOOSING_CATEGORY
 
async def start_invalid_category_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "⚠️ Будь ласка, оберіть категорію за допомогою кнопок нижче.",
        reply_markup=category_keyboard()
    )
    return CHOOSING_CATEGORY
 
 
ROOM_TYPES = {
    "Аудиторія", "Укриття", "Лабораторія", "Коридор", "Вбиральня", "Їдальня", "Інше (вказати)"
}
 
PROBLEM_TYPES = {
    "Опалення/температура", "Інтернет", "Електрика/освітлення", "Меблі/інтерʼєр",
    "Водопостачання/каналізація", "Побутова техніка/обладнання", "Чистота/санітарний стан",
    "Інше (вказати)"
}
 
async def corp_building(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text or ""
    name, is_custom = parse_building_input(text)
    if is_custom:
        await update.message.reply_text(
            "✍️ Введіть назву корпусу текстом:",
            reply_markup=nice_ok_reply_keyboard()
        )
        return CORP_BUILDING_CUSTOM
    if name is None:
        await update.message.reply_text(
            "⚠️ Невірний вибір. Будь ласка, введіть номер або точну назву із переліку нижче.\n\n" + building_list_text(),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=nice_ok_reply_keyboard()
        )
        return CORP_BUILDING
 
    context.user_data["building"] = name
    context.user_data["state_history"].append(CORP_BUILDING)
    await update.message.reply_text(
        "📶 На якому *поверсі* проблема? (введіть число або короткий опис, напр. 'цоколь')",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=nice_ok_reply_keyboard()
    )
    return CORP_FLOOR
 
async def corp_building_custom(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    name = (update.message.text or "").strip()
    if not name:
        await update.message.reply_text("Будь ласка, введіть назву корпусу текстом.", reply_markup=nice_ok_reply_keyboard())
        return CORP_BUILDING_CUSTOM
    context.user_data["building"] = name
    context.user_data["state_history"].append(CORP_BUILDING_CUSTOM)
    await update.message.reply_text(
        "📶 На якому *поверсі* проблема? (введіть число або короткий опис, напр. 'цоколь')",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=nice_ok_reply_keyboard()
    )
    return CORP_FLOOR
 
async def corp_floor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    floor = (update.message.text or "").strip()
    if not floor:
        await update.message.reply_text("Будь ласка, вкажіть поверх.", reply_markup=nice_ok_reply_keyboard())
        return CORP_FLOOR
    context.user_data["floor"] = floor
    context.user_data["state_history"].append(CORP_FLOOR)
 
    opts = [
        ["Аудиторія", "Укриття", "Лабораторія"],
        ["Коридор", "Вбиральня", "Їдальня"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🏷️ Оберіть *тип приміщення*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return CORP_ROOM_TYPE
 
async def corp_room_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = (update.message.text or "").strip()
    if choice not in ROOM_TYPES:
        opts = [
            ["Аудиторія", "Укриття", "Лабораторія"],
            ["Коридор", "Вбиральня", "Їдальня"],
            ["Інше (вказати)"],
            ["🔙 Повернутись назад", "❌ Скасувати"]
        ]
        await update.message.reply_text(
            "⚠️ Будь ласка, оберіть один із запропонованих варіантів.",
            reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
        )
        return CORP_ROOM_TYPE
 
    if choice == "Інше (вказати)":
        context.user_data["state_history"].append(CORP_ROOM_TYPE)
        await update.message.reply_text("Вкажіть тип приміщення текстом:", reply_markup=nice_ok_reply_keyboard())
        return CORP_ROOM_TYPE_CUSTOM
 
    context.user_data["room_type"] = choice
    context.user_data["state_history"].append(CORP_ROOM_TYPE)
 
    opts = [
        ["Опалення/температура", "Інтернет"],
        ["Електрика/освітлення", "Меблі/інтерʼєр"],
        ["Водопостачання/каналізація"],
        ["Побутова техніка/обладнання"],
        ["Чистота/санітарний стан"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🔧 Оберіть *тип проблеми*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return CORP_PROBLEM_TYPE
 
async def corp_room_type_custom(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    rt = (update.message.text or "").strip()
    if not rt:
        await update.message.reply_text("Будь ласка, вкажіть тип приміщення текстом.", reply_markup=nice_ok_reply_keyboard())
        return CORP_ROOM_TYPE_CUSTOM
    context.user_data["room_type"] = rt
    context.user_data["state_history"].append(CORP_ROOM_TYPE_CUSTOM)
 
    opts = [
        ["Опалення/температура", "Інтернет"],
        ["Електрика/освітлення", "Меблі/інтерʼєр"],
        ["Водопостачання/каналізація"],
        ["Побутова техніка/обладнання"],
        ["Чистота/санітарний стан"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🔧 Оберіть *тип проблеми*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return CORP_PROBLEM_TYPE
 
async def corp_problem_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = (update.message.text or "").strip()
    if choice not in PROBLEM_TYPES:
        opts = [
            ["Опалення/температура", "Інтернет"],
            ["Електрика/освітлення", "Меблі/інтерʼєр"],
            ["Водопостачання/каналізація"],
            ["Побутова техніка/обладнання"],
            ["Чистота/санітарний стан"],
            ["Інше (вказати)"],
            ["🔙 Повернутись назад", "❌ Скасувати"]
        ]
        await update.message.reply_text(
            "⚠️ Будь ласка, оберіть тип проблеми зі списку нижче.",
            reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
        )
        return CORP_PROBLEM_TYPE
 
    if choice == "Інше (вказати)":
        context.user_data["state_history"].append(CORP_PROBLEM_TYPE)
        await update.message.reply_text("Вкажіть тип проблеми текстом:", reply_markup=nice_ok_reply_keyboard())
        return CORP_PROBLEM_TYPE_CUSTOM
 
    context.user_data["problem_type"] = choice
    context.user_data["state_history"].append(CORP_PROBLEM_TYPE)
    await update.message.reply_text(
        "📝 Коротко опишіть проблему (що, де, як часто, наслідки):",
        reply_markup=nice_ok_reply_keyboard()
    )
    return CORP_DESCRIPTION
 
async def corp_problem_type_custom(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    pt = (update.message.text or "").strip()
    if not pt:
        await update.message.reply_text("Будь ласка, вкажіть тип проблеми текстом.", reply_markup=nice_ok_reply_keyboard())
        return CORP_PROBLEM_TYPE_CUSTOM
    context.user_data["problem_type"] = pt
    context.user_data["state_history"].append(CORP_PROBLEM_TYPE_CUSTOM)
    await update.message.reply_text(
        "📝 Коротко опишіть проблему (що, де, як часто, наслідки):",
        reply_markup=nice_ok_reply_keyboard()
    )
    return CORP_DESCRIPTION
 
async def corp_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    desc = (update.message.text or "").strip()
    if not desc:
        await update.message.reply_text("Будь ласка, опишіть проблему текстом.", reply_markup=nice_ok_reply_keyboard())
        return CORP_DESCRIPTION
    context.user_data["description"] = desc
    context.user_data["state_history"].append(CORP_DESCRIPTION)
 
    await update.message.reply_text(
        "📎 Бажаєте додати фото/відео? (необов'язково)",
        reply_markup=ReplyKeyboardMarkup([["Додати", "Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True, one_time_keyboard=True)
    )
    return CORP_PHOTO_CONFIRM
 
async def corp_photo_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = (update.message.text or "").strip()
    context.user_data["state_history"].append(CORP_PHOTO_CONFIRM)
    if choice == "Додати":
        await update.message.reply_text("Надішліть 1 фото/відео або документ з ілюстрацією проблеми.", reply_markup=nice_ok_reply_keyboard())
        return CORP_PHOTO_RECEIVE
    elif choice == "Пропустити":
        await update.message.reply_text(
            "👤 За бажанням вкажіть ПІБ (необов’язково). Якщо не хочете — натисніть *Пропустити*.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboardMarkup([["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                             resize_keyboard=True, one_time_keyboard=True)
        )
        return CORP_FULL_NAME
    else:
        await update.message.reply_text("Оберіть *Додати* або *Пропустити*.", parse_mode=ParseMode.MARKDOWN)
        return CORP_PHOTO_CONFIRM
 
async def corp_photo_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    media_id, media_type = None, None
    m = update.message
    if m.photo:
        media_id = m.photo[-1].file_id
        media_type = "photo"
    elif m.video:
        media_id = m.video.file_id
        media_type = "video"
    elif m.document:
        media_id = m.document.file_id
        if m.document.mime_type:
            if m.document.mime_type.startswith("image/"):
                media_type = "photo"
            elif m.document.mime_type.startswith("video/"):
                media_type = "video"
            else:
                media_type = "document"
        else:
            media_type = "document"
 
    if media_id:
        context.user_data["media_id"] = media_id
        context.user_data["media_type"] = media_type
 
    context.user_data["state_history"].append(CORP_PHOTO_RECEIVE)
    await update.message.reply_text(
        "👤 За бажанням вкажіть ПІБ (необов’язково). Якщо не хочете — натисніть *Пропустити*.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True, one_time_keyboard=True)
    )
    return CORP_FULL_NAME
 
async def corp_full_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    val = (update.message.text or "").strip()
    if val != "Пропустити":
        context.user_data["full_name"] = val
    else:
        context.user_data.pop("full_name", None)
    context.user_data["state_history"].append(CORP_FULL_NAME)
 
    u = update.effective_user
    d = context.user_data
    summary = (
        "🔎 *Перевірте заявку:*\n"
        f"• Категорія: Навчальний корпус\n"
        f"• Корпус: {d.get('building')}\n"
        f"• Поверх: {d.get('floor')}\n"
        f"• Приміщення: {d.get('room_type')}\n"
        f"• Тип проблеми: {d.get('problem_type')}\n"
        f"• Опис: {d.get('description')}\n"
        f"• Додатки: {'є' if 'media_id' in d else 'немає'}\n"
        f"• ПІБ: {d.get('full_name', 'не вказано')}\n\n"
        "Натисніть *Відправити*, щоб надіслати заявку до СПУ."
    )
    await update.message.reply_text(
        summary,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Відправити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True)
    )
    return CORP_CONFIRM
 
async def corp_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    u = update.effective_user
    d = context.user_data
    app_id = next_app_id(u.id)
 
    entry = {
        "app_id": app_id,
        "created_at": now_iso(),
        "category": "Навчальний корпус",
        "building": d.get("building"),
        "floor": d.get("floor"),
        "room_type": d.get("room_type"),
        "problem_type": d.get("problem_type"),
        "description": d.get("description"),
        "user_id": u.id,
        "username": u.username,
        "full_name": u.full_name,
    }
    if "full_name" in d:
        entry["full_name_user_input"] = d["full_name"]
    if "media_id" in d:
        entry["media_type"] = d.get("media_type")
        entry["media_id"] = d.get("media_id")
 
    header = user_header(u)
    body = (
        f"<b>Нова заявка (Навчальний корпус) • #{app_id}</b>\n"
        f"▪︎ Корпус: {html.escape(entry['building'])}\n"
        f"▪︎ Поверх: {html.escape(entry['floor'])}\n"
        f"▪︎ Приміщення: {html.escape(entry['room_type'])}\n"
        f"▪︎ Тип проблеми: {html.escape(entry['problem_type'])}\n"
        f"▪︎ Опис: {html.escape(entry['description'])}\n"
        f"▪︎ ПІБ: {html.escape(d.get('full_name','не вказано'))}"
    )
    text = f"{header}\n\n{body}"
 
    media_tuple = None
    if "media_id" in d:
        media_tuple = (d["media_type"], d["media_id"])
 
    anchor_id = await send_to_targets(
        context=context,
        text=text,
        user_id=u.id,
        thread_to_last=True,
        parse_mode=ParseMode.HTML,
        app_id=app_id
    )
    if media_tuple:
        await send_to_targets(
            context=context,
            text="(вкладення)",
            user_id=u.id,
            thread_to_last=True,
            parse_mode=ParseMode.HTML,
            caption=False,
            media=media_tuple,
            app_id=app_id
        )
 
    entry["admin_group_msg_id"] = anchor_id
 
    applications.append(entry)
    save_applications()
 
    await update.message.reply_text(
        "✅ Дякуємо! Заявку надіслано до СПУ. Ми повернемося з відповіддю якомога швидше.\n\n"
        "Що далі?",
        reply_markup=post_actions_keyboard()
    )
    context.user_data.clear()
    context.user_data["state_history"] = []
    return POST_ACTION
 
DORM_ROOM_TYPES = {
    "Кімната", "Коридор", "Вбиральня", "Душ", "Укриття", "Кухня", "Спортзал", "Інше (вказати)"
}
 
async def dorm_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    t = (update.message.text or "").strip()
    if not t.isdigit():
        await update.message.reply_text("⚠️ Введіть, будь ласка, <лише число> — номер гуртожитку.", reply_markup=nice_ok_reply_keyboard())
        return DORM_NUMBER
    context.user_data["dorm_number"] = t
    context.user_data["state_history"].append(DORM_NUMBER)
 
    opts = [
        ["Кімната", "Коридор", "Вбиральня"],
        ["Душ", "Укриття", "Кухня"],
        ["Спортзал", "Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🏷️ Оберіть *тип приміщення*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_ROOM_TYPE
 
async def dorm_room_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    t = (update.message.text or "").strip()
    if t not in DORM_ROOM_TYPES:
        opts = [
            ["Кімната", "Коридор", "Вбиральня"],
            ["Душ", "Укриття", "Кухня"],
            ["Спортзал", "Інше (вказати)"],
            ["🔙 Повернутись назад", "❌ Скасувати"]
        ]
        await update.message.reply_text(
            "⚠️ Оберіть один з варіантів нижче.",
            reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
        )
        return DORM_ROOM_TYPE
 
    context.user_data["state_history"].append(DORM_ROOM_TYPE)
    if t == "Кімната":
        context.user_data["room_type"] = "Кімната"
        await update.message.reply_text("Вкажіть номер кімнати:", reply_markup=nice_ok_reply_keyboard())
        return DORM_ROOM_NUMBER
 
    if t == "Коридор":
        context.user_data["room_type"] = "Коридор"
        await update.message.reply_text(
            "Коридор у *блоці* чи *загального простору*?",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboardMarkup([["в блоці", "загального простору"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                             resize_keyboard=True, one_time_keyboard=True)
        )
        return DORM_CORRIDOR_SCOPE
 
    if t in ("Вбиральня", "Душ"):
        context.user_data["room_type"] = t
        await update.message.reply_text("Вкажіть номери кімнат блоку (через кому/тире):", reply_markup=nice_ok_reply_keyboard())
        return DORM_BLOCK_ROOMS
 
    if t == "Кухня":
        context.user_data["room_type"] = "Кухня"
        await update.message.reply_text("Вкажіть поверх:", reply_markup=nice_ok_reply_keyboard())
        return DORM_KITCHEN_FLOOR
 
    if t in ("Укриття", "Спортзал"):
        context.user_data["room_type"] = t
        opts = [
            ["Опалення/температура", "Інтернет"],
            ["Електрика/освітлення", "Меблі/інтерʼєр"],
            ["Водопостачання/каналізація"],
            ["Побутова техніка/обладнання"],
            ["Чистота/санітарний стан"],
            ["Інше (вказати)"],
            ["🔙 Повернутись назад", "❌ Скасувати"]
        ]
        await update.message.reply_text(
            "🔧 Оберіть *тип проблеми*:",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
        )
        return DORM_PROBLEM_TYPE
 
    if t == "Інше (вказати)":
        await update.message.reply_text("Вкажіть приміщення/локацію текстом:", reply_markup=nice_ok_reply_keyboard())
        return DORM_ROOM_TYPE_CUSTOM
 
    return DORM_ROOM_TYPE
 
async def dorm_room_type_custom(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    rt = (update.message.text or "").strip()
    if not rt:
        await update.message.reply_text("Будь ласка, вкажіть локацію текстом.", reply_markup=nice_ok_reply_keyboard())
        return DORM_ROOM_TYPE_CUSTOM
    context.user_data["room_type"] = rt
    context.user_data["state_history"].append(DORM_ROOM_TYPE_CUSTOM)
 
    opts = [
        ["Опалення/температура", "Інтернет"],
        ["Електрика/освітлення", "Меблі/інтерʼєр"],
        ["Водопостачання/каналізація"],
        ["Побутова техніка/обладнання"],
        ["Чистота/санітарний стан"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🔧 Оберіть *тип проблеми*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_PROBLEM_TYPE
 
async def dorm_room_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    rn = (update.message.text or "").strip()
    if not rn:
        await update.message.reply_text("Будь ласка, вкажіть номер кімнати.", reply_markup=nice_ok_reply_keyboard())
        return DORM_ROOM_NUMBER
    context.user_data["room_number"] = rn
    context.user_data["state_history"].append(DORM_ROOM_NUMBER)
    opts = [
        ["Опалення/температура", "Інтернет"],
        ["Електрика/освітлення", "Меблі/інтерʼєр"],
        ["Водопостачання/каналізація"],
        ["Побутова техніка/обладнання"],
        ["Чистота/санітарний стан"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🔧 Оберіть *тип проблеми*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_PROBLEM_TYPE
 
async def dorm_corridor_scope(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    t = (update.message.text or "").strip()
    if t == "в блоці":
        context.user_data["corridor_type"] = "block"
        context.user_data["state_history"].append(DORM_CORRIDOR_SCOPE)
        await update.message.reply_text("Вкажіть номери кімнат блоку:", reply_markup=nice_ok_reply_keyboard())
        return DORM_BLOCK_ROOMS
    elif t == "загального простору":
        context.user_data["corridor_type"] = "general"
        context.user_data["state_history"].append(DORM_CORRIDOR_SCOPE)
        await update.message.reply_text("Вкажіть поверх:", reply_markup=nice_ok_reply_keyboard())
        return DORM_CORRIDOR_FLOOR
    else:
        await update.message.reply_text("Оберіть 'в блоці' або 'загального простору'.", reply_markup=ReplyKeyboardMarkup([["в блоці", "загального простору"]], resize_keyboard=True, one_time_keyboard=True))
        return DORM_CORRIDOR_SCOPE
 
async def dorm_block_rooms(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    br = (update.message.text or "").strip()
    if not br:
        await update.message.reply_text("Вкажіть номери кімнат блоку.", reply_markup=nice_ok_reply_keyboard())
        return DORM_BLOCK_ROOMS
    context.user_data["block_rooms"] = br
    context.user_data["state_history"].append(DORM_BLOCK_ROOMS)
 
    opts = [
        ["Опалення/температура", "Інтернет"],
        ["Електрика/освітлення", "Меблі/інтерʼєр"],
        ["Водопостачання/каналізація"],
        ["Побутова техніка/обладнання"],
        ["Чистота/санітарний стан"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🔧 Оберіть *тип проблеми*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_PROBLEM_TYPE
 
async def dorm_corridor_floor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    fl = (update.message.text or "").strip()
    if not fl:
        await update.message.reply_text("Вкажіть поверх.", reply_markup=nice_ok_reply_keyboard())
        return DORM_CORRIDOR_FLOOR
    context.user_data["corridor_floor"] = fl
    context.user_data["state_history"].append(DORM_CORRIDOR_FLOOR)
 
    opts = [
        ["Опалення/температура", "Інтернет"],
        ["Електрика/освітлення", "Меблі/інтерʼєр"],
        ["Водопостачання/каналізація"],
        ["Побутова техніка/обладнання"],
        ["Чистота/санітарний стан"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🔧 Оберіть *тип проблеми*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_PROBLEM_TYPE
 
async def dorm_kitchen_floor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    fl = (update.message.text or "").strip()
    if not fl:
        await update.message.reply_text("Вкажіть поверх.", reply_markup=nice_ok_reply_keyboard())
        return DORM_KITCHEN_FLOOR
    context.user_data["kitchen_floor"] = fl
    context.user_data["state_history"].append(DORM_KITCHEN_FLOOR)
 
    opts = [
        ["Опалення/температура", "Інтернет"],
        ["Електрика/освітлення", "Меблі/інтерʼєр"],
        ["Водопостачання/каналізація"],
        ["Побутова техніка/обладнання"],
        ["Чистота/санітарний стан"],
        ["Інше (вказати)"],
        ["🔙 Повернутись назад", "❌ Скасувати"]
    ]
    await update.message.reply_text(
        "🔧 Оберіть *тип проблеми*:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_PROBLEM_TYPE
 
async def dorm_problem_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = (update.message.text or "").strip()
    if choice not in PROBLEM_TYPES:
        opts = [
            ["Опалення/температура", "Інтернет"],
            ["Електрика/освітлення", "Меблі/інтерʼєр"],
            ["Водопостачання/каналізація"],
            ["Побутова техніка/обладнання"],
            ["Чистота/санітарний стан"],
            ["Інше (вказати)"],
            ["🔙 Повернутись назад", "❌ Скасувати"]
        ]
        await update.message.reply_text(
            "⚠️ Оберіть тип проблеми зі списку нижче.",
            reply_markup=ReplyKeyboardMarkup(opts, resize_keyboard=True, one_time_keyboard=True)
        )
        return DORM_PROBLEM_TYPE
 
    if choice == "Інше (вказати)":
        context.user_data["state_history"].append(DORM_PROBLEM_TYPE)
        await update.message.reply_text("Вкажіть тип проблеми текстом:", reply_markup=nice_ok_reply_keyboard())
        return DORM_PROBLEM_TYPE_CUSTOM
 
    context.user_data["problem_type"] = choice
    context.user_data["state_history"].append(DORM_PROBLEM_TYPE)
    await update.message.reply_text(
        "📝 Коротко опишіть проблему:",
        reply_markup=nice_ok_reply_keyboard()
    )
    return DORM_DESCRIPTION
 
async def dorm_problem_type_custom(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    pt = (update.message.text or "").strip()
    if not pt:
        await update.message.reply_text("Вкажіть тип проблеми текстом.", reply_markup=nice_ok_reply_keyboard())
        return DORM_PROBLEM_TYPE_CUSTOM
    context.user_data["problem_type"] = pt
    context.user_data["state_history"].append(DORM_PROBLEM_TYPE_CUSTOM)
    await update.message.reply_text("📝 Коротко опишіть проблему:", reply_markup=nice_ok_reply_keyboard())
    return DORM_DESCRIPTION
 
async def dorm_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    desc = (update.message.text or "").strip()
    if not desc:
        await update.message.reply_text("Будь ласка, опишіть проблему текстом.", reply_markup=nice_ok_reply_keyboard())
        return DORM_DESCRIPTION
    context.user_data["description"] = desc
    context.user_data["state_history"].append(DORM_DESCRIPTION)
    await update.message.reply_text(
        "📎 Додати фото/відео? (необов'язково)",
        reply_markup=ReplyKeyboardMarkup([["Додати", "Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_PHOTO_CONFIRM
 
async def dorm_photo_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    ch = (update.message.text or "").strip()
    context.user_data["state_history"].append(DORM_PHOTO_CONFIRM)
    if ch == "Додати":
        await update.message.reply_text("Надішліть 1 фото/відео/документ.", reply_markup=nice_ok_reply_keyboard())
        return DORM_PHOTO_RECEIVE
    elif ch == "Пропустити":
        await update.message.reply_text(
            "👤 За бажанням вкажіть ПІБ (необов’язково). Якщо не хочете — натисніть *Пропустити*.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboardMarkup([["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                             resize_keyboard=True, one_time_keyboard=True)
        )
        return DORM_FULL_NAME
    else:
        await update.message.reply_text("Оберіть *Додати* або *Пропустити*.", parse_mode=ParseMode.MARKDOWN)
        return DORM_PHOTO_CONFIRM
 
async def dorm_photo_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    media_id, media_type = None, None
    m = update.message
    if m.photo:
        media_id = m.photo[-1].file_id
        media_type = "photo"
    elif m.video:
        media_id = m.video.file_id
        media_type = "video"
    elif m.document:
        media_id = m.document.file_id
        if m.document.mime_type:
            if m.document.mime_type.startswith("image/"):
                media_type = "photo"
            elif m.document.mime_type.startswith("video/"):
                media_type = "video"
            else:
                media_type = "document"
        else:
            media_type = "document"
    if media_id:
        context.user_data["media_id"] = media_id
        context.user_data["media_type"] = media_type
    context.user_data["state_history"].append(DORM_PHOTO_RECEIVE)
    await update.message.reply_text(
        "👤 За бажанням вкажіть ПІБ (необов’язково). Якщо не хочете — натисніть *Пропустити*.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True, one_time_keyboard=True)
    )
    return DORM_FULL_NAME
 
async def dorm_full_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    val = (update.message.text or "").strip()
    if val != "Пропустити":
        context.user_data["full_name"] = val
    else:
        context.user_data.pop("full_name", None)
    context.user_data["state_history"].append(DORM_FULL_NAME)
 
    d = context.user_data
    summary = (
        "🔎 *Перевірте заявку:*\n"
        f"• Категорія: Гуртожиток\n"
        f"• Гуртожиток: {d.get('dorm_number')}\n"
        f"• Локація: {d.get('room_type')}\n"
        f"• Тип проблеми: {d.get('problem_type')}\n"
        f"• Опис: {d.get('description')}\n"
        f"• Додатки: {'є' if 'media_id' in d else 'немає'}\n"
        f"• ПІБ: {d.get('full_name','не вказано')}\n\n"
        "Натисніть *Відправити*, щоб надіслати заявку."
    )
    await update.message.reply_text(
        summary,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Відправити"], ["🔙 Повернутись назад", "❌ Скасувати"]], resize_keyboard=True)
    )
    return DORM_CONFIRM
 
async def dorm_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    u = update.effective_user
    d = context.user_data
    app_id = next_app_id(u.id)
 
    entry = {
        "app_id": app_id,
        "created_at": now_iso(),
        "category": "Гуртожиток",
        "dorm_number": d.get("dorm_number"),
        "room_type": d.get("room_type"),
        "problem_type": d.get("problem_type"),
        "description": d.get("description"),
        "user_id": u.id,
        "username": u.username,
        "full_name": u.full_name,
    }
    for k in ("room_number", "corridor_type", "block_rooms", "corridor_floor", "kitchen_floor"):
        if k in d:
            entry[k] = d[k]
    if "full_name" in d:
        entry["full_name_user_input"] = d["full_name"]
    if "media_id" in d:
        entry["media_type"] = d.get("media_type")
        entry["media_id"] = d.get("media_id")
 
    header = user_header(u)
    loc_details = []
    if entry.get("room_type") == "Кімната":
        loc_details.append(f"Кімната: {html.escape(d.get('room_number',''))}")
    elif entry.get("room_type") == "Коридор":
        if d.get("corridor_type") == "block":
            loc_details.append(f"Коридор (в блоці): кімнати {html.escape(d.get('block_rooms',''))}")
        else:
            loc_details.append(f"Коридор (загальний): поверх {html.escape(d.get('corridor_floor',''))}")
    elif entry.get("room_type") in ("Вбиральня", "Душ"):
        loc_details.append(f"{html.escape(entry.get('room_type'))}: блок кімнат {html.escape(d.get('block_rooms',''))}")
    elif entry.get("room_type") == "Кухня":
        loc_details.append(f"Кухня: поверх {html.escape(d.get('kitchen_floor',''))}")
    else:
        if entry.get("room_type"):
            loc_details.append(f"Приміщення: {html.escape(entry.get('room_type'))}")
 
    body = (
        f"<b>Нова заявка (Гуртожиток) • #{app_id}</b>\n"
        f"▪︎ Гуртожиток: {html.escape(entry['dorm_number'])}\n"
        + (("▪︎ " + "\n▪︎ ".join(loc_details) + "\n") if loc_details else "")
        + f"▪︎ Тип проблеми: {html.escape(entry['problem_type'])}\n"
        f"▪︎ Опис: {html.escape(entry['description'])}\n"
        f"▪︎ ПІБ: {html.escape(d.get('full_name','не вказано'))}"
    )
    text = f"{header}\n\n{body}"
 
    media_tuple = None
    if "media_id" in d:
        media_tuple = (d["media_type"], d["media_id"])
 
    anchor_id = await send_to_targets(context, text, u.id, True, ParseMode.HTML, app_id=app_id)
    if media_tuple:
        await send_to_targets(context, "(вкладення)", u.id, True, ParseMode.HTML, media=media_tuple, app_id=app_id)
 
    entry["admin_group_msg_id"] = anchor_id
    applications.append(entry)
    save_applications()
 
    await update.message.reply_text(
        "✅ Дякуємо! Заявку надіслано.\n\nЩо далі?",
        reply_markup=post_actions_keyboard()
    )
    context.user_data.clear()
    context.user_data["state_history"] = []
    return POST_ACTION
 
 
async def other_place(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    place = (update.message.text or "").strip()
    if not place:
        await update.message.reply_text("Будь ласка, вкажіть місце.", reply_markup=nice_ok_reply_keyboard())
        return OTHER_PLACE
    context.user_data["place"] = place
    context.user_data["state_history"].append(OTHER_PLACE)
    await update.message.reply_text("📝 Опишіть проблему:", reply_markup=nice_ok_reply_keyboard())
    return OTHER_DESCRIPTION
 
async def other_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    desc = (update.message.text or "").strip()
    if not desc:
        await update.message.reply_text("Будь ласка, опишіть проблему текстом.", reply_markup=nice_ok_reply_keyboard())
        return OTHER_DESCRIPTION
    context.user_data["description"] = desc
    context.user_data["state_history"].append(OTHER_DESCRIPTION)
    await update.message.reply_text(
        "📎 Додати фото/відео? (необов'язково)",
        reply_markup=ReplyKeyboardMarkup([["Додати", "Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True, one_time_keyboard=True)
    )
    return OTHER_PHOTO_CONFIRM
 
async def other_photo_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    ch = (update.message.text or "").strip()
    context.user_data["state_history"].append(OTHER_PHOTO_CONFIRM)
    if ch == "Додати":
        await update.message.reply_text("Надішліть 1 фото/відео/документ.", reply_markup=nice_ok_reply_keyboard())
        return OTHER_PHOTO_RECEIVE
    elif ch == "Пропустити":
        await update.message.reply_text(
            "👤 За бажанням вкажіть ПІБ (необов’язково). Якщо не хочете — натисніть *Пропустити*.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboardMarkup([["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                             resize_keyboard=True, one_time_keyboard=True)
        )
        return OTHER_FULL_NAME
    else:
        await update.message.reply_text("Оберіть *Додати* або *Пропустити*.", parse_mode=ParseMode.MARKDOWN)
        return OTHER_PHOTO_CONFIRM
 
async def other_photo_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    media_id, media_type = None, None
    m = update.message
    if m.photo:
        media_id = m.photo[-1].file_id
        media_type = "photo"
    elif m.video:
        media_id = m.video.file_id
        media_type = "video"
    elif m.document:
        media_id = m.document.file_id
        if m.document.mime_type:
            if m.document.mime_type.startswith("image/"):
                media_type = "photo"
            elif m.document.mime_type.startswith("video/"):
                media_type = "video"
            else:
                media_type = "document"
        else:
            media_type = "document"
    if media_id:
        context.user_data["media_id"] = media_id
        context.user_data["media_type"] = media_type
    context.user_data["state_history"].append(OTHER_PHOTO_RECEIVE)
    await update.message.reply_text(
        "👤 За бажанням вкажіть ПІБ (необов’язково). Якщо не хочете — натисніть *Пропустити*.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True, one_time_keyboard=True)
    )
    return OTHER_FULL_NAME
 
async def other_full_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    val = (update.message.text or "").strip()
    if val != "Пропустити":
        context.user_data["full_name"] = val
    else:
        context.user_data.pop("full_name", None)
    context.user_data["state_history"].append(OTHER_FULL_NAME)
 
    d = context.user_data
    summary = (
        "🔎 *Перевірте заявку:*\n"
        f"• Категорія: Інше\n"
        f"• Місце: {d.get('place')}\n"
        f"• Опис: {d.get('description')}\n"
        f"• Додатки: {'є' if 'media_id' in d else 'немає'}\n"
        f"• ПІБ: {d.get('full_name','не вказано')}\n\n"
        "Натисніть *Відправити*, щоб надіслати заявку."
    )
    await update.message.reply_text(
        summary,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Відправити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
                                         resize_keyboard=True)
    )
    return OTHER_CONFIRM
 
async def other_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    u = update.effective_user
    d = context.user_data
    app_id = next_app_id(u.id)
 
    entry = {
        "app_id": app_id,
        "created_at": now_iso(),
        "category": "Інше",
        "place": d.get("place"),
        "description": d.get("description"),
        "user_id": u.id,
        "username": u.username,
        "full_name": u.full_name,
    }
    if "full_name" in d:
        entry["full_name_user_input"] = d["full_name"]
    if "media_id" in d:
        entry["media_type"] = d.get("media_type")
        entry["media_id"] = d.get("media_id")
 
    header = user_header(u)
    body = (
        f"<b>Нова заявка (Інше) • #{app_id}</b>\n"
        f"▪︎ Місце: {html.escape(entry['place'])}\n"
        f"▪︎ Опис: {html.escape(entry['description'])}\n"
        f"▪︎ ПІБ: {html.escape(d.get('full_name','не вказано'))}"
    )
    text = f"{header}\n\n{body}"
 
    media_tuple = None
    if "media_id" in d:
        media_tuple = (d["media_type"], d["media_id"])
 
    anchor_id = await send_to_targets(context, text, u.id, True, ParseMode.HTML, app_id=app_id)
    if media_tuple:
        await send_to_targets(context, "(вкладення)", u.id, True, ParseMode.HTML, media=media_tuple, app_id=app_id)
 
    entry["admin_group_msg_id"] = anchor_id
    applications.append(entry)
    save_applications()
 
    await update.message.reply_text(
        "✅ Дякуємо! Заявку надіслано.\n\nЩо далі?",
        reply_markup=post_actions_keyboard()
    )
    context.user_data.clear()
    context.user_data["state_history"] = []
    return POST_ACTION
 
 
async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    hist = context.user_data.get("state_history", [])
    if not hist:
        return await to_main_menu(update, context)
    prev_state = hist.pop()
 
    if prev_state == CHOOSING_CATEGORY:
        return await to_main_menu(update, context)
 
    mapping_prompt = {
        CORP_BUILDING: ("🏫 Вкажіть корпус.\n\n" + building_list_text(), nice_ok_reply_keyboard(), CORP_BUILDING),
        CORP_BUILDING_CUSTOM: ("✍️ Введіть назву корпусу:", nice_ok_reply_keyboard(), CORP_BUILDING_CUSTOM),
        CORP_FLOOR: ("📶 Вкажіть поверх:", nice_ok_reply_keyboard(), CORP_FLOOR),
        CORP_ROOM_TYPE: ("🏷️ Оберіть тип приміщення:", ReplyKeyboardMarkup(
            [["Аудиторія", "Укриття", "Лабораторія"],
             ["Коридор", "Вбиральня", "Їдальня"],
             ["Інше (вказати)"],
             ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), CORP_ROOM_TYPE),
        CORP_ROOM_TYPE_CUSTOM: ("✍️ Вкажіть тип приміщення:", nice_ok_reply_keyboard(), CORP_ROOM_TYPE_CUSTOM),
        CORP_PROBLEM_TYPE: ("🔧 Оберіть тип проблеми:", ReplyKeyboardMarkup(
            [["Опалення/температура", "Інтернет"],
             ["Електрика/освітлення", "Меблі/інтерʼєр"],
             ["Водопостачання/каналізація"],
             ["Побутова техніка/обладнання"],
             ["Чистота/санітарний стан"],
             ["Інше (вказати)"],
             ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), CORP_PROBLEM_TYPE),
        CORP_PROBLEM_TYPE_CUSTOM: ("✍️ Вкажіть тип проблеми:", nice_ok_reply_keyboard(), CORP_PROBLEM_TYPE_CUSTOM),
        CORP_DESCRIPTION: ("📝 Опишіть проблему:", nice_ok_reply_keyboard(), CORP_DESCRIPTION),
        CORP_PHOTO_CONFIRM: ("📎 Додати фото/відео?", ReplyKeyboardMarkup(
            [["Додати", "Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), CORP_PHOTO_CONFIRM),
        CORP_PHOTO_RECEIVE: ("📎 Надішліть 1 файл (фото/відео/документ):", nice_ok_reply_keyboard(), CORP_PHOTO_RECEIVE),
        CORP_FULL_NAME: ("👤 Вкажіть ПІБ або натисніть Пропустити:", ReplyKeyboardMarkup(
            [["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), CORP_FULL_NAME),
 
        DORM_NUMBER: ("🏠 Вкажіть номер гуртожитку:", nice_ok_reply_keyboard(), DORM_NUMBER),
        DORM_ROOM_TYPE: ("🏷️ Оберіть тип приміщення:", ReplyKeyboardMarkup(
            [["Кімната", "Коридор", "Вбиральня"],
             ["Душ", "Укриття", "Кухня"],
             ["Спортзал", "Інше (вказати)"],
             ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), DORM_ROOM_TYPE),
        DORM_ROOM_TYPE_CUSTOM: ("✍️ Вкажіть локацію текстом:", nice_ok_reply_keyboard(), DORM_ROOM_TYPE_CUSTOM),
        DORM_ROOM_NUMBER: ("Вкажіть номер кімнати:", nice_ok_reply_keyboard(), DORM_ROOM_NUMBER),
        DORM_CORRIDOR_SCOPE: ("Коридор у блоці чи загального простору?", ReplyKeyboardMarkup(
            [["в блоці", "загального простору"], ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), DORM_CORRIDOR_SCOPE),
        DORM_BLOCK_ROOMS: ("Вкажіть номери кімнат блоку:", nice_ok_reply_keyboard(), DORM_BLOCK_ROOMS),
        DORM_CORRIDOR_FLOOR: ("Вкажіть поверх:", nice_ok_reply_keyboard(), DORM_CORRIDOR_FLOOR),
        DORM_KITCHEN_FLOOR: ("Вкажіть поверх:", nice_ok_reply_keyboard(), DORM_KITCHEN_FLOOR),
        DORM_PROBLEM_TYPE: ("🔧 Оберіть тип проблеми:", ReplyKeyboardMarkup(
            [["Опалення/температура", "Інтернет"],
             ["Електрика/освітлення", "Меблі/інтерʼєр"],
             ["Водопостачання/каналізація"],
             ["Побутова техніка/обладнання"],
             ["Чистота/санітарний стан"],
             ["Інше (вказати)"],
             ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), DORM_PROBLEM_TYPE),
        DORM_PROBLEM_TYPE_CUSTOM: ("✍️ Вкажіть тип проблеми:", nice_ok_reply_keyboard(), DORM_PROBLEM_TYPE_CUSTOM),
        DORM_DESCRIPTION: ("📝 Опишіть проблему:", nice_ok_reply_keyboard(), DORM_DESCRIPTION),
        DORM_PHOTO_CONFIRM: ("📎 Додати фото/відео?", ReplyKeyboardMarkup(
            [["Додати", "Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), DORM_PHOTO_CONFIRM),
        DORM_PHOTO_RECEIVE: ("📎 Надішліть 1 файл:", nice_ok_reply_keyboard(), DORM_PHOTO_RECEIVE),
        DORM_FULL_NAME: ("👤 Вкажіть ПІБ або натисніть Пропустити:", ReplyKeyboardMarkup(
            [["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), DORM_FULL_NAME),
 
        OTHER_PLACE: ("🗺️ Вкажіть місце:", nice_ok_reply_keyboard(), OTHER_PLACE),
        OTHER_DESCRIPTION: ("📝 Опишіть проблему:", nice_ok_reply_keyboard(), OTHER_DESCRIPTION),
        OTHER_PHOTO_CONFIRM: ("📎 Додати фото/відео?", ReplyKeyboardMarkup(
            [["Додати", "Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), OTHER_PHOTO_CONFIRM),
        OTHER_PHOTO_RECEIVE: ("📎 Надішліть 1 файл:", nice_ok_reply_keyboard(), OTHER_PHOTO_RECEIVE),
        OTHER_FULL_NAME: ("👤 Вкажіть ПІБ або натисніть Пропустити:", ReplyKeyboardMarkup(
            [["Пропустити"], ["🔙 Повернутись назад", "❌ Скасувати"]],
            resize_keyboard=True, one_time_keyboard=True
        ), OTHER_FULL_NAME),
    }
    msg, kb, state = mapping_prompt.get(prev_state, ("Головне меню. Оберіть дію:", post_actions_keyboard(), POST_ACTION))
    await update.message.reply_text(msg, reply_markup=kb, parse_mode=ParseMode.MARKDOWN if "Оберіть" in msg or "Опишіть" in msg else None)
    return state
 
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    context.user_data["state_history"] = []
    await update.message.reply_text("❌ Дію скасовано.", reply_markup=ReplyKeyboardRemove())
    await update.message.reply_text("Головне меню. Оберіть дію:", reply_markup=post_actions_keyboard())
    return POST_ACTION
 
 
def format_app_row(a: Dict[str, Any]) -> str:
    cid = a.get("app_id")
    cat = a.get("category", "Невідомо")
    if cat == "Навчальний корпус":
        return f"#{cid} • {cat} — {a.get('building','?')}, поверх {a.get('floor','?')}, {a.get('problem_type','?')}"
    if cat == "Гуртожиток":
        loc = a.get("room_type", "?")
        return f"#{cid} • {cat} — гурт. {a.get('dorm_number','?')}, {loc}, {a.get('problem_type','?')}"
    return f"#{cid} • {cat} — {a.get('place','?')}"
 
async def supplement_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_user.id in blocked_user_ids:
        await update.message.reply_text(
        "❌ Ви не можете надсилати повідомлення через цього бота. Вас заблоковано адміністратором"
        "\n\nЯкщо Ви вважаєте, що це помилка — зверніться до заступника Голови Студентського парламенту @bar4nka"
        )
        return ConversationHandler.END
 
    my_apps = find_applications_by_user(update.effective_user.id)
    if not my_apps:
        await update.message.reply_text(
            "ℹ️ У вас ще немає заявок для доповнення.",
            reply_markup=post_actions_keyboard()
        )
        return POST_ACTION
 
    lines = ["🗂 *Оберіть заявку для доповнення* (введіть *номер* заявки):", ""]
    for a in sorted(my_apps, key=lambda x: int(x["app_id"]), reverse=True):
        lines.append(format_app_row(a))
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN, reply_markup=ReplyKeyboardMarkup([["🔙 Повернутись назад"], ["❌ Скасувати"]], resize_keyboard=True, one_time_keyboard=True))
    return SUP_SELECT_APP
 
async def supplement_select(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    t = (update.message.text or "").strip().lstrip("#")
    if t == "🔙 Повернутись назад":
        return await to_main_menu(update, context)
    if t == "❌ Скасувати":
        return await cancel(update, context)
    if not t.isdigit():
        await update.message.reply_text("Введіть *номер* заявки (напр., 12) або скористайтесь кнопками.", parse_mode=ParseMode.MARKDOWN, reply_markup=ReplyKeyboardMarkup([["🔙 Повернутись назад"], ["❌ Скасувати"]], resize_keyboard=True, one_time_keyboard=True))
        return SUP_SELECT_APP
    app_id = int(t)
    app = find_application_by_id(app_id, user_id=update.effective_user.id)
    if not app or app.get("user_id") != update.effective_user.id:
        await update.message.reply_text("Не знайдено вашу заявку з таким номером. Спробуйте ще раз або поверніться назад.", reply_markup=ReplyKeyboardMarkup([["🔙 Повернутись назад"], ["❌ Скасувати"]], resize_keyboard=True, one_time_keyboard=True))
        return SUP_SELECT_APP
 
    context.user_data["supplement_app_id"] = app_id
    await update.message.reply_text(
        f"✍️ Введіть текст доповнення для заявки #{app_id}.\n"
        "Після надсилання він *автоматично* буде доданий до опису заявки (мітка «Оновлення від …»), "
        "а СПУ отримає сповіщення.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["🔙 Повернутись назад"], ["❌ Скасувати"]], resize_keyboard=True, one_time_keyboard=True)
    )
    return SUP_ENTER_TEXT
 
async def supplement_save(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    t = (update.message.text or "").strip()
    if t == "🔙 Повернутись назад":
        return await supplement_start(update, context)
    if t == "❌ Скасувати":
        return await cancel(update, context)
    if not t:
        await update.message.reply_text("⚠️ Введіть, будь ласка, текст доповнення.", reply_markup=ReplyKeyboardMarkup([["🔙 Повернутись назад"], ["❌ Скасувати"]], resize_keyboard=True, one_time_keyboard=True))
        return SUP_ENTER_TEXT
    app_id = context.user_data.get("supplement_app_id")
    app = find_application_by_id(int(app_id), user_id=update.effective_user.id)
    if not app or app.get("user_id") != update.effective_user.id:
        await update.message.reply_text("Сталася помилка. Спробуйте знову через меню.", reply_markup=post_actions_keyboard())
        return POST_ACTION
 
    old_desc = app.get("description", "")
    stamp = now_hm()
    app["description"] = (old_desc + f"\n\n🔁 Оновлення від {stamp}: {t}").strip()
    if "updates" not in app:
        app["updates"] = []
    app["updates"].append({"at": now_iso(), "text": t})
    save_applications()
 
    u = update.effective_user
    header = user_header(u)
    cat = app.get("category", "Заявка")
    body = (
        f"<b>Оновлення заявки • #{app_id}</b>\n"
        f"▪︎ Категорія: {html.escape(cat)}\n"
        f"▪︎ Текст: {html.escape(t)}"
    )
    text = f"{header}\n\n{body}"
 
    reply_to_id = app.get("admin_group_msg_id") or last_group_anchor_for_user(u.id)
    try:
        sent = await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=text,
            parse_mode=ParseMode.HTML,
            reply_to_message_id=reply_to_id
        )
        register_thread_message(sent.chat_id, sent.message_id, u.id, app_id=int(app_id))
    except Exception as e:
        print(f"[supplement_save] notify group err: {e}")
 
    for aid in ADMIN_IDS:
        try:
            sent = await context.bot.send_message(chat_id=aid, text=text, parse_mode=ParseMode.HTML)
            register_thread_message(sent.chat_id, sent.message_id, u.id, app_id=int(app_id))
        except Exception as e:
            print(f"[supplement_save] notify admin {aid} err: {e}")
 
    await update.message.reply_text("✅ Доповнення додано до заявки і надіслано СПУ.", reply_markup=post_actions_keyboard())
    context.user_data.clear()
    context.user_data["state_history"] = []
    return POST_ACTION
 
 
async def feedback_handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Надіслати звернення до СПУ та повернутись у головне меню."""
    if update.effective_chat.type != ChatType.PRIVATE:
        return FEEDBACK_INPUT
    if update.effective_user.id in blocked_user_ids:
        return FEEDBACK_INPUT
 
    u = update.effective_user
    header = user_header(u)
    m = update.message
 
    text = None
    if m.text and m.text not in ("🔙 Повернутись назад", "❌ Скасувати"):
        text = f"{header}\n\n{html.escape(m.text)}"
    elif m.caption:
        text = f"{header}\n\n{html.escape(m.caption)}"
    else:
        text = f"{header}\n\n[Надіслано звернення]"
 
    reply_to_id = last_group_anchor_for_user(u.id)
 
    group_msg = None
    try:
        if m.photo:
            group_msg = await context.bot.send_photo(
                chat_id=ADMIN_CHAT_ID, photo=m.photo[-1].file_id,
                caption=text, parse_mode=ParseMode.HTML, reply_to_message_id=reply_to_id
            )
        elif m.video:
            group_msg = await context.bot.send_video(
                chat_id=ADMIN_CHAT_ID, video=m.video.file_id,
                caption=text, parse_mode=ParseMode.HTML, reply_to_message_id=reply_to_id
            )
        elif m.document:
            group_msg = await context.bot.send_document(
                chat_id=ADMIN_CHAT_ID, document=m.document.file_id,
                caption=text, parse_mode=ParseMode.HTML, reply_to_message_id=reply_to_id
            )
        elif m.voice:
            group_msg = await context.bot.send_voice(
                chat_id=ADMIN_CHAT_ID, voice=m.voice.file_id,
                caption=text, parse_mode=ParseMode.HTML, reply_to_message_id=reply_to_id
            )
        elif m.video_note:
            group_msg = await context.bot.send_video_note(
                chat_id=ADMIN_CHAT_ID, video_note=m.video_note.file_id,
                reply_to_message_id=reply_to_id
            )
            aux = await context.bot.send_message(
                chat_id=ADMIN_CHAT_ID, text=text, parse_mode=ParseMode.HTML, reply_to_message_id=group_msg.message_id
            )
            register_thread_message(aux.chat_id, aux.message_id, u.id, app_id=None)
        else:
            group_msg = await context.bot.send_message(
                chat_id=ADMIN_CHAT_ID, text=text, parse_mode=ParseMode.HTML, reply_to_message_id=reply_to_id
            )
        if group_msg:
            register_thread_message(group_msg.chat_id, group_msg.message_id, u.id, app_id=None)
    except Exception as e:
        print(f"[feedback_handle] group send err: {e}")
 
    for aid in ADMIN_IDS:
        try:
            if m.photo:
                s = await context.bot.send_photo(chat_id=aid, photo=m.photo[-1].file_id, caption=text, parse_mode=ParseMode.HTML)
            elif m.video:
                s = await context.bot.send_video(chat_id=aid, video=m.video.file_id, caption=text, parse_mode=ParseMode.HTML)
            elif m.document:
                s = await context.bot.send_document(chat_id=aid, document=m.document.file_id, caption=text, parse_mode=ParseMode.HTML)
            elif m.voice:
                s = await context.bot.send_voice(chat_id=aid, voice=m.voice.file_id, caption=text, parse_mode=ParseMode.HTML)
            elif m.video_note:
                s = await context.bot.send_message(chat_id=aid, text=text, parse_mode=ParseMode.HTML)
            else:
                s = await context.bot.send_message(chat_id=aid, text=text, parse_mode=ParseMode.HTML)
            register_thread_message(s.chat_id, s.message_id, u.id, app_id=None)
        except Exception as e:
            print(f"[feedback_handle] admin {aid} err: {e}")
 
    await update.message.reply_text("✅ Ваше звернення передано до СПУ. Дякуємо!", reply_markup=post_actions_keyboard())
    return POST_ACTION
 
 
def app_short_context(app: Dict[str, Any]) -> str:
    """Короткий контекст заявки для користувача у відповідях адміна."""
    app_id = app.get("app_id")
    cat = app.get("category", "Заявка")
    if cat == "Навчальний корпус":
        return f"#{app_id} — {cat}: {app.get('building','?')}, поверх {app.get('floor','?')}"
    if cat == "Гуртожиток":
        return f"#{app_id} — {cat}: гурт. {app.get('dorm_number','?')}, {app.get('room_type','?')}"
    if cat == "Інше":
        return f"#{app_id} — {cat}: {app.get('place','?')}"
    return f"#{app_id} — {cat}"
 
async def handle_admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Коли адмін відповідає (Reply) у групі чи в приваті боту — надіслати відповідь студенту з контекстом заявки."""
    m = update.message
    if not m or not m.reply_to_message:
        return
    if update.effective_user.id not in ADMIN_IDS:
        return
    if m.reply_to_message.from_user.id != context.bot.id:
        return
 
    uid, app_id = lookup_thread_info_by_reply(m.chat_id, m.reply_to_message.message_id)
    if not uid:
        return
 
    prefix = "📢 Відповідь від СПУ"
    if app_id:
        app = find_application_by_id(int(app_id))
        if app:
            prefix += f" щодо вашої заявки {app_short_context(app)}"
 
    try:
        if m.text:
            await context.bot.send_message(
                chat_id=uid,
                text=f"{prefix}:\n\n{html.escape(m.text)}",
                parse_mode=ParseMode.HTML
            )
        elif m.photo:
            await context.bot.send_photo(chat_id=uid, photo=m.photo[-1].file_id,
                                         caption=f"{prefix}:\n\n{html.escape(m.caption) if m.caption else ''}",
                                         parse_mode=ParseMode.HTML)
        elif m.document:
            await context.bot.send_document(chat_id=uid, document=m.document.file_id,
                                            caption=f"{prefix}:\n\n{html.escape(m.caption) if m.caption else ''}",
                                            parse_mode=ParseMode.HTML)
        elif m.voice:
            await context.bot.send_voice(chat_id=uid, voice=m.voice.file_id, caption=prefix)
        elif m.video:
            await context.bot.send_video(chat_id=uid, video=m.video.file_id,
                                         caption=f"{prefix}:\n\n{html.escape(m.caption) if m.caption else ''}",
                                         parse_mode=ParseMode.HTML)
        elif m.video_note:
            await context.bot.send_video_note(chat_id=uid, video_note=m.video_note.file_id)
            await context.bot.send_message(chat_id=uid, text=prefix)
        elif m.sticker:
            await context.bot.send_sticker(chat_id=uid, sticker=m.sticker.file_id)
            await context.bot.send_message(chat_id=uid, text=prefix)
        else:
            await context.bot.send_message(chat_id=uid, text=f"{prefix}.")
        await m.reply_text("✅ Відповідь надіслано студенту.")
    except Exception as e:
        print(f"[handle_admin_reply] deliver err: {e}")
        await m.reply_text("⚠️ Не вдалося надіслати відповідь студенту.")
 
 
async def corp_confirm_invalid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "⚠️ Будь ласка, натисніть кнопку *Відправити* або скористайтесь кнопками нижче.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Відправити"], ["🔙 Повернутись назад", "❌ Скасувати"]], resize_keyboard=True)
    )
    return CORP_CONFIRM
 
async def dorm_confirm_invalid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "⚠️ Будь ласка, натисніть кнопку *Відправити* або скористайтесь кнопками нижче.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Відправити"], ["🔙 Повернутись назад", "❌ Скасувати"]], resize_keyboard=True)
    )
    return DORM_CONFIRM
 
async def other_confirm_invalid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "⚠️ Будь ласка, натисніть кнопку *Відправити* або скористайтесь кнопками нижче.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboardMarkup([["Відправити"], ["🔙 Повернутись назад", "❌ Скасувати"]], resize_keyboard=True)
    )
    return OTHER_CONFIRM
 
 
def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()
 
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            POST_ACTION: [
                MessageHandler(filters.Regex("^(Нова заявка 📝|Доповнити заявку ➕|Звернення до СПУ 💬)$"), post_action_router),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, post_action_router),
            ],
 
            CHOOSING_CATEGORY: [
                MessageHandler(filters.Regex("^(Навчальний корпус|Гуртожиток|Інше \\(вказати\\))$"), choose_category),
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), to_main_menu),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, start_invalid_category_input),
            ],
 
            CORP_BUILDING: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_building)
            ],
            CORP_BUILDING_CUSTOM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_building_custom)
            ],
            CORP_FLOOR: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_floor)
            ],
            CORP_ROOM_TYPE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_room_type)
            ],
            CORP_ROOM_TYPE_CUSTOM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_room_type_custom)
            ],
            CORP_PROBLEM_TYPE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_problem_type)
            ],
            CORP_PROBLEM_TYPE_CUSTOM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_problem_type_custom)
            ],
            CORP_DESCRIPTION: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_description)
            ],
            CORP_PHOTO_CONFIRM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^(Додати|Пропустити)$"), corp_photo_confirm),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_photo_confirm),  # перестраховка
            ],
            CORP_PHOTO_RECEIVE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.PHOTO | filters.VIDEO | filters.Document.ALL, corp_photo_receive)
            ],
            CORP_FULL_NAME: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_full_name)
            ],
            CORP_CONFIRM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^Відправити$"), corp_confirm),
                MessageHandler(filters.TEXT & ~filters.COMMAND, corp_confirm_invalid),
            ],
 
            DORM_NUMBER: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_number)
            ],
            DORM_ROOM_TYPE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_room_type)
            ],
            DORM_ROOM_TYPE_CUSTOM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_room_type_custom)
            ],
            DORM_ROOM_NUMBER: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_room_number)
            ],
            DORM_CORRIDOR_SCOPE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^(в блоці|загального простору)$"), dorm_corridor_scope)
            ],
            DORM_BLOCK_ROOMS: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_block_rooms)
            ],
            DORM_CORRIDOR_FLOOR: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_corridor_floor)
            ],
            DORM_KITCHEN_FLOOR: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_kitchen_floor)
            ],
            DORM_PROBLEM_TYPE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_problem_type)
            ],
            DORM_PROBLEM_TYPE_CUSTOM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_problem_type_custom)
            ],
            DORM_DESCRIPTION: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_description)
            ],
            DORM_PHOTO_CONFIRM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^(Додати|Пропустити)$"), dorm_photo_confirm),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_photo_confirm),
            ],
            DORM_PHOTO_RECEIVE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.PHOTO | filters.VIDEO | filters.Document.ALL, dorm_photo_receive)
            ],
            DORM_FULL_NAME: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_full_name)
            ],
            DORM_CONFIRM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^Відправити$"), dorm_confirm),
                MessageHandler(filters.TEXT & ~filters.COMMAND, dorm_confirm_invalid),
            ],
 
            OTHER_PLACE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, other_place)
            ],
            OTHER_DESCRIPTION: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, other_description)
            ],
            OTHER_PHOTO_CONFIRM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^(Додати|Пропустити)$"), other_photo_confirm),
                MessageHandler(filters.TEXT & ~filters.COMMAND, other_photo_confirm),
            ],
            OTHER_PHOTO_RECEIVE: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.PHOTO | filters.VIDEO | filters.Document.ALL, other_photo_receive)
            ],
            OTHER_FULL_NAME: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, other_full_name)
            ],
            OTHER_CONFIRM: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), go_back),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^Відправити$"), other_confirm),
                MessageHandler(filters.TEXT & ~filters.COMMAND, other_confirm_invalid),
            ],
 
            FEEDBACK_INPUT: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), to_main_menu),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.Regex("^(Нова заявка 📝|Доповнити заявку ➕|Звернення до СПУ 💬)$"), post_action_router),
                MessageHandler((filters.TEXT | filters.PHOTO | filters.VIDEO | filters.Document.ALL | filters.VOICE | filters.VIDEO_NOTE) & ~filters.COMMAND, feedback_handle),
            ],
 
            SUP_SELECT_APP: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), to_main_menu),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, supplement_select)
            ],
            SUP_ENTER_TEXT: [
                MessageHandler(filters.Regex("^🔙 Повернутись назад$"), supplement_start),
                MessageHandler(filters.Regex("^❌ Скасувати$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, supplement_save)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
 
    app.add_handler(conv)
 
    app.add_handler(CommandHandler("block", cmd_block))
    app.add_handler(CommandHandler("unblock", cmd_unblock))
    app.add_handler(CommandHandler("chatid", cmd_chatid))
    app.add_handler(CommandHandler("list", cmd_list))
    app.add_handler(CommandHandler("app", cmd_app))
    app.add_handler(CommandHandler("users", cmd_users))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("search", cmd_search))
 
    app.add_handler(ChatMemberHandler(on_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
 
    app.add_handler(MessageHandler(
        (filters.Chat(TARGET_CHAT_IDS) | (filters.ChatType.PRIVATE & filters.User(ADMIN_IDS))) & filters.REPLY,
        handle_admin_reply
    ))
 
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, lambda u, c: None))
 
    app.run_polling()
 
 
if __name__ == "__main__":
    main()
