import os
import sys
import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command, CommandObject
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.client.default import DefaultBotProperties

from database import (
    init_db, get_status, toggle_status, 
    add_to_whitelist, remove_from_whitelist, 
    get_whitelist, is_in_whitelist
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("bot.main")

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    logger.critical("Переменная BOT_TOKEN не найдена! Бот остановлен.")
    sys.exit(1)

bot = Bot(
    token=TOKEN, 
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()

async def check_admin(message: Message, command_name: str) -> bool:
    user = message.from_user
    chat = message.chat
    
    if chat.type == 'private':
        return True

    try:
        member = await chat.get_member(user.id)
        is_admin_or_creator = member.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR]
        
        if is_admin_or_creator:
            logger.info(f"ADMIN ACTION | User: {user.id} (@{user.username}) | Chat: {chat.id} | Command: {command_name}")
            return True
        else:
            logger.warning(f"UNAUTHORIZED | User: {user.id} (@{user.username}) tried {command_name} in Chat: {chat.id}")
            return False
    except Exception as e:
        logger.error(f"Ошибка при проверке прав администратора: {e}")
        return False

@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if not await check_admin(message, "/admin"):
        return
    
    chat_id = message.chat.id
    status = await get_status(chat_id)
    whitelist = await get_whitelist(chat_id)
    
    status_icon = "✅" if status else "❌"
    status_text = "<b>АКТИВЕН</b>" if status else "<b>ОТКЛЮЧЕН</b>"
    
    if not whitelist:
        wl_display = "▫️ <i>Список пуст. Все инлайн сообщения блокируются.</i>"
    else:
        lines = []
        for index, bot_name in enumerate(whitelist, start=1):
            lines.append(f"{index}. <code>@{bot_name}</code>")
        wl_display = "\n".join(lines)
    
    text = (
        f"🛡 <b>Панель управления блокировщиком</b>\n\n"
        f"Состояние: {status_icon} {status_text}\n"
        f"➖➖➖➖➖➖➖➖➖➖\n"
        f"📜 <b>Белый список (разрешенные):</b>\n\n"
        f"{wl_display}\n"
        f"➖➖➖➖➖➖➖➖➖➖\n"
        f"⚙️ <b>Быстрые команды:</b>\n"
        f"<code>/toggle</code> — Включить / Выключить\n"
        f"<code>/wl_add @bot</code> — Добавить бота\n"
        f"<code>/wl_del @bot</code> — Удалить бота"
    )
    await message.answer(text)

@dp.message(Command("toggle"))
async def cmd_toggle(message: Message):
    if not await check_admin(message, "/toggle"):
        return
    
    new_status = await toggle_status(message.chat.id)
    text = "✅ <b>Блокировщик включен.</b>" if new_status else "❌ <b>Блокировщик выключен.</b>"
    await message.answer(text)

@dp.message(Command("wl_add"))
async def cmd_wl_add(message: Message, command: CommandObject):
    if not await check_admin(message, "/wl_add"):
        return
    
    if not command.args:
        await message.answer("⚠️ Укажите юзернейм бота.\nПример: <code>/wl_add @gif</code>")
        return

    bot_name = command.args.split()[0]
    await add_to_whitelist(message.chat.id, bot_name)
    await message.answer(f"✅ Бот <code>{bot_name}</code> добавлен в белый список.")

@dp.message(Command("wl_del"))
async def cmd_wl_del(message: Message, command: CommandObject):
    if not await check_admin(message, "/wl_del"):
        return
    
    if not command.args:
        await message.answer("⚠️ Укажите юзернейм бота.\nПример: <code>/wl_del @gif</code>")
        return

    bot_name = command.args.split()[0]
    await remove_from_whitelist(message.chat.id, bot_name)
    await message.answer(f"🗑 Бот <code>{bot_name}</code> удален из белого списка.")


@dp.message(F.via_bot)
async def inline_message_handler(message: Message):
    chat_id = message.chat.id
    user = message.from_user
    
    is_active = await get_status(chat_id)
    if not is_active:
        return

    via_bot_username = message.via_bot.username

    if await is_in_whitelist(chat_id, via_bot_username):
        return 

    try:
        await message.delete()
        logger.info(
            f"BLOCKED | User: {user.id} | Chat: {chat_id} | "
            f"Via Bot: @{via_bot_username} | Content: {message.content_type}"
        )
    except Exception as e:
        logger.error(f"FAIL DELETE | Chat: {chat_id} | Msg ID: {message.message_id} | Error: {e}")

async def main():
    logger.info("Запуск бота...")
    await init_db()
    logger.info("Бот готов к работе (Polling)")
    
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")