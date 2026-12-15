# KARA KONSEY Telegram Botu

Bu ilk sürüm tek bir Telegram grubuna göre hazırlanmıştır.

## Özellikler
- İzinsiz reklam/link içeren mesajları silme (basit anahtar kelime ve bağlantı filtresi).
- 100 TL varsayılan reklam başvuru ücreti.
- Banka havalesi/EFT, USDT ve yapılandırılırsa kart ödeme bağlantısı.
- Ödeme bildiriminin yöneticiye iletilmesi; gerçek ödeme kontrolü sonrası yönetici onayı.
- Onaylanan reklamı gruba gönderme.
- Şüpheli mesajlar için risk puanı ve yönetici bildirimi.
- Yönetici komutuyla kalıcı ban / unban.
- SQLite ile başvuru kaydı.

## Kurulum
1. Python 3.10+ kur.
2. Telegram'da `@BotFather` üzerinden `/newbot` komutuyla bot oluştur ve token al.
3. Botu hedef gruba ekle, yönetici yap. Şu izinleri ver:
   - Mesajları silme
   - Kullanıcıları yasaklama
   - Mesaj gönderme
4. BotFather'da botun Privacy Mode ayarını `/setprivacy` > bot > `Disable` yap. Gerekirse botu gruptan çıkarıp yeniden ekle.
5. Bu klasörde `.env.example` dosyasını `.env` olarak kopyala ve alanları doldur:
   - `BOT_TOKEN`: BotFather tokenı
   - `GROUP_ID`: grup kimliği (genellikle -100 ile başlar)
   - `ADMIN_IDS`: yönetici Telegram kullanıcı ID'leri, virgülle ayır
   - `BANK_INFO`, `USDT_INFO`: ödeme talimatları
   - `CARD_PAYMENT_URL`: lisanslı ödeme sağlayıcından aldığın ödeme linki (şimdilik opsiyonel)
6. Terminal:
   ```bash
   python -m venv .venv
   source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```
7. Başlat:
   ```bash
   python -m bot
   ```

## Komutlar
- Herkes: `/start`, `/yardim`, `/reklam`, `/basvuru REKLAM_METNİ`, `/durum`
- Yönetici: `/panel`, `/bekleyen`, `/onayla ID`, `/reddet ID`, `/ban USER_ID`, `/unban USER_ID`

## Ödeme güvenliği
Bot dekont mesajını tek başına gerçek ödeme kanıtı saymaz. Banka/kripto/kart ödemesini hesabından kontrol et; sonra `/onayla ID` kullan. Kart tahsilatı için `CARD_PAYMENT_URL` alanına güvenilir ödeme kuruluşunun sana verdiği linki ekle. Bu örnek kod kart tahsilatını kendisi gerçekleştirmez.

## Önemli sınırlamalar
- Dolandırıcılık filtresi sezgiseldir; tek başına kesin dolandırıcı kararı vermez. Bu nedenle otomatik kalıcı ban uygulamaz, mesajı kaldırıp yöneticilere inceleme bildirimi gönderir. Kalıcı banı yönetici `/ban USER_ID` ile verir.
- Reklam filtresi basit bir başlangıç filtresidir; normal sohbet mesajlarını yanlışlıkla reklam sayabilir. Üretimde kelime listesi, izinli alan adları ve itiraz akışı geliştirilmelidir.
- Sohbeti canlı tutan otomatik sorular/anketler bu ilk sürümde henüz eklenmedi.
- Botun çalışması için sürekli açık bir sunucu/VPS gerekir.
- Tokenı kimseyle paylaşma; `.env` dosyasını herkese açık yere yükleme.
"# zencii" 
