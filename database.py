import aiosqlite
import logging
import json
from datetime import datetime, timedelta

DB_NAME = "avtoxabar.db"
logger = logging.getLogger(__name__)


async def init_db():
    """Barcha jadvallarni yaratish va migratsiyalarni tekshirish."""
    async with aiosqlite.connect(DB_NAME) as db:
        # Foydalanuvchilar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                full_name TEXT,
                username TEXT,
                is_active INTEGER DEFAULT 1,
                is_approved INTEGER DEFAULT 0,
                is_admin INTEGER DEFAULT 0,
                expires_at TEXT,
                phone TEXT
            )
        """)
        
        # Migratsiyalar
        try: await db.execute("ALTER TABLE users ADD COLUMN expires_at TEXT")
        except: pass
        try: await db.execute("ALTER TABLE users ADD COLUMN is_approved INTEGER DEFAULT 0")
        except: pass
        try: await db.execute("ALTER TABLE users ADD COLUMN phone TEXT")
        except: pass
        try: await db.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER DEFAULT 0")
        except: pass

        # Bot matnlari (Bot haqida, Qollanma, va hk)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_content (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        
        await db.commit()

        # Tanlangan guruhlar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS selected_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                chat_title TEXT,
                chat_username TEXT,
                UNIQUE(admin_id, chat_id)
            )
        """)

        # Yuborilgan postlar tarixi
        await db.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_id INTEGER,
                content TEXT,
                media_id TEXT,
                media_type TEXT,
                sent_to INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Takroriy vazifalar (Scheduled Tasks)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS scheduled_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                text TEXT,
                media_file_id TEXT,
                media_type TEXT,
                chat_ids TEXT, 
                interval_min INTEGER NOT NULL,
                last_sent TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                quiet_start TEXT,
                quiet_end TEXT
            )
        """)
        
        try: await db.execute("ALTER TABLE scheduled_tasks ADD COLUMN quiet_start TEXT")
        except: pass
        try: await db.execute("ALTER TABLE scheduled_tasks ADD COLUMN quiet_end TEXT")
        except: pass

        # Xabarlar tarixi
        await db.execute("""
            CREATE TABLE IF NOT EXISTS message_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                media_file_id TEXT,
                media_type TEXT,
                chat_ids TEXT,
                sent_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        try: await db.execute("ALTER TABLE message_history ADD COLUMN media_file_id TEXT")
        except: pass
        try: await db.execute("ALTER TABLE message_history ADD COLUMN media_type TEXT")
        except: pass

        await db.commit()
    logger.info("✅ Database tayyor (v5).")


# ─── Users ────────────────────────────────────────────────────────────────────
async def get_user(telegram_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)) as cursor:
            return await cursor.fetchone()

async def get_stats() -> dict:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM users")
        total = (await cursor.fetchone())[0]
        cursor = await db.execute("SELECT COUNT(*) FROM users WHERE is_active = 1")
        active = (await cursor.fetchone())[0]
        cursor = await db.execute("SELECT COUNT(*) FROM posts")
        posts = (await cursor.fetchone())[0]
    return {"total": total, "active": active, "posts": posts}


async def get_all_users() -> list[dict]:
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users ORDER BY id DESC")
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]

async def search_users(query: str) -> list[dict]:
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        like_query = f"%{query}%"
        cursor = await db.execute(
            "SELECT * FROM users WHERE telegram_id LIKE ? OR full_name LIKE ? OR username LIKE ? OR phone LIKE ? ORDER BY id DESC LIMIT 50",
            (like_query, like_query, like_query, like_query)
        )
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]

async def add_user(telegram_id: int, full_name: str, username: str | None) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        # Birinchi marta qo'shishga harakat qilamiz, agar bo'lsa - e'tibor bermaymiz
        await db.execute(
            "INSERT OR IGNORE INTO users (telegram_id, full_name, username) VALUES (?, ?, ?)",
            (telegram_id, full_name, username),
        )
        # Ma'lumotlarni yangilaymiz va aktivligini tasdiqlaymiz
        await db.execute(
            "UPDATE users SET full_name=?, username=?, is_active=1 WHERE telegram_id=?",
            (full_name, username, telegram_id),
        )
        await db.commit()
        return True

async def update_user_phone(telegram_id: int, phone: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE users SET phone = ? WHERE telegram_id = ?",
            (phone, telegram_id)
        )
        await db.commit()


async def approve_user(telegram_id: int, months: int):
    """Foydalanuvchini tasdiqlash va muddat belgilash."""
    async with aiosqlite.connect(DB_NAME) as db:
        expires_at = (datetime.now() + timedelta(days=months * 30)).strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(
            "UPDATE users SET is_approved = 1, expires_at = ? WHERE telegram_id = ?",
            (expires_at, telegram_id),
        )
        await db.commit()
        return expires_at


async def reject_user(telegram_id: int):
    """Foydalanuvchini rad etish."""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE users SET is_approved = 0 WHERE telegram_id = ?",
            (telegram_id,),
        )
        await db.commit()


async def get_expiring_users():
    """Obuna muddati 1 kun qolgan foydalanuvchilarni olish."""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor = await db.execute(
            "SELECT * FROM users WHERE is_approved = 1 AND expires_at IS NOT NULL AND expires_at > ? AND expires_at <= ?",
            (now, tomorrow),
        )
        return await cursor.fetchall()


async def extend_subscription(telegram_id: int, days: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT expires_at FROM users WHERE telegram_id = ?", (telegram_id,))
        row = await cursor.fetchone()
        
        now = datetime.now()
        current_exp = now
        if row and row['expires_at']:
            try:
                parsed = datetime.strptime(row['expires_at'], "%Y-%m-%d %H:%M:%S")
                if parsed > now: current_exp = parsed
            except: pass
            
        new_exp = (current_exp + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        await db.execute("UPDATE users SET expires_at = ? WHERE telegram_id = ?", (new_exp, telegram_id))
        await db.commit()

async def set_admin_status(telegram_id: int, status: bool):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT id FROM users WHERE telegram_id = ?", (telegram_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                await db.execute("UPDATE users SET is_admin = ? WHERE telegram_id = ?", (1 if status else 0, telegram_id))
            else:
                if status:
                    await db.execute("INSERT INTO users (telegram_id, is_admin, full_name, is_approved) VALUES (?, 1, ?, 1)", (telegram_id, f"Admin {telegram_id}"))
        await db.commit()

async def is_admin(telegram_id: int):
    from config import ADMIN_IDS
    if telegram_id in ADMIN_IDS: return True
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT is_admin FROM users WHERE telegram_id = ?", (telegram_id,)) as cursor:
            row = await cursor.fetchone()
            return bool(row[0]) if row else False

# ─── Bot Content (Dynamic Text) ──────────────────────────────────────────────
async def get_content(key: str, default: str = "") -> str:
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT value FROM bot_content WHERE key = ?", (key,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else default

async def set_content(key: str, value: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR REPLACE INTO bot_content (key, value) VALUES (?, ?)", (key, value))
        await db.commit()

async def get_all_admins():
    from config import ADMIN_IDS
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users WHERE is_admin = 1")
        rows = await cursor.fetchall()
        admins = [dict(r) for r in rows]
        # Hardcoded adminlarni ham qo'shish (agar bazada bo'lmasa)
        for aid in ADMIN_IDS:
            if not any(a['telegram_id'] == aid for a in admins):
                admins.append({"telegram_id": aid, "full_name": "Asosiy Admin", "username": "admin"})
        return admins

# ─── Selected Groups ──────────────────────────────────────────────────────────
async def get_selected_groups(admin_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT chat_id, chat_title, chat_username FROM selected_groups WHERE admin_id=?",
            (admin_id,),
        )
        rows = await cursor.fetchall()
    return [{"chat_id": r[0], "title": r[1], "username": r[2]} for r in rows]


async def toggle_group(admin_id: int, chat_id: int, title: str, username: str | None) -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT id FROM selected_groups WHERE admin_id=? AND chat_id=?",
            (admin_id, chat_id),
        )
        row = await cursor.fetchone()
        if row:
            await db.execute(
                "DELETE FROM selected_groups WHERE admin_id=? AND chat_id=?",
                (admin_id, chat_id),
            )
            await db.commit()
            return False
        else:
            await db.execute(
                "INSERT OR IGNORE INTO selected_groups (admin_id, chat_id, chat_title, chat_username) VALUES (?, ?, ?, ?)",
                (admin_id, chat_id, title, username),
            )
            await db.commit()
            return True


async def clear_selected_groups(admin_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM selected_groups WHERE admin_id=?", (admin_id,))
        await db.commit()


async def save_post(admin_id: int, content: str, sent_to: int,
                    media_id: str | None = None, media_type: str | None = None) -> int:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO posts (admin_id, content, media_id, media_type, sent_to) VALUES (?,?,?,?,?)",
            (admin_id, content, media_id, media_type, sent_to),
        )
        await db.commit()
        return cursor.lastrowid


# ─── Scheduled Tasks ─────────────────────────────────────────────────────────
async def add_scheduled_task(user_id: int, text: str, media_id: str | None, 
                             media_type: str | None, chat_ids: list[int], interval: int,
                             quiet_start: str | None = None, quiet_end: str | None = None):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """INSERT INTO scheduled_tasks (user_id, text, media_file_id, media_type, chat_ids, interval_min, quiet_start, quiet_end) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, text, media_id, media_type, json.dumps(chat_ids), interval, quiet_start, quiet_end),
        )
        await db.commit()




async def get_active_scheduled_tasks():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Faqat tasdiqlangan va muddati tugamagan foydalanuvchilar vazifalarini olish
        cursor = await db.execute("""
            SELECT t.* 
            FROM scheduled_tasks t
            JOIN users u ON t.user_id = u.telegram_id
            WHERE t.is_active = 1 
              AND u.is_approved = 1 
              AND (u.expires_at IS NULL OR u.expires_at > ?)
        """, (now,))
        rows = await cursor.fetchall()
    return rows

async def update_task_last_sent(task_id: int, timestamp: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE scheduled_tasks SET last_sent = ? WHERE id = ?",
            (timestamp, task_id),
        )
        await db.commit()


async def get_user_tasks(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM scheduled_tasks WHERE user_id = ? AND is_active = 1", (user_id,))
        return await cursor.fetchall()

async def get_active_task(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM scheduled_tasks WHERE user_id = ? AND is_active = 1 LIMIT 1", (user_id,))
        return await cursor.fetchone()


async def stop_task(task_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE scheduled_tasks SET is_active = 0 WHERE id = ?", (task_id,))
        await db.commit()

async def stop_user_tasks(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE scheduled_tasks SET is_active = 0 WHERE user_id = ?", (user_id,))
        await db.commit()


# ─── Message History ──────────────────────────────────────────────────────────
async def save_message_history(user_id: int, text: str, chat_ids: list[int],
                               media_id: str | None = None, media_type: str | None = None):
    """Yuborilgan xabarni tarixga saqlash (Oxirgi 2 ta alohida 'o'zgarish'ni saqlaydi)."""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        # 1. Oxirgi saqlangan xabarni tekshirish (dublikat bo'lsa yangi yozuv qo'shmaymiz)
        async with db.execute(
            "SELECT id, text, media_file_id FROM message_history WHERE user_id = ? ORDER BY id DESC LIMIT 1", 
            (user_id,)
        ) as cursor:
            last = await cursor.fetchone()
            if last and last["text"] == text and last["media_file_id"] == media_id:
                # Mazmun o'zgarmagan, faqat vaqtni yangilaymiz
                await db.execute("UPDATE message_history SET sent_at = CURRENT_TIMESTAMP WHERE id = ?", (last["id"],))
                await db.commit()
                return

        # 2. Yangi 'o'zgarish'ni qo'shish
        await db.execute(
            "INSERT INTO message_history (user_id, text, media_file_id, media_type, chat_ids) VALUES (?, ?, ?, ?, ?)",
            (user_id, text, media_id, media_type, json.dumps(chat_ids)),
        )
        await db.commit()
        
        # 3. Oxirgi 2 tasidan boshqasini o'chirish
        await db.execute("""
            DELETE FROM message_history 
            WHERE user_id = ? AND id NOT IN (
                SELECT id FROM message_history 
                WHERE user_id = ? 
                ORDER BY id DESC LIMIT 2
            )
        """, (user_id, user_id))
        await db.commit()


async def get_message_history(user_id: int, limit: int = 20) -> list[dict]:
    """Foydalanuvchining xabarlar tarixini olish (eng yangilari birinchi)."""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM message_history WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def delete_message_history(history_id: int, user_id: int):
    """Tarixdan bitta xabarni o'chirish (faqat o'z xabarini)."""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "DELETE FROM message_history WHERE id = ? AND user_id = ?",
            (history_id, user_id),
        )
        await db.commit()


async def get_history_item(history_id: int, user_id: int) -> dict | None:
    """Bitta tarix yozuvini olish."""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM message_history WHERE id = ? AND user_id = ?",
            (history_id, user_id),
        )
        row = await cursor.fetchone()
    return dict(row) if row else None

