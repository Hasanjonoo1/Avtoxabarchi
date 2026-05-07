"""
Telethon userbot wrapper.
Akkauntga ulanish, guruhlarni olish va xabar yuborish uchun (v3.5 Revert).
"""

import asyncio
import logging
import os
from pathlib import Path

from telethon import TelegramClient, functions, types
from telethon.errors import (
    SessionPasswordNeededError,
    PhoneCodeInvalidError,
    FloodWaitError,
)
from telethon.tl.types import (
    Channel,
    Chat,
    InputPeerChannel,
    InputPeerChat,
)

from config import API_ID, API_HASH

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
SESSIONS_DIR = BASE_DIR / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)

# Aktiv ulanishlar: user_id → TelegramClient
_clients: dict[int, TelegramClient] = {}
# Kutilayotgan kod tasdiqlovi: user_id → phone_hash
_pending: dict[int, dict] = {}


def _session_path(user_id: int) -> str:
    return str(SESSIONS_DIR / f"user_{user_id}")


def get_client(user_id: int) -> TelegramClient | None:
    return _clients.get(user_id)


def is_connected(user_id) -> bool:
    try:
        uid = int(user_id)
        client = _clients.get(uid)
        return client is not None and client.is_connected()
    except:
        return False


async def send_code(user_id: int, phone: str) -> str:
    # 1. Eski ulanishlarni uzish
    for cl in [_clients.pop(user_id, None), _pending.pop(user_id, {}).get("client")]:
        if cl:
            try: await cl.disconnect()
            except: pass
    
    # 2. Sessiya faylini o'chirish
    session_file = Path(_session_path(user_id) + ".session")
    if session_file.exists():
        try: session_file.unlink()
        except: pass

    # 3. Yangi client yaratish (Android parametrlari bilan)
    client = TelegramClient(
        _session_path(user_id), 
        API_ID, 
        API_HASH,
        device_model="Samsung SM-G998B",
        system_version="Android 12",
        app_version="10.0.0",
        lang_code="uz",
        system_lang_code="uz-UZ"
    )
    try:
        await client.connect()
        await asyncio.sleep(1)
        
        logger.info(f"⏳ User {user_id} (Phone: {phone}) uchun kod so'ralmoqda...")
        
        # Timeout bilan kod so'rash
        try:
            async with asyncio.timeout(60):
                result = await client.send_code_request(phone)
                logger.info(f"✅ Kod yuborildi (User {user_id}), hash: {result.phone_code_hash}")
        except asyncio.TimeoutError:
            logger.error(f"⌛ send_code_request TIMEOUT (User {user_id})")
            await client.disconnect()
            return "Telegram serveridan javob kechikdi (Timeout). Iltimos birozdan keyin qayta urinib ko'ring."
        
        _pending[user_id] = {
            "phone": phone, 
            "phone_code_hash": result.phone_code_hash, 
            "client": client
        }
        return "ok"
    except Exception as e:
        if 'client' in locals() and client:
            try: await client.disconnect()
            except: pass
        logger.error(f"❌ send_code xatosi (User {user_id}): {e}")
        return str(e)


async def confirm_code(user_id: int, code: str, password: str | None = None) -> str:
    pending = _pending.get(user_id)
    if not pending: 
        logger.error(f"❌ confirm_code: User {user_id} uchun pending topilmadi!")
        return "error:Avval telefon kiritilishi kerak"
    
    client, phone, hash_ = pending["client"], pending["phone"], pending["phone_code_hash"]
    logger.info(f"⏳ confirm_code: User {user_id} (Phone: {phone}) uchun kod tasdiqlanmoqda...")
    
    try:
        if password: 
            await client.sign_in(password=password)
        else: 
            await client.sign_in(phone, code, phone_code_hash=hash_)
        
        _clients[user_id] = client
        _pending.pop(user_id, None)
        me = await client.get_me()
        logger.info(f"✅ confirm_code: User {user_id} ulandi (@{me.username})")
        return f"ok:{me.first_name}:{me.phone or phone}"
    except SessionPasswordNeededError: 
        logger.info(f"🔐 confirm_code: User {user_id} uchun 2FA kerak.")
        return "need_password"
    except Exception as e: 
        logger.error(f"❌ confirm_code xatosi (User {user_id}): {e}")
        return f"error:{e}"


async def confirm_2fa(user_id: int, password: str) -> str:
    return await confirm_code(user_id, code="", password=password)


async def disconnect(user_id: int):
    client = _clients.pop(user_id, None)
    if client: await client.disconnect()
    p = Path(_session_path(user_id) + ".session")
    if p.exists(): p.unlink()


async def load_all_sessions():
    """Barcha saqlangan sessionlarni yuklash (Ketma-ket)."""
    abs_path = SESSIONS_DIR.absolute()
    logger.info(f"📂 Sessionlarni yuklash: {abs_path}")
    files = list(SESSIONS_DIR.glob("*.session"))
    logger.info(f"📄 Topilgan session fayllari: {[f.name for f in files]}")
    
    for session_file in files:
        try:
            user_id_str = session_file.stem.replace("user_", "")
            uid = int(user_id_str)
            logger.info(f"🔄 Session yuklanmoqda: {uid}")
            
            client = TelegramClient(_session_path(uid), API_ID, API_HASH)
            await client.connect()
            
            if await client.is_user_authorized():
                _clients[uid] = client
                logger.info(f"✅ Userbot {uid} ulandi.")
            else:
                logger.warning(f"⚠️ Userbot {uid} autorizatsiyadan o'tmagan.")
                await client.disconnect()
            
            await asyncio.sleep(2) # Telegram limitlariga tushmaslik uchun
        except Exception as e:
            logger.error(f"❌ Session yuklashda xato ({session_file.name}): {e}")
    logger.info(f"🏁 load_all_sessions tugadi. Aktiv: {list(_clients.keys())}")


async def get_groups(user_id: int) -> list[dict]:
    client = _clients.get(user_id)
    if not client: return []
    groups = []
    async for dialog in client.iter_dialogs():
        # dialog.is_group faqat guruhlar va superguruhlarni tekshiradi (kanallar emas)
        if dialog.is_group:
            cid = dialog.id
            groups.append({
                "chat_id": cid, 
                "title": dialog.name, 
                "username": getattr(dialog.entity, "username", None), 
                "members_count": getattr(dialog.entity, "participants_count", None)
            })
    return groups


async def sync_xabarchi_folder(user_id: int, chat_ids: list[int]):
    """Foydalanuvchi uchun 'Xabarchi' jildini (folder) yaratish yoki yangilash."""
    client = _clients.get(user_id)
    if not client:
        return
    
    try:
        # 1. Hozirgi filtrlarni olish
        filters = await client(functions.messages.GetDialogFiltersRequest())
        
        # 2. "Xabarchi" nomli filtr bormi?
        existing_filter_id = None
        filter_list = getattr(filters, 'filters', filters) if filters else []
        if not isinstance(filter_list, list): filter_list = []
        
        for f in filter_list:
            if isinstance(f, types.DialogFilter) and f.title == "Xabarchi":
                existing_filter_id = f.id
                break
        
        # 3. Agar chat_ids bo'sh bo'lsa va filtr mavjud bo'lsa, uni o'chirib tashlaymiz
        if not chat_ids:
            if existing_filter_id is not None:
                await client(functions.messages.UpdateDialogFilterRequest(
                    id=existing_filter_id,
                    filter=None
                ))
                logger.info(f"🗑️ User {user_id} uchun 'Xabarchi' jildi o'chirildi (bo'sh ro'yxat).")
            return

        # 4. Agar filtr bo'lmasa, yangi ID yaratamiz
        if existing_filter_id is None:
            ids = [f.id for f in filter_list if hasattr(f, 'id')]
            existing_filter_id = (max(ids) + 1) if ids else 2 # 1 odatda 'All'
        
        # InputPeers ro'yxatini shakllantirish
        peers = []
        for cid in chat_ids:
            try:
                entity = await client.get_input_entity(cid)
                peers.append(entity)
            except Exception as e:
                logger.debug(f"Peer topilmadi ({cid}): {e}")
                continue

        # Yangi filtr obyektini yaratish
        new_filter = types.DialogFilter(
            id=existing_filter_id,
            title="Xabarchi",
            include_peers=peers,
            pinned_peers=[],
            exclude_peers=[]
        )
        
        # Yangilash so'rovini yuborish
        await client(functions.messages.UpdateDialogFilterRequest(
            id=existing_filter_id,
            filter=new_filter
        ))
        logger.info(f"✅ User {user_id} uchun 'Xabarchi' jildi yangilandi.")
    except Exception as e:
        logger.error(f"Sinxronlashda xatolik: {e}")
        raise e

async def get_folders(user_id: int):
    """Foydalanuvchining barcha jildlarini (DialogFilters) olish."""
    client = _clients.get(user_id)
    if not client: 
        logger.error(f"get_folders: User {user_id} uchun client topilmadi.")
        return []
    try:
        # Client ulanmagan bo'lsa, ulashga harakat qilamiz
        if not client.is_connected():
            await client.connect()

        dialog_filters = await client(functions.messages.GetDialogFiltersRequest())
        filter_list = getattr(dialog_filters, 'filters', dialog_filters) if dialog_filters else []
        if not isinstance(filter_list, list): filter_list = []

        folders = []
        for f in filter_list:
            if isinstance(f, types.DialogFilter):
                folders.append({
                    "id": f.id,
                    "title": f.title
                })
        return folders
    except Exception as e:
        logger.error(f"get_folders xatosi (User {user_id}): {e}")
        return []

async def get_folder_groups(user_id: int, folder_id: int | None = None):
    """Jild ichidagi guruhlarni olish."""
    client = _clients.get(user_id)
    if not client: return []
    
    try:
        if not client.is_connected():
            await client.connect()

        # Barcha dialoglarni yuklab olamiz
        dialogs = await client.get_dialogs(limit=200)
        groups_map = {}
        for d in dialogs:
            if d.is_group or d.is_channel:
                groups_map[d.id] = {
                    "chat_id": d.id,
                    "chat_title": d.title,
                    "chat_username": getattr(d.entity, 'username', None)
                }
        
        if folder_id is None:
            return list(groups_map.values())
        
        dialog_filters = await client(functions.messages.GetDialogFiltersRequest())
        filter_list = getattr(dialog_filters, 'filters', dialog_filters) if dialog_filters else []
        if not isinstance(filter_list, list): filter_list = []

        target_peers = []
        for f in filter_list:
            if isinstance(f, types.DialogFilter) and f.id == folder_id:
                target_peers = f.include_peers
                break
        
        folder_groups = []
        for peer in target_peers:
            pid = None
            if hasattr(peer, 'chat_id'): pid = peer.chat_id
            elif hasattr(peer, 'channel_id'): pid = peer.channel_id
            elif hasattr(peer, 'user_id'): pid = peer.user_id # Bot/User bo'lishi ham mumkin
            
            if pid is None: continue

            # Telethon ID-larni to'g'irlash (guruhlar uchun -100 va h.k.)
            # Eng yaxshisi dialogni peer obyektiga qarab topish
            for gid, ginfo in groups_map.items():
                if str(gid).endswith(str(pid)):
                    folder_groups.append(ginfo)
                    break
        
        return folder_groups
    except Exception as e:
        logger.error(f"get_folder_groups xatosi (User {user_id}): {e}")
        return []



async def send_to_group(user_id: int, chat_id: int, text: str, media_path: str | None = None) -> bool:
    client = _clients.get(user_id)
    if not client: return False
    try:
        if media_path and os.path.exists(media_path):
            await client.send_file(chat_id, media_path, caption=text, parse_mode="html")
        else:
            await client.send_message(chat_id, text, parse_mode="html")
        return True
    except FloodWaitError as e:
        logger.warning(f"⏳ FloodWait: {e.seconds} soniya kutish kerak.")
        await asyncio.sleep(e.seconds)
        return False
    except Exception as e:
        logger.error(f"❌ send_to_group xatosi (User {user_id}, Chat {chat_id}): {e}")
        return False


async def get_me_info(user_id: int) -> dict | None:
    client = _clients.get(user_id)
    if not client: return None
    try:
        me = await client.get_me()
        return {
            "name": me.first_name + (f" {me.last_name}" if me.last_name else ""), 
            "username": me.username, 
            "phone": me.phone, 
            "id": me.id
        }
    except: return None
