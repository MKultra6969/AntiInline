import aiosqlite
import logging
import os

logger = logging.getLogger("bot.database")

DB_FOLDER = "data"
DB_NAME = f"{DB_FOLDER}/data.db"

async def init_db():
    if not os.path.exists(DB_FOLDER):
        os.makedirs(DB_FOLDER)
        logger.info(f"Создана директория для БД: {DB_FOLDER}")

    try:
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    chat_id INTEGER PRIMARY KEY,
                    is_active INTEGER DEFAULT 1
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS whitelist (
                    chat_id INTEGER,
                    bot_username TEXT,
                    UNIQUE(chat_id, bot_username)
                )
            """)
            await db.commit()
        logger.info(f"База данных подключена: {DB_NAME}")
    except Exception as e:
        logger.critical(f"Ошибка инициализации БД: {e}")

async def get_status(chat_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT is_active FROM settings WHERE chat_id = ?", (chat_id,)) as cursor:
            row = await cursor.fetchone()
            if row is None:
                await db.execute("INSERT INTO settings (chat_id, is_active) VALUES (?, ?)", (chat_id, 1))
                await db.commit()
                logger.info(f"Создана новая запись настроек для чата {chat_id} (Default: Active)")
                return True
            return bool(row[0])

async def toggle_status(chat_id: int):
    current = await get_status(chat_id)
    new_status = 0 if current else 1
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR REPLACE INTO settings (chat_id, is_active) VALUES (?, ?)", (chat_id, new_status))
        await db.commit()
    logger.info(f"Изменен статус для чата {chat_id}: {'ON' if new_status else 'OFF'}")
    return bool(new_status)

async def add_to_whitelist(chat_id: int, bot_username: str):
    bot_username = bot_username.replace('@', '').lower()
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR IGNORE INTO whitelist (chat_id, bot_username) VALUES (?, ?)", (chat_id, bot_username))
        await db.commit()
    logger.info(f"В whitelist чата {chat_id} добавлен бот: {bot_username}")

async def remove_from_whitelist(chat_id: int, bot_username: str):
    bot_username = bot_username.replace('@', '').lower()
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM whitelist WHERE chat_id = ? AND bot_username = ?", (chat_id, bot_username))
        await db.commit()
    logger.info(f"Из whitelist чата {chat_id} удален бот: {bot_username}")

async def get_whitelist(chat_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT bot_username FROM whitelist WHERE chat_id = ?", (chat_id,)) as cursor:
            rows = await cursor.fetchall()
            return [row[0] for row in rows]

async def is_in_whitelist(chat_id: int, bot_username: str):
    bot_username = bot_username.lower()
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT 1 FROM whitelist WHERE chat_id = ? AND bot_username = ?", (chat_id, bot_username)) as cursor:
            result = await cursor.fetchone() is not None
            if result:
                logger.debug(f"Бот {bot_username} найден в whitelist чата {chat_id}")
            return result