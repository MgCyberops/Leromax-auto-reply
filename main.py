
import asyncio
import logging
import os
import time

from aiogram import Bot, Dispatcher
from aiogram.types import BusinessConnection, Message

TOKEN = os.environ["BOT_TOKEN"]
# Telegram user ID of the only account the bot works for.
OWNER_ID = int(os.environ["OWNER_ID"])

dp = Dispatcher()

AUTO_REPLY = """အခုဟာက auto reply ပါဗျ ❤️

ကျွန်တော်တက်လာရင် စာအကုန်ပြန်ပေးပါ့မယ် ❤️"""

# No auto reply in a chat for this long after an auto reply or your own reply.
COOLDOWN_SECONDS = 6 * 60 * 60

# (business_connection_id, chat_id) -> time the cooldown started.
# Kept in memory, so it starts empty after a restart.
last_reply_at: dict[tuple[str, int], float] = {}

# business_connection_id -> latest known state of that connection.
connections: dict[str, BusinessConnection] = {}
# Updates pass through one at a time, so they stay in the order received.
connection_lock = asyncio.Lock()


def remember_connection(connection: BusinessConnection):
    connections[connection.id] = connection
    if connection.user.id != OWNER_ID:
        logging.warning("Ignoring a business connection from another account")


async def get_connection(connection_id: str, bot: Bot) -> BusinessConnection:
    async with connection_lock:
        if connection_id not in connections:
            # If this lookup fails it raises, so nothing is sent.
            remember_connection(await bot.get_business_connection(connection_id))
        return connections[connection_id]


def can_send_reply(connection: BusinessConnection) -> bool:
    return bool(
        connection.is_enabled
        and connection.rights
        and connection.rights.can_reply
    )


# Telegram sends this when a connection or its permissions change.
@dp.business_connection()
async def connection_changed(connection: BusinessConnection):
    async with connection_lock:
        remember_connection(connection)


@dp.business_message()
async def auto_reply(message: Message, bot: Bot):
    if not message.business_connection_id:
        return

    connection = await get_connection(message.business_connection_id, bot)
    if connection.user.id != OWNER_ID:
        return

    if message.from_user and message.from_user.is_bot:
        return

    # A business chat is private, so its ID is the customer's user ID.
    # Messages you send there have your user ID as the sender instead.
    if not message.from_user:
        return

    key = (message.business_connection_id, message.chat.id)
    now = time.monotonic()

    if message.from_user.id != message.chat.id:
        # Only a reply you send yourself starts the cooldown, not one from
        # this bot, an away or greeting message, or a scheduled message.
        if not message.sender_business_bot and not message.is_from_offline:
            last_reply_at[key] = now
        return

    if not can_send_reply(connection):
        return

    previous = last_reply_at.get(key)
    if previous is not None and now - previous < COOLDOWN_SECONDS:
        return

    # Recorded before sending, so a burst of messages gets only one reply.
    last_reply_at[key] = now
    try:
        await bot.send_message(
            chat_id=message.chat.id,
            text=AUTO_REPLY,
            business_connection_id=message.business_connection_id
        )
    except Exception:
        # Keep the cooldown if you replied while this was sending.
        if last_reply_at.get(key) == now:
            del last_reply_at[key]
        raise


async def main():
    bot = Bot(token=TOKEN)

    await dp.start_polling(
        bot,
        allowed_updates=["business_connection", "business_message"]
    )


if __name__ == "__main__":
    asyncio.run(main())
