import logging
import json as _json
from datetime import datetime
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, PreCheckoutQuery
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

import database as db
import userbot
from config import ADMIN_IDS
from keyboards import (
    main_menu, request_access_keyboard, approval_keyboard, 
    tasks_keyboard, duration_selection_keyboard, interval_keyboard,
    subscription_plans_keyboard, contact_admin_inline_keyboard,
    groups_keyboard
)
from handlers.admin import SendState

logger = logging.getLogger(__name__)
router = Router()
class ConnectStates(StatesGroup):
    waiting_for_phone = State()
    waiting_for_code = State()
    waiting_for_password = State()

class GroupsState(StatesGroup):
    browsing = State()

class SendState(StatesGroup):
    writing_message = State()
    choosing_interval = State()


@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot):
    bot_user = await bot.get_me()
    bot_name = bot_user.full_name
    uid = message.from_user.id
    is_admin = await db.is_admin(uid)
    await db.add_user(uid, message.from_user.full_name, message.from_user.username)

    db_user = await db.get_user(uid)
    
    # Admin bo'lsa — to'g'ridan-to'g'ri kirish
    if is_admin:
        is_conn = userbot.is_connected(uid)
        exp = db_user['expires_at'] if db_user and db_user['expires_at'] else "Cheksiz"
        await message.answer(
            f"🛠️ <b>Admin sifatida xush kelibsiz!</b>\n\n"
            f"🚗 <b>{bot_name}</b> — Avtomobil guruhlariga avtomatik xabar yuborish tizimi.\n"
            f"📅 Obuna muddati: <b>{exp}</b>",
            reply_markup=main_menu(is_admin=True, is_connected=is_conn),
            parse_mode="HTML",
        )
        return
    
    # Yangi foydalanuvchi yoki tasdiqlanmagan
    if not db_user or not db_user['is_approved']:
        await message.answer(
            "👋 <b>Xush kelibsiz!</b>\n\n"
            f"🚗 <b>{bot_name}</b> — Avtomobil guruhlariga avtomatik xabar yuborish tizimi.\n\n"
            "Botdan foydalanish uchun obuna bo'lishingiz kerak. Iltimos, pastdagi tugmani bosing.",
            reply_markup=request_access_keyboard(),
            parse_mode="HTML",
        )
        return
    
    # Tasdiqlangan — muddatni tekshirish
    expires_at = db_user['expires_at']
    if expires_at:
        try:
            exp_date = datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S")
            if exp_date < datetime.now():
                await message.answer(
                    "⚠️ <b>Obuna muddatingiz tugagan!</b>\n\n"
                    f"📅 Tugagan sana: <b>{expires_at}</b>\n\n"
                    "Obunani uzaytirish uchun admin bilan bog'laning.",
                    reply_markup=request_access_keyboard(),
                    parse_mode="HTML",
                )
                return
        except:
            pass
    
    is_conn = userbot.is_connected(uid)
    exp = expires_at if expires_at else "Noma'lum"
    await message.answer(
        f"🙂 <b>Qayta xush kelibsiz!</b>\n\n"
        f"🚗 <b>{bot_name}</b> — Avtomobil guruhlariga avtomatik xabar yuborish tizimi.\n"
        f"📅 Obuna muddati: <b>{exp}</b> gacha.",
        reply_markup=main_menu(is_admin=False, is_connected=is_conn),
        parse_mode="HTML",
    )


@router.message(F.text == "💳 Obuna bo'lish")
async def request_subscription(message: Message):
    text = (
        "💳 <b>Obuna bo'lish uchun tarifni tanlang:</b>\n\n"
        "• 1 oylik obuna — <b>25 000 so'm</b>\n"
        "• 3 oylik obuna — <b>75 000 so'm</b>\n"
        "• 6 oylik obuna — <b>150 000 so'm</b>\n"
        "• 12 oylik obuna — <b>300 000 so'm</b>\n\n"
        "🏦 <b>To'lov uchun rekvizitlar:</b>\n"
        "💳 Karta: <code>5614 6838 4816 9553</code>\n"
        "🏦 Bank: <b>Agrobank (Uzcard)</b>\n"
        "📱 Ulangan nomer: <b>+998998683335</b>\n"
        "👤 Qabul qiluvchi: <b>Bozarov Bekzod</b>\n\n"
        "<i>To'lovni amalga oshirgandan so'ng, quyida o'zingizga mos tarifni tanlang va adminga skrinshot yuboring.</i>"
    )
    await message.answer(text, reply_markup=subscription_plans_keyboard(), parse_mode="HTML")


@router.callback_query(F.data.startswith("apply_plan:"))
async def apply_plan_cb(callback: CallbackQuery, bot: Bot):
    plan_months = callback.data.split(":")[1]
    user = callback.from_user
    uid = user.id
    
    plan_text = f"{plan_months} oylik"
    price = {
        "1": "25 000",
        "3": "75 000",
        "6": "150 000",
        "12": "300 000"
    }.get(plan_months, "No'malum")
    username = f"@{user.username}" if user.username else "Mavjud emas"

    # Barcha adminlarga yuborish
    all_admins = await db.get_all_admins()
    for admin_data in all_admins:
        admin_id = admin_data['telegram_id']
        try:
            await bot.send_message(
                admin_id,
                f"📩 <b>Yangi obuna arizasi!</b>\n\n"
                f"👤 Ism: <b>{user.full_name}</b>\n"
                f"🌐 Username: <b>{username}</b>\n"
                f"🆔 ID: <code>{uid}</code>\n"
                f"📦 Tarif: <b>{plan_text} ({price} so'm)</b>\n\n"
                f"Tasdiqlaysizmi?",
                reply_markup=approval_keyboard(uid),
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"Admin {admin_id} ga xabar yuborishda xato: {e}")

    admin_link = await db.get_content("admin_link", "Zolotoy_Dasturchi")
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ To'lov qildim (Skrinshot yuborish)", url=f"https://t.me/{admin_link.replace('@', '')}")

    await callback.message.edit_text(
        f"⏳ <b>Arizangiz qabul qilindi!</b>\n\n"
        f"Tanlangan tarif: <b>{plan_text}</b>\n\n"
        f"💳 Iltimos, yuqoridagi rekvizitlarga to'lovni amalga oshirib, chek (skrinshot)ni pastdagi tugma orqali adminga yuboring.",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.pre_checkout_query()
async def process_pre_checkout_query(pre_checkout_query: PreCheckoutQuery, bot: Bot):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)

@router.message(F.successful_payment)
async def process_successful_payment(message: Message):
    uid = message.from_user.id
    # 30 kunga uzaytirish
    await db.extend_subscription(uid, 30)
    
    db_user = await db.get_user(uid)
    new_exp = db_user['expires_at']
    
    await message.answer(
        "🎉 <b>Muvaffaqiyatli to'lov!</b>\n\n"
        f"Obunangiz 30 kunga uzaytirildi.\n📅 Yangi muddat: <b>{new_exp}</b> gacha.\n"
        "Xizmatdan cheklovsiz foydalanishingiz mumkin! 🚀",
        parse_mode="HTML"
    )


@router.message(F.text == "ℹ️ Bot Haqida")
async def bot_info(message: Message):
    text = await db.get_content("about", "🤖 <b>Avto Xabarchi Bot</b>\n\nGuruhlarga avtomatik xabar yuborish xizmati.")
    await message.answer(text, parse_mode="HTML")

@router.message(F.text == "📑 Qo'llanma")
async def bot_guide(message: Message):
    text = await db.get_content("guide", "📖 <b>Botdan foydalanish:</b>\n\n1. Akkaunt ulang.\n2. Guruhlarni tanlang.\n3. Xabar yuboring.")
    await message.answer(text, parse_mode="HTML")

@router.message(F.text == "📢 Yangiliklar")
async def bot_news(message: Message):
    text = await db.get_content("news", "📢 <b>Yangiliklar yo'q.</b>")
    await message.answer(text, parse_mode="HTML")

@router.message(F.text == "👨‍💻 Adminga bog'lanish")
async def contact_admin(message: Message):
    admin_link = await db.get_content("admin_link", "Zolotoy_Dasturchi")
    builder = InlineKeyboardBuilder()
    builder.button(text="👨‍💻 Adminga yozish", url=f"https://t.me/{admin_link.replace('@', '')}")
    await message.answer(
        "👨‍💻 <b>Savollaringiz bo'lsa adminga murojaat qiling:</b>", 
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )



# ─── Vazifalarni ko'rishi ───
@router.message(F.text == "🕒 Yuboriladigan xabarlar")
async def show_my_tasks(message: Message):

    
    tasks = await db.get_user_tasks(message.from_user.id)
    if not tasks:
        await message.answer("ℹ️ Sizda aktiv takroriy vazifalar yo'q.")
        return
    
    await message.answer(
        "🕒 <b>Sizning aktiv vazifalaringiz:</b>\n"
        "To'xtatish uchun ustiga bosing:",
        reply_markup=tasks_keyboard(tasks),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("stop_task:"))
async def stop_task_callback(callback: CallbackQuery):
    task_id = int(callback.data.split(":")[1])
    await db.stop_task(task_id)
    await callback.answer("✅ Vazifa to'xtatildi.")
    await callback.message.delete()


@router.message(F.text == "ℹ️ Bot Haqida")
async def show_bot_info(message: Message, bot: Bot):
    bot_obj = await bot.get_me()
    bot_name = bot_obj.full_name
    
    text = (
        f"🤖 <b>{bot_name} — Tezkor va ishonchli xabarchi!</b>\n\n"
        "Ushbu bot orqali siz o'z xabarlaringizni Telegram guruhlariga "
        "avtomatik va belgilangan vaqt oralig'ida yuborishingiz mumkin.\n\n"
        "🌟 <b>Botning asosiy imkoniyatlari:</b>\n"
        "✅ 10 tagacha matn variantini qo'shish (spamga tushmaslik uchun)\n"
        "✅ Rasm va videolar bilan ishlash\n"
        "✅ Sokin soatlar (tunda xabarlarni to'xtatish)\n"
        "✅ Qulay boshqaruv\n\n"
        "💳 <b>Obuna narxlari:</b>\n"
        "🔹 1 oy — <b>50 000 so'm</b>\n"
        "🔹 3 oy — <b>130 000 so'm</b> (Ekonom)\n"
        "🔹 6 oy — <b>250 000 so'm</b> (Premium)\n"
        "🔹 12 oy — <b>500 000 so'm</b> (VIP - 2 oy tekin!)\n\n"
        "Foydalanish uchun 'Obuna bo'lish' tugmasini bosing."
    )
    await message.answer(text, parse_mode="HTML")





@router.message(F.chat_shared)
async def on_chat_shared(message: Message):
    """Native picker'dan ham qo'shish imkonini qoldiramiz (masalan qidiruv uchun)."""
    chat_id = message.chat_shared.chat_id
    title = message.chat_shared.title or f"Chat {chat_id}"
    username = message.chat_shared.username
    admin_id = message.from_user.id
    
    await db.execute(
        "INSERT OR REPLACE INTO selected_groups (admin_id, chat_id, chat_title, chat_username) VALUES (?, ?, ?, ?)",
        (admin_id, chat_id, title, username)
    )
    
    # Jildni sinxronizatsiya qilish
    groups = await db.get_selected_groups(admin_id)
    chat_ids = [g['chat_id'] for g in groups]
    await userbot.sync_xabarchi_folder(admin_id, chat_ids)
    
    await message.answer(
        f"✅ <b>Guruh qo'shildi!</b>\n\n"
        f"👤 Nomi: <b>{title}</b>\n"
        f"🔗 Username: @{username or 'yoq'}\n\n"
        f"📂 'Xabarchi' jildi yangilandi.",
        parse_mode="HTML"
    )

# ─── Guruhlar boshqaruvi ──────────────────────────────────────────────────────
class GroupsState(StatesGroup):
    browsing = State()

@router.message(Command("groups"))
@router.message(F.text == "📋 Guruhlar ro'yxati")
async def cmd_groups(message: Message, state: FSMContext):
    uid = message.from_user.id
    if not userbot.is_connected(uid):
        await message.answer("⚠️ Avval akkauntni ulang (👤 Akkaunt bo'limi).")
        return
    
    await message.answer("⏳ Guruhlar yuklanmoqda...")
    groups = await userbot.get_groups(uid)
    if not groups:
        await message.answer("❌ Hech qanday guruh topilmadi.")
        return
        
    selected = await db.get_selected_groups(uid)
    selected_ids = {g["chat_id"] for g in selected}
    
    await state.update_data(groups=groups, page=1)
    await state.set_state(GroupsState.browsing)
    
    await message.answer(
        "📋 <b>Guruhlar ro'yxati:</b>\n"
        "Guruhlarni tanlang (✅ - qo'shilgan):",
        reply_markup=groups_keyboard(groups, selected_ids, page=1),
        parse_mode="HTML"
    )

@router.callback_query(GroupsState.browsing, F.data.startswith("tg_grp:"))
async def toggle_group_cb(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    chat_id = int(parts[1])
    page = int(parts[2])
    uid = callback.from_user.id
    
    data = await state.get_data()
    groups = data.get("groups", [])
    ginfo = next((g for g in groups if g['chat_id'] == chat_id), None)
    
    if not ginfo:
        await callback.answer("❌ Xatolik: Guruh topilmadi.")
        return

    await db.toggle_group(uid, chat_id, ginfo['title'], ginfo.get('username'))
    
    # Jildni sinxronizatsiya qilish
    updated_selected = await db.get_selected_groups(uid)
    chat_ids = [g['chat_id'] for g in updated_selected]
    await userbot.sync_xabarchi_folder(uid, chat_ids)
    
    # Keyboardni yangilash
    selected_ids = {g['chat_id'] for g in updated_selected}
    await callback.message.edit_reply_markup(
        reply_markup=groups_keyboard(groups, selected_ids, page=page)
    )
    await callback.answer()

@router.callback_query(GroupsState.browsing, F.data.startswith("grp_page:"))
async def change_page_cb(callback: CallbackQuery, state: FSMContext):
    page = int(callback.data.split(":")[1])
    data = await state.get_data()
    groups = data.get("groups", [])
    uid = callback.from_user.id
    
    await state.update_data(page=page)
    selected = await db.get_selected_groups(uid)
    selected_ids = {g['chat_id'] for g in selected}
    
    await callback.message.edit_reply_markup(
        reply_markup=groups_keyboard(groups, selected_ids, page=page)
    )
    await callback.answer()

@router.callback_query(GroupsState.browsing, F.data.startswith("sel_all:"))
async def select_all_cb(callback: CallbackQuery, state: FSMContext):
    page = int(callback.data.split(":")[1])
    data = await state.get_data()
    groups = data.get("groups", [])
    uid = callback.from_user.id
    
    async with db.aiosqlite.connect(db.DB_NAME) as db_conn:
        for g in groups:
            await db_conn.execute(
                "INSERT OR REPLACE INTO selected_groups (admin_id, chat_id, chat_title, chat_username) VALUES (?, ?, ?, ?)",
                (uid, g['chat_id'], g['title'], g.get('username'))
            )
        await db_conn.commit()
        
    updated_selected = await db.get_selected_groups(uid)
    chat_ids = [g['chat_id'] for g in updated_selected]
    await userbot.sync_xabarchi_folder(uid, chat_ids)
    
    selected_ids = {g['chat_id'] for g in updated_selected}
    await callback.message.edit_reply_markup(
        reply_markup=groups_keyboard(groups, selected_ids, page=page)
    )
    await callback.answer("✅ Barcha guruhlar tanlandi!")

@router.callback_query(GroupsState.browsing, F.data.startswith("desel_all:"))
async def deselect_all_cb(callback: CallbackQuery, state: FSMContext):
    page = int(callback.data.split(":")[1])
    data = await state.get_data()
    groups = data.get("groups", [])
    uid = callback.from_user.id
    
    chat_ids_to_remove = [g['chat_id'] for g in groups]
    async with db.aiosqlite.connect(db.DB_NAME) as db_conn:
        placeholders = ",".join(["?"] * len(chat_ids_to_remove))
        await db_conn.execute(f"DELETE FROM selected_groups WHERE admin_id = ? AND chat_id IN ({placeholders})", [uid] + chat_ids_to_remove)
        await db_conn.commit()
        
    updated_selected = await db.get_selected_groups(uid)
    selected_ids = {g['chat_id'] for g in updated_selected}
    await callback.message.edit_reply_markup(
        reply_markup=groups_keyboard(groups, selected_ids, page=page)
    )
    await callback.answer("❌ Tanlov bekor qilindi!")

@router.callback_query(GroupsState.browsing, F.data == "grp_done")
async def groups_done_cb(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("✅ Guruhlar saqlandi! \n\n📤 <b>Xabar yuborish</b> tugmasini bosib vazifa yaratishingiz mumkin.", parse_mode="HTML")

# ─── Xabar yuborish (Interval bilan) ──────────────────────────────────────────

@router.message(Command("send"))
@router.message(F.text == "📤 Xabar yuborish")
async def cmd_send(message: Message, state: FSMContext):
    uid = message.from_user.id
    if not userbot.is_connected(uid):
        await message.answer("⚠️ Avval akkauntni ulang (👤 Akkaunt bo'limi).")
        return
    
    selected = await db.get_selected_groups(uid)
    if not selected:
        await message.answer("❌ Guruhlar tanlanmagan! Avval 📋 <b>Guruhlar ro'yxati</b> bo'limidan guruhlarni tanlang.", parse_mode="HTML")
        return
        
    await state.set_state(SendState.writing_message)
    await state.update_data(media_id=None, media_type=None)
    sent = await message.answer(
        f"✏️ <b>Yubormoqchi bo'lgan xabaringizni yozing:</b>\n"
        f"(Xabar {len(selected)} ta guruhga yuboriladi)\n\n"
        f"💡 <i>Anti-Spam: Agar xabaringizni bir nechta variantda yubormoqchi bo'lsangiz, ularni <code>|||</code> bilan ajratib yozing.\n"
        f"Masalan: <code>Salom hammaga! ||| Assalomu alaykum! ||| Xayrli kun!</code></i>",
        parse_mode="HTML"
    )
    await state.update_data(last_msg_id=sent.message_id)

@router.message(SendState.writing_message)
async def receive_msg(message: Message, state: FSMContext):
    text = message.caption or message.text or ""
    media_id, media_type = None, None
    if message.photo: media_id, media_type = message.photo[-1].file_id, "photo"
    elif message.video: media_id, media_type = message.video.file_id, "video"

    data = await state.get_data()
    last_msg_id = data.get("last_msg_id")
    
    # UI tozalash
    if last_msg_id:
        try: await message.bot.delete_message(message.chat.id, last_msg_id)
        except: pass
    try: await message.delete()
    except: pass

    if media_id:
        await state.update_data(media_id=media_id, media_type=media_type)
    
    await state.update_data(text=text)
    await state.set_state(SendState.choosing_interval)
    await state.update_data(quiet_hours=True)
    
    sent = await message.answer(
        "🕒 <b>Xabar yuborish oralig'ini tanlang:</b>",
        reply_markup=interval_keyboard(True),
        parse_mode="HTML"
    )
    await state.update_data(last_msg_id=sent.message_id)

@router.callback_query(SendState.choosing_interval, F.data == "toggle_quiet")
async def toggle_quiet_cb(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    current = data.get("quiet_hours", True)
    new_val = not current
    await state.update_data(quiet_hours=new_val)
    await callback.message.edit_reply_markup(reply_markup=interval_keyboard(new_val))
    await callback.answer(f"Sokin soatlar: {'YOQILDI' if new_val else 'O''CHIRILDI'}")

@router.callback_query(SendState.choosing_interval, F.data.startswith("int:"))
async def set_interval_cb(callback: CallbackQuery, state: FSMContext):
    interval = int(callback.data.split(":")[1])
    uid = callback.from_user.id
    data = await state.get_data()
    
    selected = await db.get_selected_groups(uid)
    chat_ids = [g["chat_id"] for g in selected]
    
    # Faqat 1 ta aktiv vazifa bo'lishi kerak
    await db.stop_user_tasks(uid)
    
    text = data.get("text", "")
    media_id = data.get("media_id")
    media_type = data.get("media_type")
    quiet = data.get("quiet_hours", True)
    
    q_start = "23:00" if quiet else None
    q_end = "06:00" if quiet else None
    
    await db.add_scheduled_task(uid, text, media_id, media_type, chat_ids, interval, q_start, q_end)
    await state.clear()
    
    res_text = "✅ <b>Vazifa muvaffaqiyatli saqlandi!</b>\n\n"
    res_text += f"⏱ Interval: <b>{interval} daqiqa</b>\n"
    if quiet:
        res_text += "🌙 Sokin soatlar: <b>23:00 - 06:00</b>\n"
    res_text += "\nBot avtomatik ravishda xabarlarni yuborishni boshlaydi."
    
    await callback.message.edit_text(res_text, parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "send_cancel")
async def send_cancel_cb(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Xabar yuborish bekor qilindi.")
    await callback.answer()


# ─── Akkauntni ulash flow ───
@router.message(F.text == "🔗 Akkauntni ulash")
async def start_connect(message: Message, state: FSMContext):
    uid = message.from_user.id
    if userbot.is_connected(uid):
        info = await userbot.get_me_info(uid)
        db_user = await db.get_user(uid)
        if info:
            exp = db_user['expires_at'] if db_user and db_user['expires_at'] else "Faollashtirilmagan"
            await message.answer(
                f"✅ <b>Akkauntingiz ulangan!</b>\n\n"
                f"🆔 ID: <code>{info['id']}</code>\n"
                f"👤 Ism: <b>{info['name']}</b>\n"
                f"📱 Telefon: <b>{info['phone']}</b>\n"
                f"🔗 Username: @{info['username'] or 'Yoq'}\n"
                f"📅 Obuna muddati: <b>{exp}</b> gacha",
                parse_mode="HTML"
            )
        else:
            await message.answer("✅ Akkauntingiz ulangan, lekin ma'lumotlarni yuklab bo'lmadi.")
        return
    
    await message.answer(
        "📱 <b>Akkauntni ulash uchun telefon raqamingizni yuboring:</b>\n\n"
        "Namuna: <code>+998901234567</code>",
        parse_mode="HTML"
    )
    await state.set_state(ConnectStates.waiting_for_phone)

@router.message(ConnectStates.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    phone = message.text.strip()
    if not phone or not phone.startswith("+"):
        await message.answer("❌ Noto'g'ri format. Iltimos, + belgisi bilan raqamingizni yuboring.")
        return
    
    await message.answer("⏳ Kod so'ralmoqda...")
    result = await userbot.send_code(message.from_user.id, phone)
    
    if result == "ok":
        await message.answer(
            "📩 <b>Tasdiqlash kodi yuborildi!</b>\n"
            "Kodni <b>Telegram</b> (rasmiy xizmat xabari) yoki <b>SMS</b> orqali tekshiring.\n\n"
            "⚠️ <b>Muhim:</b> Xavfsizlik yuzasidan kodni quyidagi formatlardan birida kiriting:\n\n"
            "<b>Kodni yuborish namunasi:</b>\n"
            "<code>1.2.3.4.5</code> (nuqtali)\n\n"
            "<code>1 2 3 4 5</code> (Joy tashlab)\n\n"
            "<code>1-2-3-4-5</code> (Chiziqli)",
            parse_mode="HTML"
        )
        await state.set_state(ConnectStates.waiting_for_code)
    else:
        await message.answer(f"❌ Xatolik: {result}")
        await state.clear()

@router.message(ConnectStates.waiting_for_code)
async def process_code(message: Message, state: FSMContext):
    # Faqat raqamlarni ajratib olish (nuqta va bo'shliqlarni tozalash)
    code = "".join(filter(str.isdigit, message.text))
    result = await userbot.confirm_code(message.from_user.id, code)
    
    if result.startswith("ok:"):
        parts = result.split(":")
        name, phone = parts[1], parts[2]
        await db.update_user_phone(message.from_user.id, phone)
        await message.answer(f"✅ <b>Muvaffaqiyatli ulandi!</b>\n👤 Ism: {name}\n\nEndi botni ishlatishingiz mumkin.", parse_mode="HTML")
        await state.clear()
    elif result == "need_password":
        await message.answer("🔐 2-bosqichli tasdiqlash paroli kiritilgan. Parolni yuboring:")
        await state.set_state(ConnectStates.waiting_for_password)
    else:
        await message.answer(f"❌ Xato: {result}")
        await state.clear()

@router.message(ConnectStates.waiting_for_password)
async def process_password(message: Message, state: FSMContext):
    password = message.text.strip()
    result = await userbot.confirm_2fa(message.from_user.id, password)
    
    if result.startswith("ok:"):
        parts = result.split(":")
        name, phone = parts[1], parts[2]
        await db.update_user_phone(message.from_user.id, phone)
        await message.answer(f"✅ <b>Muvaffaqiyatli ulandi!</b>\n👤 Ism: {name}\n\nEndi botni ishlatishingiz mumkin.", parse_mode="HTML")
        await state.clear()
    else:
        await message.answer(f"❌ Parol noto'g'ri: {result}")
        await state.clear()




@router.message(F.text == "🔌 Akkauntni uzish")
async def process_disconnect(message: Message):
    """Akkauntni botdan uzish va sessiyani o'chirish."""
    await userbot.disconnect(message.from_user.id)
    await message.answer(
        "🔌 <b>Akkauntingiz botdan uzildi va sessiya o'chirildi.</b>\n\n"
        "Qayta ulanish uchun 🔗 <b>Akkaunt ulash</b> tugmasini bosing.",
        reply_markup=main_menu(is_admin=await db.is_admin(message.from_user.id)),
        parse_mode="HTML"
    )
