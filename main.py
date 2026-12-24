
import asyncio
import os
import time

from aiogram import Bot, Dispatcher
from aiogram.types import Message

TOKEN = os.environ["BOT_TOKEN"]

dp = Dispatcher()

AUTO_REPLY = """အခုဟာက auto reply ပါဗျ ❤️

ကျွန်တော်တက်လာရင် စာအကုန်ပြန်ပေးပါ့မယ် ❤️"""

# Minimum time between two auto replies in the same chat.
COOLDOWN_SECONDS = 6 * 60 * 60

# (business_connection_id, chat_id) -> time of the last auto reply.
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
    if not message.from_user or message.from_user.id != message.chat.id:
        return

    key = (message.business_connection_id, message.chat.id)
    now = time.monotonic()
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
        last_reply_at.pop(key, None)
        raise


async def main():
    bot = Bot(token=TOKEN)

    await dp.start_polling(
        bot,
        allowed_updates=["business_connection", "business_message"]
    )


if __name__ == "__main__":
    asyncio.run(main())
