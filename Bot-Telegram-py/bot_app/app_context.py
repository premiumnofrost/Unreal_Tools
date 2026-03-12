import asyncio
import logging
import os

from aiogram import Bot, Dispatcher

try:
    from zoneinfo import ZoneInfo
except ModuleNotFoundError:
    from backports.zoneinfo import ZoneInfo

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "0"))
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", str(ADMIN_CHAT_ID)))
TIMEZONE_NAME = os.getenv("TIMEZONE", "Europe/Moscow")
AMIR_USERNAME = os.getenv("AMIR_USERNAME", os.getenv("ALIK_USERNAME", "amir_monapoly")).lstrip("@")
PODCAST_URL = os.getenv("PODCAST_URL", "https://example.com/podcast")
PRICE_PDF_PATH = os.getenv("PRICE_PDF_PATH", "price.pdf")
PHOTO_PATH = os.getenv("PHOTO_PATH", "intro_session.jpg")
LEADS_FILE = os.getenv("LEADS_FILE", "leads.json")
BOOKING_STARS_50 = int(os.getenv("BOOKING_STARS_50", "1"))
BOOKING_STARS_30 = int(os.getenv("BOOKING_STARS_30", "1"))
BOOKED_SLOTS_FILE = os.getenv("BOOKED_SLOTS_FILE", "booked_slots.json")
BLOCKED_SLOTS_FILE = os.getenv("BLOCKED_SLOTS_FILE", "blocked_slots.json")
REMINDER_CHECK_SECONDS = int(os.getenv("REMINDER_CHECK_SECONDS", "30"))
USER_PROGRESS_FILE = os.getenv("USER_PROGRESS_FILE", "user_progress.json")

TZ = ZoneInfo(TIMEZONE_NAME)

if not BOT_TOKEN or ADMIN_CHAT_ID == 0:
    raise RuntimeError("Set BOT_TOKEN and ADMIN_CHAT_ID env vars")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
storage_lock = asyncio.Lock()
