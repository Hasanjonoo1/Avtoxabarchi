import os
from dotenv import load_dotenv

load_dotenv()

# Bot sozlamalari
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
ADMIN_IDS: list[int] = [
    int(i.strip()) for i in os.getenv("ADMIN_IDS", "").split(",") if i.strip().isdigit()
]

# Telegram API sozlamalari (Step 654 dagi ishlovchi Desktop ID)
API_ID_ENV = os.getenv("API_ID")
API_HASH_ENV = os.getenv("API_HASH")

API_ID: int = int(API_ID_ENV) if API_ID_ENV and API_ID_ENV.isdigit() else 2040
API_HASH: str = API_HASH_ENV if API_HASH_ENV else "b18441a1ff607e10a989891a5462e627"

if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN .env faylida topilmadi!")
