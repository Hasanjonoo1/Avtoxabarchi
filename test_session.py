import asyncio
import logging
from telethon import TelegramClient
from config import API_ID, API_HASH

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test():
    user_id = 8684580317
    session_path = f"sessions/user_{user_id}"
    print(f"Testing session: {session_path}")
    client = TelegramClient(session_path, API_ID, API_HASH)
    await client.connect()
    
    authorized = await client.is_user_authorized()
    print(f"Authorized: {authorized}")
    
    if authorized:
        me = await client.get_me()
        print(f"Me: {me.first_name} (@{me.username})")
    
    await client.disconnect()

if __name__ == "__main__":
    asyncio.run(test())
