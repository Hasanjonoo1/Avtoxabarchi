"""
Bot — main entry point.
Botni ishga tushirish va scheduled tasks scheduler.
"""

import asyncio
import json
import logging
import os
import tempfile
import hashlib
import hmac
from datetime import datetime
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

import database as db
import userbot
from config import BOT_TOKEN, ADMIN_IDS

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ─── Bot va Dispatcher ────────────────────────────────────────────────────────
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# Routerlarni ulash
from handlers import admin, user
from access_middleware import AccessMiddleware

dp.include_router(admin.router)
dp.include_router(user.router)

# Middleware o'rnatish
dp.update.outer_middleware(AccessMiddleware())





DEV_MODE = os.getenv("DEV_MODE", "false").lower() == "true"






# ─── Scheduled Tasks Scheduler ───────────────────────────────────────────────

async def process_single_task(task, now):
    """Bitta vazifani qayta ishlash."""
    task_id = task["id"]
    user_id = task["user_id"]
    interval = task["interval_min"]
    last_sent = task["last_sent"]
    text = task["text"] or ""
    media_file_id = task["media_file_id"]
    media_type = task["media_type"]
    chat_ids_raw = task["chat_ids"]
    q_start = task["quiet_start"]
    q_end = task["quiet_end"]

    # 1. Sokin soatlarni tekshirish
    if q_start and q_end:
        current_time = now.strftime("%H:%M")
        is_quiet = False
        if q_start > q_end: # Kechasi (23:00 - 07:00)
            if current_time >= q_start or current_time <= q_end:
                is_quiet = True
        else: # Kunduzi
            if q_start <= current_time <= q_end:
                is_quiet = True
        if is_quiet: return

    # 2. Interval tekshirish
    if last_sent:
        try:
            last = datetime.strptime(last_sent, "%Y-%m-%d %H:%M:%S")
            diff = (now - last).total_seconds() / 60
            if diff < interval: return
        except ValueError: pass

    # 3. Chat ID larni olish
    try: chat_ids = json.loads(chat_ids_raw) if chat_ids_raw else []
    except: chat_ids = []
    if not chat_ids: return

    # 4. Userbot ulanishini tekshirish
    if not userbot.is_connected(user_id): return

    # 5. Media yuklab olish
    local_media_path = None
    if media_file_id:
        try:
            file = await bot.get_file(media_file_id)
            tmp = tempfile.NamedTemporaryFile(suffix=".bin", delete=False)
            tmp.close()
            await bot.download_file(file.file_path, tmp.name)
            local_media_path = tmp.name
        except Exception as e:
            logger.error(f"❌ Media yuklash xato (Task {task_id}): {e}")

    try:
        # 6. Matn tanlash
        send_text = text
        if "|||" in text:
            import random
            variants = [v.strip() for v in text.split("|||") if v.strip()]
            if variants:
                send_text = random.choice(variants)
        else:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list) and parsed:
                    import random
                    send_text = random.choice(parsed)
            except: pass

        # 7. Yuborish
        sent_count = 0
        for cid in chat_ids:
            try:
                ok = await userbot.send_to_group(user_id, cid, send_text, media_path=local_media_path)
                if ok: sent_count += 1
                await asyncio.sleep(0.5)
            except Exception as e:
                logger.error(f"❌ Task {task_id} yuborishda xato (Chat {cid}): {e}")

        # 8. Vaqtni yangilash
        await db.update_task_last_sent(task_id, now.strftime("%Y-%m-%d %H:%M:%S"))
        logger.info(f"📤 Task {task_id}: {sent_count}/{len(chat_ids)} guruhga yuborildi.")
        
        # 9. Xabarlar tarixiga saqlash
        if sent_count > 0:
            try: await db.save_message_history(user_id, text, chat_ids, media_id=media_file_id, media_type=media_type)
            except: pass
    finally:
        if local_media_path and os.path.exists(local_media_path):
            try: os.remove(local_media_path)
            except: pass

async def scheduler_loop():
    """Har 30 sekundda aktiv vazifalarni tekshiradi va yuboradi."""
    logger.info("🕒 Scheduler ishga tushdi.")
    semaphore = asyncio.Semaphore(5)

    async def sem_task(task, now):
        async with semaphore:
            try: await process_single_task(task, now)
            except Exception as e: logger.error(f"❌ Scheduler task xatosi: {e}")

    while True:
        try:
            tasks = await db.get_active_scheduled_tasks()
            now = datetime.now()
            if tasks:
                loop_tasks = [sem_task(task, now) for task in tasks]
                await asyncio.gather(*loop_tasks)
            
            # Obuna muddati tekshirish
            expiring_users = await db.get_expiring_users()
            for u in expiring_users:
                try:
                    await bot.send_message(u["telegram_id"], "⚠️ Obuna muddatingiz tugashiga 1 kun qoldi!")
                except: pass
                
        except Exception as e:
            logger.error(f"❌ Scheduler loop xatosi: {e}")
        await asyncio.sleep(30)





# ─── Startup / Shutdown ──────────────────────────────────────────────────────
async def on_startup():
    """Bot ishga tushganda."""
    await db.init_db()
    await userbot.load_all_sessions()
    logger.info("✅ Bot ishga tushdi!")


async def on_shutdown():
    """Bot to'xtaganda."""
    logger.info("🛑 Bot to'xtatilmoqda...")
    await bot.session.close()


# ─── Main ─────────────────────────────────────────────────────────────────────
async def main():
    # Startup
    await on_startup()

    # Scheduler ni background task sifatida ishga tushirish
    asyncio.create_task(scheduler_loop())

    # Polling boshlash
    logger.info("🚀 Bot polling boshlandi...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await on_shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Bot to'xtatildi (Ctrl+C).")
