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
@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "Merhaba! Sana nasıl yardımcı olabilirim?")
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
)""")
db.execute("""CREATE TABLE IF NOT EXISTS ad_permissions (
    user_id INTEGER PRIMARY KEY,
    expires_at TEXT NOT NULL
)""")
db.execute("""CREATE TABLE IF NOT EXISTS risk_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    username TEXT,
    score INTEGER,
    reason TEXT,
    message_text TEXT,
    created_at TEXT
)""")
db.commit()

URL_RE = re.compile(r"(https?://|www\\.|t\\.me/|telegram\\.me/)", re.I)
RISK_TERMS = [
    "garantili kazanç", "kesin kazanç", "şifreni gönder", "hesabını doğrula",
    "yatırımını ikiye katla", "önce para gönder", "kolay para", "bedava usdt",
    "kripto sinyali", "iban gönder", "çekiliş kazandın"
]

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def now():
    return datetime.now(timezone.utc)

def permission_active(user_id: int) -> bool:
    row = db.execute("SELECT expires_at FROM ad_permissions WHERE user_id=?", (user_id,)).fetchone()
    if not row:
        return False
    try:
        return datetime.fromisoformat(row["expires_at"]) > now()
    except Exception:
        return False

def assess_risk(text: str):
    low = text.lower()
    reasons = []
    score = 0
    if URL_RE.search(text):
        score += 20
        reasons.append("Bağlantı içeriyor")
    for term in RISK_TERMS:
        if term in low:
            score += 25
            reasons.append(f"Riskli ifade: {term}")
    if re.search(r"\\b(iban|tc kimlik|şifre|seed phrase|özel anahtar)\\b", low):
        score += 30
        reasons.append("Hassas bilgi/ödeme talebi")
    return min(score, 100), "; ".join(reasons)

async def notify_admins(text: str):
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, text)
        except Exception:
            pass

def payment_keyboard():
    buttons = [
        [InlineKeyboardButton(text="Banka havalesi / EFT", callback_data="pay:bank")],
        [InlineKeyboardButton(text="USDT", callback_data="pay:usdt")],
    ]
    if CARD_PAYMENT_URL:
        buttons.append([InlineKeyboardButton(text="Kartla ödeme", url=CARD_PAYMENT_URL)])
    else:
        buttons.append([InlineKeyboardButton(text="Kartla ödeme bilgisi iste", callback_data="pay:card")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "👑 KARA KONSEY reklam ve güvenlik botuna hoş geldin.\\n\\n"
        f"Reklam başvuru ücreti: {AD_PRICE} TL.\\n"
        "Reklam başvurusu için /reklam yaz.\\n"
        "Yardım için /yardim yaz."
    )

@dp.message(Command("yardim"))
async def help_cmd(message: Message):
    await message.answer(
        "/reklam – Ücretli reklam başvurusu\\n"
        "/durum – Reklam başvurunun durumunu gör\\n"
        "/panel – Yönetici komutları (yalnız yöneticiler)"
    )

@dp.message(Command("reklam"))
async def ad_cmd(message: Message):
    await message.answer(
        f"Reklam ücreti: {AD_PRICE} TL.\\n"
        "Reklam metnini tek mesaj olarak gönder. Ardından ödeme yöntemini seçebilirsin."
    )
    await message.answer("Örnek: /basvuru Reklam metniniz")

@dp.message(Command("basvuru"))
async def application(message: Message):
    ad_text = (message.text or "").partition(" ")[2].strip()
    if not ad_text:
        await message.answer("Kullanım: /basvuru Reklam metniniz")
        return
    if len(ad_text) > 1500:
        await message.answer("Reklam metni en fazla 1500 karakter olabilir.")
        return
    score, reason = assess_risk(ad_text)
    if score >= 50:
        await message.answer("Bu reklam metni güvenlik filtresine takıldı. Yönetici incelemesine gönderildi.")
        await notify_admins(f"⚠️ Reklam başvurusu risk incelemesi\\nKullanıcı: {message.from_user.id}\\nRisk: {score}/100\\nNeden: {reason}\\nMetin: {ad_text[:700]}")
        return
    db.execute(
        "INSERT INTO ad_requests(user_id, username, ad_text, method, status, created_at) VALUES(?,?,?,?,?,?)",
        (message.from_user.id, message.from_user.username or "", ad_text, "", "awaiting_payment_method", now().isoformat())
    )
    db.commit()
    req_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    await message.answer(
        f"Başvurun alındı. Başvuru numarası: #{req_id}\\n"
        f"Tutar: {AD_PRICE} TL\\nÖdeme yöntemini seç:",
        reply_markup=payment_keyboard()
    )

@dp.callback_query(F.data.startswith("pay:"))
async def choose_payment(call: CallbackQuery):
    method = call.data.split(":", 1)[1]
    row = db.execute(
        "SELECT id FROM ad_requests WHERE user_id=? AND status='awaiting_payment_method' ORDER BY id DESC LIMIT 1",
        (call.from_user.id,)
    ).fetchone()
    if not row:
        await call.answer("Önce /basvuru ile reklam başvurusu oluştur.", show_alert=True)
        return
    req_id = row["id"]
    db.execute("UPDATE ad_requests SET method=?, status='awaiting_payment' WHERE id=?", (method, req_id))
    db.commit()
    info = {
        "bank": BANK_INFO,
        "usdt": USDT_INFO,
        "card": "Kartla ödeme için yönetici ödeme bağlantısı tanımlamamış. Yöneticiyle iletişime geç."
    }.get(method, "")
    await call.message.answer(
        f"Başvuru #{req_id} için ödeme yöntemi: {method.upper()}\\n"
        f"{info}\\n\\n"
        "Ödeme yaptıktan sonra bu bota dekontu veya işlem referansını mesaj olarak gönder. "
        "Ödeme, yönetici kontrol edip onaylayana kadar reklam yayımlanmaz."
    )
    await call.answer()

@dp.message(F.chat.type == ChatType.PRIVATE)
async def private_receipt(message: Message):
    if (message.text or "").startswith("/"):
        return
    row = db.execute(
        "SELECT id, method FROM ad_requests WHERE user_id=? AND status='awaiting_payment' ORDER BY id DESC LIMIT 1",
        (message.from_user.id,)
    ).fetchone()
    if not row:
        return
    db.execute("UPDATE ad_requests SET status='payment_review' WHERE id=?", (row["id"],))
    db.commit()
    await message.answer(f"Ödeme bildirimin #{row['id']} yöneticilere iletildi. Onay sonrası bilgi verilecek.")
    await notify_admins(
        f"💳 ÖDEME İNCELEMESİ #{row['id']}\\nKullanıcı: {message.from_user.id} (@{message.from_user.username or 'yok'})\\n"
        f"Yöntem: {row['method']}\\nBildirim: {(message.text or '[medya/dekont]')[:500]}\\n"
        f"Onay: /onayla {row['id']}\\nReddet: /reddet {row['id']}"
    )

@dp.message(Command("durum"))
async def status_cmd(message: Message):
    row = db.execute(
        "SELECT id, status, method FROM ad_requests WHERE user_id=? ORDER BY id DESC LIMIT 1",
        (message.from_user.id,)
    ).fetchone()
    if not row:
        await message.answer("Henüz reklam başvurun yok.")
    else:
        await message.answer(f"Başvuru #{row['id']} – Durum: {row['status']} – Ödeme: {row['method'] or 'seçilmedi'}")

@dp.message(Command("panel"))
async def panel(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Bu komut yalnız yöneticilere açıktır.")
        return
    await message.answer(
        "👑 KARA KONSEY Yönetici Komutları\\n"
        "/bekleyen – Ödeme bekleyen başvurular\\n"
        "/onayla ID – Ödemeyi onayla ve reklamı gruba gönder\\n"
        "/reddet ID – Başvuruyu reddet\\n"
        "/ban USER_ID – Kullanıcıyı kalıcı yasakla\\n"
        "/unban USER_ID – Yasağı kaldır"
    )

@dp.message(Command("bekleyen"))
async def pending(message: Message):
    if not is_admin(message.from_user.id):
        return
    rows = db.execute("SELECT id,user_id,method,status FROM ad_requests WHERE status='payment_review' ORDER BY id DESC LIMIT 20").fetchall()
    if not rows:
        await message.answer("Ödeme incelemesinde başvuru yok.")
        return
    await message.answer("\\n".join([f"#{r['id']} | kullanıcı {r['user_id']} | {r['method']} | {r['status']}" for r in rows]))

@dp.message(Command("onayla"))
async def approve(message: Message):
    if not is_admin(message.from_user.id):
        return
    try:
        req_id = int(message.text.split()[1])
    except Exception:
        await message.answer("Kullanım: /onayla ID")
        return
    row = db.execute("SELECT * FROM ad_requests WHERE id=?", (req_id,)).fetchone()
    if not row or row["status"] != "payment_review":
        await message.answer("Bu başvuru bulunamadı veya ödeme incelemesinde değil.")
        return
    try:
        await bot.send_message(GROUP_ID, f"📢 ÜCRETLİ REKLAM\\n\\n{row['ad_text']}\\n\\n— KARA KONSEY")
        db.execute("UPDATE ad_requests SET status='approved', approved_at=? WHERE id=?", (now().isoformat(), req_id))
        db.commit()
        await bot.send_message(row["user_id"], f"Başvurun #{req_id} onaylandı ve reklam grupta yayımlandı.")
        await message.answer(f"#{req_id} onaylandı.")
    except Exception as e:
        await message.answer(f"Yayımlama başarısız: {e}")

@dp.message(Command("reddet"))
async def reject(message: Message):
    if not is_admin(message.from_user.id):
        return
    try:
        req_id = int(message.text.split()[1])
    except Exception:
        await message.answer("Kullanım: /reddet ID")
        return
    row = db.execute("SELECT user_id FROM ad_requests WHERE id=?", (req_id,)).fetchone()
    if not row:
        await message.answer("Başvuru bulunamadı.")
        return
    db.execute("UPDATE ad_requests SET status='rejected' WHERE id=?", (req_id,))
    db.commit()
    await bot.send_message(row["user_id"], f"Reklam başvurun #{req_id} reddedildi. Yöneticiyle iletişime geçebilirsin.")
    await message.answer("Başvuru reddedildi.")

@dp.message(Command("ban"))
async def ban(message: Message):
    if not is_admin(message.from_user.id):
        return
    try:
        user_id = int(message.text.split()[1])
        await bot.ban_chat_member(GROUP_ID, user_id)
        await message.answer(f"{user_id} gruptan kalıcı olarak yasaklandı.")
    except Exception as e:
        await message.answer(f"Ban başarısız: {e}")

@dp.message(Command("unban"))
async def unban(message: Message):
    if not is_admin(message.from_user.id):
        return
    try:
        user_id = int(message.text.split()[1])
        await bot.unban_chat_member(GROUP_ID, user_id, only_if_banned=True)
        await message.answer(f"{user_id} yasağı kaldırıldı.")
    except Exception as e:
        await message.answer(f"İşlem başarısız: {e}")

@dp.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def moderate_group(message: Message):
    if GROUP_ID and message.chat.id != GROUP_ID:
        return
    if not message.from_user or is_admin(message.from_user.id):
        return
    text = message.text or message.caption or ""
    if not text:
        return
    score, reason = assess_risk(text)

    # Paid permission allows one advertising message during the validity window.
    looks_like_ad = bool(URL_RE.search(text)) or any(k in text.lower() for k in ["satılık", "kiralık", "kampanya", "indirim", "reklam", "kazanç", "yatırım"])
    if looks_like_ad and not permission_active(message.from_user.id):
        try:
            await message.delete()
            await message.answer(
                f"⚠️ {message.from_user.mention_html()}, izinsiz reklam kaldırıldı. "
                f"Reklam vermek için özelden bota /reklam yaz.",
                parse_mode="HTML"
            )
        except TelegramBadRequest:
            pass
        await notify_admins(f"İzinsiz reklam silindi. Kullanıcı: {message.from_user.id} (@{message.from_user.username or 'yok'})")
        return

    if score >= 50:
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        await notify_admins(
            f"🚨 ŞÜPHELİ MESAJ\\nKullanıcı: {message.from_user.id} (@{message.from_user.username or 'yok'})\\n"
            f"Risk puanı: {score}/100\\nNeden: {reason}\\nMesaj: {text[:700]}\\n"
            f"İnceleme sonrası gerekirse /ban {message.from_user.id}"
        )

async def main():
    if GROUP_ID == 0:
        raise RuntimeError("GROUP_ID .env dosyasında tanımlanmalı.")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
