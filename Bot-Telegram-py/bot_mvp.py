import asyncio

from bot_app.app_context import bot, dp
from bot_app.handlers import reminder_loop  # noqa: F401
import bot_app.handlers  # noqa: F401


async def main():
    asyncio.create_task(reminder_loop())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
