
import asyncio
import os
from aiogram import Bot, Dispatcher
from aiogram.types import Message

TOKEN = os.environ["BOT_TOKEN"]

dp = Dispatcher()

AUTO_REPLY = """အခုဟာက auto reply ပါဗျ ❤️

ကျွန်တော်တက်လာရင် စာအကုန်ပြန်ပေးပါ့မယ် ❤️"""

async def main():
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
