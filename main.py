
import asyncio
import os
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message

TOKEN = os.environ["BOT_TOKEN"]

dp = Dispatcher()

AUTO_REPLY = """အခုဟာက auto reply ပါဗျ ❤️

ကျွန်တော်တက်လာရင် စာအကုန်ပြန်ပေးပါ့မယ် ❤️"""

# Direct messages to the bot
@dp.message(F.chat.type == "private")
async def reply_to_message(message: Message):
    await message.answer(AUTO_REPLY)


# Messages to the owner's account (Telegram Business). The owner's own
# outgoing messages arrive here too, so only answer the other person.
@dp.business_message(F.from_user.id == F.chat.id)
async def reply_to_business_message(message: Message):
    await message.answer(AUTO_REPLY)


async def main():
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
