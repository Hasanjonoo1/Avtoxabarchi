"""
Handlers — akkaunt ulash, guruhlar boshqaruvi, xabar yuborish (interval bilan).
"""
import asyncio
import logging
import tempfile
import os
import json

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import userbot
import database as db
from config import ADMIN_IDS
from keyboards import (
    admin_menu, main_menu, admin_panel_inline_keyboard,
    groups_keyboard, send_confirm_keyboard, yes_no_keyboard, interval_keyboard,
    content_edit_keyboard, admins_list_keyboard, approval_keyboard,
    duration_selection_keyboard, broadcast_confirm_keyboard
)

logger = logging.getLogger(__name__)
router = Router()


# ─── FSM States ──────────────────────────────────────────────────────────────
class LoginState(StatesGroup):
    waiting_phone = State()
    waiting_code = State()
    waiting_2fa = State()


class SendState(StatesGroup):
    writing_message = State()
    confirming = State()
    choosing_interval = State()


class GroupsState(StatesGroup):
    browsing = State()


# ─── Helpers ──────────────────────────────────────────────────────────────────



class BroadcastState(StatesGroup):
    waiting_message = State()
    confirming = State()

class AdminState(StatesGroup):
    waiting_admin_id = State()
    waiting_search_query = State()
    waiting_manual_days = State()

class ContentState(StatesGroup):
    waiting_text = State()


# ─── Admin Panel (Faqat ADMIN_IDS uchun) ───
@router.message(F.text == "🛠️ Admin Panel")
async def cmd_admin_panel(message: Message, state: FSMContext):
    if not await db.is_admin(message.from_user.id): return
    stats = await db.get_stats()
    await message.answer(
        f"🛠️ <b>Admin Panel</b>\n\n"
        f"👥 Foydalanuvchilar: <b>{stats['total']}</b>\n"
        f"✅ Tasdiqlangan: <b>{stats['active']}</b>\n"
        f"📝 Postlar: <b>{stats['posts']}</b>\n\n"
        "Boshqarish uchun tanlang:",
        reply_markup=admin_panel_inline_keyboard(),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "admin_panel_back")
async def admin_panel_back_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    stats = await db.get_stats()
    await callback.message.edit_text(
        f"🛠️ <b>Admin Panel</b>\n\n"
        f"👥 Foydalanuvchilar: <b>{stats['total']}</b>\n"
        f"✅ Tasdiqlangan: <b>{stats['active']}</b>\n"
        f"📝 Postlar: <b>{stats['posts']}</b>\n\n"
        "Boshqarish uchun tanlang:",
        reply_markup=admin_panel_inline_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "admin_to_main")
async def admin_to_main_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    await callback.message.delete()
    await callback.answer("Asosiy menyuga qaytildi.")


@router.callback_query(F.data == "admin_users")
async def show_users_list(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    users = await db.get_all_users()
    if not users:
        await callback.answer("🤔 Foydalanuvchilar topilmadi.")
        return
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    
    builder.button(text="🔍 Qidirish (ID/Ism/Tel)", callback_data="search_user_start")
    
    text = "👥 <b>Bot foydalanuvchilari ro'yxati:</b>\n\n"
    text += "Boshqarish uchun ustiga bosing:\n\n"
    
    for u in users[:30]: # Birinchi 30 tasini tugma qilamiz
        status = "✅" if u['is_approved'] else "❌"
        exp = u['expires_at'] if u['expires_at'] else "Yo'q"
        if exp != "Yo'q":
            exp = exp.split(" ")[0] # Faqat sana qismini olamiz
        
        name = u['full_name'][:10]
        username = f" (@{u['username']})" if u['username'] else ""
        builder.button(text=f"{status} {name}{username} | {exp}", callback_data=f"manage_user:{u['telegram_id']}")
    
    builder.adjust(1)
    builder.button(text="🔙 Orqaga", callback_data="admin_panel_back")
    
    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "search_user_start")
async def search_user_start_cb(callback: CallbackQuery, state: FSMContext):
    if not await db.is_admin(callback.from_user.id): return
    await state.set_state(AdminState.waiting_search_query)
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Orqaga", callback_data="admin_users")
    
    await callback.message.edit_text("🔍 Qidirmoqchi bo'lgan foydalanuvchining ID, Ism yoki Telefon raqamini yuboring:", reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()

@router.message(AdminState.waiting_search_query)
async def process_user_search(message: Message, state: FSMContext):
    if not await db.is_admin(message.from_user.id): return
    query = message.text.strip()
    
    users = await db.search_users(query)
    if not users:
        await message.answer("❌ Hech qanday foydalanuvchi topilmadi. Boshqa so'z bilan urinib ko'ring yoki /cancel bosing.")
        return
        
    await state.clear()
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    
    text = f"🔍 <b>Qidiruv natijalari ({len(users)} ta topildi):</b>\n\n"
    
    for u in users[:30]:
        status = "✅" if u['is_approved'] else "❌"
        exp = u['expires_at'] if u['expires_at'] else "Yo'q"
        if exp != "Yo'q":
            exp = exp.split(" ")[0]
        
        name = u['full_name'][:10]
        username = f" (@{u['username']})" if u['username'] else ""
        builder.button(text=f"{status} {name}{username} | {exp}", callback_data=f"manage_user:{u['telegram_id']}")
    
    builder.adjust(1)
    builder.button(text="🔙 Orqaga", callback_data="admin_users")
    
    await message.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")

# ─── Content Editing ─────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_content")
async def admin_content_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    await callback.message.edit_text("📝 <b>Tahrirlash uchun bo'limni tanlang:</b>", reply_markup=content_edit_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data.startswith("edit_content:"))
async def edit_content_start(callback: CallbackQuery, state: FSMContext):
    if not await db.is_admin(callback.from_user.id): return
    key = callback.data.split(":")[1]
    await state.update_data(edit_key=key)
    await state.set_state(ContentState.waiting_text)
    
    titles = {"about": "Bot haqida", "guide": "Qo'llanma", "news": "Yangiliklar", "admin_link": "Admin linki (@username)"}
    await callback.message.edit_text(f"✍️ <b>{titles.get(key)}</b> uchun yangi matnni yozing:", parse_mode="HTML")
    await callback.answer()

@router.message(ContentState.waiting_text)
async def receive_content_text(message: Message, state: FSMContext):
    data = await state.get_data()
    key = data.get("edit_key")
    await db.set_content(key, message.text)
    await state.clear()
    await message.answer(f"✅ Matn muvaffaqiyatli yangilandi!", reply_markup=admin_panel_inline_keyboard())

# ─── Admin Management ────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_manage_admins")
async def admin_manage_admins_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    admins = await db.get_all_admins()
    await callback.message.edit_text("👑 <b>Adminlar ro'yxati:</b>", reply_markup=admins_list_keyboard(admins), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "add_admin_start")
async def add_admin_start(callback: CallbackQuery, state: FSMContext):
    if not await db.is_admin(callback.from_user.id): return
    await state.set_state(AdminState.waiting_admin_id)
    await callback.message.edit_text("🆔 Yangi adminning <b>Telegram ID</b> sini yozing:", parse_mode="HTML")
    await callback.answer()

@router.message(AdminState.waiting_admin_id)
async def receive_admin_id(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Faqat raqam kiriting (ID):")
        return
    
    new_admin_id = int(message.text)
    await db.set_admin_status(new_admin_id, True)
    await state.clear()
    await message.answer(f"✅ {new_admin_id} ID li foydalanuvchi admin qilindi!", reply_markup=admin_panel_inline_keyboard())

@router.callback_query(F.data.startswith("view_admin:"))
async def view_admin_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    target_id = int(callback.data.split(":")[1])
    from config import ADMIN_IDS
    
    builder = InlineKeyboardBuilder()
    if target_id not in ADMIN_IDS:
        builder.button(text="❌ Adminlikdan olish", callback_data=f"remove_admin:{target_id}")
    
    if userbot.is_connected(target_id):
        builder.button(text="🔌 Akkauntni uzish (Session)", callback_data=f"disconnect_admin:{target_id}")
        
    builder.button(text="🔙 Orqaga", callback_data="admin_manage_admins")
    builder.adjust(1)
    
    await callback.message.edit_text(f"👑 <b>Admin ID:</b> <code>{target_id}</code>", reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data.startswith("disconnect_admin:"))
async def disconnect_admin_cb(callback: CallbackQuery):
    target_id = int(callback.data.split(":")[1])
    await userbot.disconnect(target_id)
    await callback.answer("🔌 Akkaunt sessiyasi o'chirildi.")
    await view_admin_cb(callback)

@router.callback_query(F.data.startswith("remove_admin:"))
async def remove_admin_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    target_id = int(callback.data.split(":")[1])
    await db.set_admin_status(target_id, False)
    await callback.answer("❌ Adminlikdan olindi")
    admins = await db.get_all_admins()
    await callback.message.edit_text("👑 <b>Adminlar ro'yxati:</b>", reply_markup=admins_list_keyboard(admins), parse_mode="HTML")

@router.callback_query(F.data.startswith("manage_user:"))
async def manage_user_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    uid = int(callback.data.split(":")[1])
    user = await db.get_user(uid)
    if not user: return
    
    status = "Tasdiqlangan ✅" if user['is_approved'] else "Tasdiqlanmagan ❌"
    exp = user['expires_at'] or "Mavjud emas"
    
    text = (
        f"👤 <b>Foydalanuvchi:</b> {user['full_name']}\n"
        f"🔗 Username: @{user['username'] or 'Yo''q'}\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"📱 Telefon: <code>{user['phone'] or 'Noma''lum'}</code>\n"
        f"📊 Holati: <b>{status}</b>\n"
        f"📅 Obuna muddati: <b>{exp}</b>\n\n"
        f"Boshqarish amalini tanlang:"
    )
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    
    if user['is_approved']:
        builder.button(text="🚫 Bloklash (Ruxsatni olish)", callback_data=f"block_user:{uid}")
    else:
        builder.button(text="✅ Tasdiqlash", callback_data=f"approve:{uid}")
        
    builder.button(text="⏳ Muddatni uzaytirish", callback_data=f"approve:{uid}")
    
    if userbot.is_connected(uid):
        builder.button(text="🔌 Akkauntni uzish (Session)", callback_data=f"disconnect_user_admin:{uid}")
        
    builder.button(text="🔙 Orqaga", callback_data="admin_users")
    builder.adjust(1)
    
    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data.startswith("disconnect_user_admin:"))
async def disconnect_user_admin_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    uid = int(callback.data.split(":")[1])
    await userbot.disconnect(uid)
    await callback.answer("🔌 Foydalanuvchi akkaunti uzildi.")
    await manage_user_cb(callback)

@router.callback_query(F.data.startswith("block_user:"))
async def block_user_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id): return
    uid = int(callback.data.split(":")[1])
    await db.reject_user(uid)  # To'g'ri funksiya
    await callback.answer("🚫 Foydalanuvchi bloklandi.")
    # Ma'lumotni yangilash
    await manage_user_cb(callback)


# ─── Foydalanuvchini tasdiqlash / rad etish ───────────────────────────────────
@router.callback_query(F.data.startswith("approve:"))
async def approve_user_cb(callback: CallbackQuery):
    if not await db.is_admin(callback.from_user.id):
        return
    user_id = int(callback.data.split(":")[1])
    from keyboards import duration_selection_keyboard
    await callback.message.edit_text(
        f"⏳ <b>Foydalanuvchi:</b> <code>{user_id}</code>\n\n"
        "Qancha muddatga tasdiqlaysiz?",
        reply_markup=duration_selection_keyboard(user_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("dur:"))
async def set_duration_cb(callback: CallbackQuery, bot: Bot):
    if not await db.is_admin(callback.from_user.id):
        return
    parts = callback.data.split(":")
    user_id = int(parts[1])
    months = int(parts[2])
    
    expires_at = await db.approve_user(user_id, months)
    
    await callback.message.edit_text(
        f"✅ <b>Tasdiqlandi!</b>\n\n"
        f"👤 Foydalanuvchi: <code>{user_id}</code>\n"
        f"📅 Muddat: <b>{months} oy</b>\n"
        f"⏰ Amal qilish: <b>{expires_at}</b> gacha",
        parse_mode="HTML",
    )
    await callback.answer()
    
    # Foydalanuvchiga xabar yuborish
    try:
        await bot.send_message(
            user_id,
            f"🎉 <b>Xushxabar!</b>\n"
            f"Admin sizga botdan foydalanishga ruxsat berdi.\n\n"
            f"📅 <b>Ruxsat muddati:</b> {expires_at} gacha.\n\n"
            "Botni ishlatish uchun /start bosing.",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Foydalanuvchiga xabar yuborishda xato: {e}")

@router.callback_query(F.data.startswith("manual_days:"))
async def manual_days_cb(callback: CallbackQuery, state: FSMContext):
    if not await db.is_admin(callback.from_user.id): return
    uid = int(callback.data.split(":")[1])
    await state.update_data(target_user_id=uid)
    await state.set_state(AdminState.waiting_manual_days)
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Orqaga", callback_data=f"manage_user:{uid}")
    
    await callback.message.edit_text("✏️ <b>Qo'shmoqchi yoki ayirmoqchi bo'lgan kunlar sonini kiriting:</b>\n\nMasalan:\n<code>30</code> (30 kun qo'shish)\n<code>-10</code> (10 kun olib tashlash)", reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()

@router.message(AdminState.waiting_manual_days)
async def process_manual_days(message: Message, state: FSMContext, bot: Bot):
    if not await db.is_admin(message.from_user.id): return
    
    try:
        days = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Iltimos, faqat raqam kiriting (masalan, 15 yoki -5):")
        return
        
    data = await state.get_data()
    uid = data.get("target_user_id")
    if not uid:
        await state.clear()
        return
        
    await db.extend_subscription(uid, days)
    await state.clear()
    
    user = await db.get_user(uid)
    expires_at = user['expires_at']
    
    # Adminga tasdiq xabari
    action_text = "qo'shildi" if days > 0 else "ayirildi"
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Foydalanuvchi profiliga qaytish", callback_data=f"manage_user:{uid}")
    
    await message.answer(
        f"✅ <b>Muvaffaqiyatli {action_text}!</b>\n\n"
        f"👤 Foydalanuvchi: <code>{uid}</code>\n"
        f"📅 O'zgarish: <b>{days} kun</b>\n"
        f"⏰ Yangi muddat: <b>{expires_at}</b> gacha",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    
    # Foydalanuvchiga xabar yuborish
    try:
        await bot.send_message(
            uid,
            f"ℹ️ <b>Obuna muddatingiz o'zgardi!</b>\n\n"
            f"Admin tomonidan sizning hisobingizga {abs(days)} kun {action_text}.\n"
            f"📅 <b>Yangi muddat:</b> {expires_at} gacha.",
            parse_mode="HTML",
        )
    except Exception as e:
        pass

@router.callback_query(F.data.startswith("reject:"))
async def reject_user_cb(callback: CallbackQuery, bot: Bot):
    if not await db.is_admin(callback.from_user.id):
        return
    user_id = int(callback.data.split(":")[1])
    
    await db.reject_user(user_id)
    
    await callback.message.edit_text(
        f"❌ <b>Rad etildi!</b>\n\n"
        f"👤 Foydalanuvchi: <code>{user_id}</code>",
        parse_mode="HTML",
    )
    await callback.answer()
    
    # Foydalanuvchiga xabar yuborish
    try:
        await bot.send_message(
            user_id,
            "❌ <b>Afsuski, so'rovingiz rad etildi.</b>\n\n"
            "Qo'shimcha ma'lumot uchun admin bilan bog'laning.",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Foydalanuvchiga xabar yuborishda xato: {e}")


@router.callback_query(F.data == "admin_broadcast")
async def start_broadcast(callback: CallbackQuery, state: FSMContext):
    if not await db.is_admin(callback.from_user.id): return
    await state.set_state(BroadcastState.waiting_message)
    await callback.message.answer("📢 <b>Barcha foydalanuvchilarga yuboriladigan xabarni kiriting:</b>\n\n(Vaqtinchalik bekor qilish uchun /cancel deb yozing)", parse_mode="HTML")
    await callback.answer()

@router.message(BroadcastState.waiting_message)
async def process_broadcast_message(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Bekor qilindi.")
        return
    
    await state.update_data(broadcast_msg=message.message_id)
    await state.set_state(BroadcastState.confirming)
    
    await message.answer(
        "❓ <b>Haqiqatdan ham ushbu xabarni barcha foydalanuvchilarga yuborasizmi?</b>",
        reply_markup=broadcast_confirm_keyboard(),
        parse_mode="HTML"
    )

@router.callback_query(BroadcastState.confirming, F.data == "broadcast_confirm")
async def broadcast_confirm_cb(callback: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    msg_id = data.get("broadcast_msg")
    
    users = await db.get_all_users()
    await callback.message.edit_text(f"⏳ <b>{len(users)}</b> ta foydalanuvchiga yuborilmoqda...")
    
    sent, failed = 0, 0
    for u in users:
        try:
            await bot.copy_message(
                chat_id=u['telegram_id'],
                from_chat_id=callback.message.chat.id,
                message_id=msg_id
            )
            sent += 1
            await asyncio.sleep(0.05) # Flood protection
        except Exception:
            failed += 1
            
    await state.clear()
    await callback.message.edit_text(f"✅ <b>Yuborish yakunlandi!</b>\n\nMuvaffaqiyatli: {sent}\nXato: {failed}")
    await callback.answer()

@router.callback_query(BroadcastState.confirming, F.data == "broadcast_cancel")
async def broadcast_cancel_cb(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Bekor qilindi.")
    await callback.answer()




# ─── Xabar yuborish (Interval bilan) ──────────────────────────────────────────
# Endi bu qism handlers/user.py ga ko'chirildi. Adminlar ham o'sha yerdan foydalanishadi.

@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    is_admin = await db.is_admin(uid)
    is_conn = userbot.is_connected(uid)
    await message.answer(
        "❌ Bekor qilindi.", 
        reply_markup=main_menu(is_admin=is_admin, is_connected=is_conn)
    )

@router.message(F.text == "🔙 Asosiy menyu")
@router.message(F.text == "Asosiy menyu")
async def back_main(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    is_admin = await db.is_admin(uid)
    is_conn = userbot.is_connected(uid)
    await message.answer("Menyu:", reply_markup=main_menu(is_admin=is_admin, is_connected=is_conn))

