"""User-facing bot messages (Uzbek, Latin script)."""

# Inline buttons
CHANNEL_BUTTON_TEXT = "{i} - kanal"
CONFIRM_BUTTON_TEXT = "✅ Tasdiqlash"

# /start messages
START_SUBSCRIBE_TEXT = (
    "🎬 <b>Salom! Kino olamiga xush kelibsiz!</b>\n\n"
    "⚠️ <b>Botdan to'liq foydalanish uchun quyidagi kanallarga obuna bo'ling</b> 👇"
)
START_WELCOME_TEXT = (
    "🎬 <b>Salom! Kino olamiga xush kelibsiz!</b>\n"
    "🍿 Endi kino kodini yuboring 👇"
)

# Subscription check messages
SUBSCRIBE_REQUIRED_TEXT = (
    "⚠️ <b>Botdan to'liq foydalanish uchun quyidagi kanallarga obuna bo'ling</b> 👇"
)
SUB_NOT_CONFIRMED_ALERT = (
    "❌ Siz hali barcha kanallarga obuna bo'lmadingiz! "
    "Avval kanallarga a'zo bo'ling."
)
SUB_CONFIRMED_ALERT = "✅ Obuna tasdiqlandi!"
SUB_CONFIRMED_TEXT = "✅ <b>Zo'r!</b> Endi kino kodini yuboring 🍿"
SUB_CONFIRMED_SENDING_TEXT = "✅ <b>Zo'r!</b> Obuna tasdiqlandi, kino yuborilmoqda... 🎬"

# Movie lookup messages
MOVIE_NOT_FOUND_TEXT = "😕 Bunday kodli kino topilmadi, kodni qayta tekshiring."
MOVIE_LOAD_ERROR_TEXT = "⚠️ Kino yuklashda xatolik yuz berdi, birozdan keyin urinib ko'ring."

# Generic error messages
ERROR_TEXT = "⚠️ Xatolik yuz berdi. Qayta urinib ko'ring."
ERROR_ALERT_TEXT = "⚠️ Xatolik yuz berdi."
