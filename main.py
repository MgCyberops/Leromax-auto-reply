
import asyncio
import os

from aiogram import Bot, Dispatcher
from aiogram.types import Message

TOKEN = os.environ["BOT_TOKEN"]

dp = Dispatcher()

AUTO_REPLY = """အခုဟာက auto reply ပါဗျ ❤️

ကျွန်တော်တက်လာရင် စာအကုန်ပြန်ပေးပါ့မယ် ❤️"""


@dp.business_message()
async def auto_reply(message: Message, bot: Bot):
    if not message.business_connection_id:
        return

    if message.from_user and message.from_user.is_bot:
        return

    await bot.send_message(
        chat_id=message.chat.id,
        text=AUTO_REPLY,
        business_connection_id=message.business_connection_id
    )


async def main():
    bot = Bot(token=TOKEN)

    await dp.start_polling(
        bot,
        allowed_updates=["business_connection", "business_message"]
    )


if __name__ == "__main__":
    asyncio.run(main())
