import asyncio
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest

TOKEN = os.getenv("BOT_TOKEN", "").strip()
GROUP_ID = int(os.getenv("GROUP_ID", "0"))
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()}
AD_PRICE = int(os.getenv("AD_PRICE_TL", "100"))
AD_DURATION_HOURS = int(os.getenv("AD_DURATION_HOURS", "24"))
BANK_INFO = os.getenv("BANK_INFO", "Banka hesap bilgileri yönetici tarafından ayarlanacak.")
USDT_INFO = os.getenv("USDT_INFO", "USDT ağ ve cüzdan bilgileri yönetici tarafından ayarlanacak.")
CARD_PAYMENT_URL = os.getenv("CARD_PAYMENT_URL", "").strip()
DB = os.getenv("DB_PATH", "kara_konsey.sqlite3")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN .env dosyasında tanımlanmalı.")

bot = Bot(TOKEN)
dp = Dispatcher()
@dp.message(Command("start"))
async def send_welcome(message):
    await message.answer("Merhaba! Sana nasıl yardımcı olabilirim?")
db = sqlite3.connect(DB)
db.row_factory = sqlite3.Row
db.execute("""CREATE TABLE IF NOT EXISTS ad_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    username TEXT,
    ad_text TEXT NOT NULL,
    method TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    approved_at TEXT


