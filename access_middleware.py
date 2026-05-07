from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import Message, Update
from datetime import datetime
import database as db
from config import ADMIN_IDS

class AccessMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Update, Dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: Dict[str, Any],
    ) -> Any:
        # Faqat Message va CallbackQuery larni tekshiramiz
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)

        uid = user.id
        
        # Adminlar har doim ruxsatga ega
        if await db.is_admin(uid):
            return await handler(event, data)

        # /start, ruxsat so'rash, qo'llanma va adminga bog'lanishga har doim ruxsat beramiz
        if event.message:
            allowed_texts = [
                "/start", 
                "💳 Obuna bo'lish",
                "ℹ️ Bot Haqida",
                "📑 Qo'llanma",
                "👨‍💻 Adminga bog'lanish",
                "📢 Yangiliklar",
                "👤 Akkaunt ma'lumoti"
            ]
            if event.message.text in allowed_texts:
                return await handler(event, data)
        
        # CallbackQuery larni tekshirish (Masalan, obuna arizasi uchun)
        if event.callback_query:
            if event.callback_query.data and event.callback_query.data.startswith("apply_plan:"):
                return await handler(event, data)

        # Foydalanuvchi holatini tekshirish
        db_user = await db.get_user(uid)
        
        # Tasdiqlanmagan foydalanuvchi
        if not db_user or not db_user["is_approved"]:
            if event.message:
                await event.message.answer(
                    "⚠️ <b>Sizga hali ruxsat berilmagan!</b>\n\n"
                    "Botdan foydalanish uchun admin tasdiqlashi kerak. "
                    "Iltimos, /start bosib so'rov yuboring.",
                    parse_mode="HTML"
                )
            elif event.callback_query:
                await event.callback_query.answer(
                    "⚠️ Ruxsat berilmagan!", show_alert=True
                )
            return

        # Muddati o'tganligini tekshirish
        expires_at = db_user["expires_at"]
        if expires_at:
            try:
                exp_date = datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S")
                if exp_date < datetime.now():
                    if event.message:
                        await event.message.answer(
                            "⚠️ <b>Obuna muddatingiz tugagan!</b>\n\n"
                            f"📅 Tugagan sana: <b>{expires_at}</b>\n\n"
                            "Obunani uzaytirish uchun admin bilan bog'laning.",
                            parse_mode="HTML"
                        )
                    elif event.callback_query:
                        await event.callback_query.answer(
                            "⚠️ Obuna muddati tugagan!", show_alert=True
                        )
                    return
            except:
                pass

        return await handler(event, data)

