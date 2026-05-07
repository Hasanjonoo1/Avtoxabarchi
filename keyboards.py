from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
    KeyboardButtonRequestChat,
    KeyboardButtonRequestUsers,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder


# ─── Asosiy menyu (Tasdiqlanganlar uchun) ────────────────────────────────────
def main_menu(is_admin: bool = False, is_connected: bool = False) -> ReplyKeyboardMarkup:
    buttons = []
    
    if is_admin:
        buttons.append([KeyboardButton(text="🛠️ Admin Panel")])
    
    buttons.append([
        KeyboardButton(text="📋 Guruhlar ro'yxati")
    ])
    
    buttons.append([
        KeyboardButton(text="📤 Xabar yuborish"),
        KeyboardButton(text="🕒 Yuboriladigan xabarlar"),
    ])
    
    buttons.append([
        KeyboardButton(text="🔗 Akkauntni ulash"),
        KeyboardButton(text="🔌 Akkauntni uzish"),
    ])

    # Ma'lumotlar bo'limi (2x2 grid)
    buttons.append([
        KeyboardButton(text="ℹ️ Bot Haqida"),
        KeyboardButton(text="📑 Qo'llanma")
    ])
    
    info_row = [KeyboardButton(text="📢 Yangiliklar")]
    if not is_admin:
        info_row.append(KeyboardButton(text="👨‍💻 Adminga bog'lanish"))
    buttons.append(info_row)
    
    return ReplyKeyboardMarkup(
        keyboard=buttons,
        resize_keyboard=True,
        input_field_placeholder="Menyu tanlang...",
    )



# ─── Ruxsat so'rash ──────────────────────────────────────────────────────────
def request_access_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💳 Obuna bo'lish")],
            [KeyboardButton(text="ℹ️ Bot Haqida"), KeyboardButton(text="📑 Qo'llanma")],
            [KeyboardButton(text="📢 Yangiliklar"), KeyboardButton(text="👨‍💻 Adminga bog'lanish")]
        ],
        resize_keyboard=True,
    )


def contact_admin_inline_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="👨‍💻 Adminga yozish", url="https://t.me/Zolotoy_Dasturchi")
    return builder.as_markup()


def subscription_plans_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="1 oy — 25 000 so'm", callback_data="apply_plan:1")
    builder.button(text="3 oy — 75 000 so'm", callback_data="apply_plan:3")
    builder.button(text="6 oy — 150 000 so'm", callback_data="apply_plan:6")
    builder.button(text="12 oy — 300 000 so'm", callback_data="apply_plan:12")
    builder.adjust(1)
    return builder.as_markup()


# ─── Admin panel uchun kptv ──────────────────────────────────────────────────
def admin_menu() -> ReplyKeyboardMarkup:
    return main_menu(is_admin=True, is_connected=True)


def admin_panel_inline_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="👥 Foydalanuvchilar", callback_data="admin_users")
    builder.button(text="📢 Xabar yuborish", callback_data="admin_broadcast")
    builder.button(text="📝 Matnlarni tahrirlash", callback_data="admin_content")
    builder.button(text="👑 Adminlar", callback_data="admin_manage_admins")
    builder.button(text="🔙 Asosiy menyu", callback_data="admin_to_main")
    builder.adjust(1)
    return builder.as_markup()

def content_edit_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="ℹ️ Bot haqida", callback_data="edit_content:about")
    builder.button(text="📑 Qo'llanma", callback_data="edit_content:guide")
    builder.button(text="📢 Yangiliklar", callback_data="edit_content:news")
    builder.button(text="👨‍💻 Admin linki", callback_data="edit_content:admin_link")
    builder.button(text="🔙 Orqaga", callback_data="admin_panel_back")
    builder.adjust(2)
    return builder.as_markup()

def admins_list_keyboard(admins: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for a in admins:
        builder.button(text=f"👤 {a['full_name']}", callback_data=f"view_admin:{a['telegram_id']}")
    builder.button(text="➕ Admin qo'shish", callback_data="add_admin_start")
    builder.button(text="🔙 Orqaga", callback_data="admin_panel_back")
    builder.adjust(1)
    return builder.as_markup()


def connect_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔗 Akkaunt ulash")],
        ],
        resize_keyboard=True,
    )


# ─── Admin Tasdiqlash (Inline) ──────────────────────────────────────────────
def approval_keyboard(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Tasdiqlash", callback_data=f"approve:{user_id}")
    builder.button(text="❌ Rad etish", callback_data=f"reject:{user_id}")
    builder.adjust(2)
    return builder.as_markup()


def duration_selection_keyboard(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    durations = [
        ("1 oy", f"dur:{user_id}:1"),
        ("3 oy", f"dur:{user_id}:3"),
        ("6 oy", f"dur:{user_id}:6"),
        ("12 oy (1 yil)", f"dur:{user_id}:12"),
    ]
    for text, cb in durations:
        builder.button(text=text, callback_data=cb)
        
    builder.button(text="✏️ Qo'lda kun kiritish", callback_data=f"manual_days:{user_id}")
    builder.adjust(2, 2, 1)
    return builder.as_markup()


def broadcast_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Tasdiqlayman", callback_data="broadcast_confirm")
    builder.button(text="❌ Bekor qilish", callback_data="broadcast_cancel")
    builder.adjust(2)
    return builder.as_markup()


# ─── Interval tanlash ────────────────────────────────────────────────────────
def interval_keyboard(quiet_hours: bool = True) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    intervals = [
        ("Bir marta", "once"),
        ("3 daqiqa", "int:3"),
        ("5 daqiqa", "int:5"),
        ("10 daqiqa", "int:10"),
        ("20 daqiqa", "int:20"),
    ]
    for text, cb in intervals:
        builder.button(text=text, callback_data=cb)
    
    q_text = "🌙 Sokin soatlar: ON" if quiet_hours else "🌙 Sokin soatlar: OFF"
    builder.button(text=q_text, callback_data="toggle_quiet")
    
    builder.button(text="❌ Bekor qilish", callback_data="send_cancel")
    builder.adjust(2, 2, 1, 1, 1)
    return builder.as_markup()


def groups_keyboard(groups: list, selected_ids: set, page: int = 1) -> InlineKeyboardMarkup:
    """Guruhlarni tanlash uchun keyboard."""
    builder = InlineKeyboardBuilder()
    
    # 1. Navigatsiya va Amallar
    builder.button(text="✅ Barchasini tanlash", callback_data=f"sel_all:{page}")
    builder.button(text="❌ Barchasini o'chirish", callback_data=f"desel_all:{page}")
    
    # 2. Guruhlar
    per_page = 10
    start = (page - 1) * per_page
    end = start + per_page
    current_page_groups = groups[start:end]
    
    for g in current_page_groups:
        is_sel = g['chat_id'] in selected_ids
        icon = "✅" if is_sel else "➕"
        builder.button(
            text=f"{icon} {g['title']}", 
            callback_data=f"tg_grp:{g['chat_id']}:{page}"
        )
    
    # 3. Pagination
    nav_buttons = []
    if page > 1:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"grp_page:{page-1}"))
    if end < len(groups):
        nav_buttons.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"grp_page:{page+1}"))
    
    if nav_buttons:
        builder.row(*nav_buttons)
    
    # 4. Yakunlash
    builder.row(InlineKeyboardButton(text="✅ TAYYOR (Saqlash)", callback_data="grp_done"))
    
    # Adjustments: Top actions 2, Groups 1 each, Nav row handled by builder.row, Done row handled by builder.row
    builder.adjust(2, *([1] * len(current_page_groups)))
    
    return builder.as_markup()


# ─── Vazifalarni boshqarish ────────────────────────────────────────────────────
def tasks_keyboard(tasks: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for task in tasks:
        text = task["text"][:20] + "..." if len(task["text"]) > 20 else task["text"]
        builder.button(text=f"🛑 To'xtatish ({task['interval_min']}m): {text}", callback_data=f"stop_task:{task['id']}")
    builder.adjust(1)
    return builder.as_markup()


def send_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Tasdiqlash", callback_data="send_confirm")
    builder.button(text="❌ Bekor", callback_data="send_cancel")
    builder.adjust(2)
    return builder.as_markup()


def yes_no_keyboard(yes_cb: str, no_cb: str = "cancel") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Ha", callback_data=yes_cb)
    builder.button(text="❌ Yo'q", callback_data=no_cb)
    builder.adjust(2)
    return builder.as_markup()
