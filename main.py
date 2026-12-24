
import asyncio
import os
import time

from aiogram import Bot, Dispatcher
from aiogram.types import Message

TOKEN = os.environ["BOT_TOKEN"]

dp = Dispatcher()

AUTO_REPLY = """အခုဟာက auto reply ပါဗျ ❤️

ကျွန်တော်တက်လာရင် စာအကုန်ပြန်ပေးပါ့မယ် ❤️"""

# No auto reply in a chat for this long after an auto reply or your own reply.
COOLDOWN_SECONDS = 6 * 60 * 60

# (business_connection_id, chat_id) -> time the cooldown started.
# Kept in memory, so it starts empty after a restart.
last_reply_at: dict[tuple[str, int], float] = {}


@dp.business_message()
async def auto_reply(message: Message, bot: Bot):
    if not message.business_connection_id:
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
