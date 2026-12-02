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

# Admin broadcast messages
ADMIN_BROADCAST_BTN = "📢 Broadcast"
BROADCAST_PROMPT_TEXT = (
    "📢 <b>Broadcast</b>\n\n"
    "Barcha foydalanuvchilarga yuboriladigan xabarni yuboring "
    "(matn, rasm yoki video izohi bilan):"
)
BROADCAST_UNSUPPORTED_TEXT = (
    "⚠️ Faqat matn, rasm yoki video (izohli) xabar yuboring:"
)
BROADCAST_NO_USERS_TEXT = "ℹ️ Hozircha bazada foydalanuvchilar mavjud emas."
BROADCAST_CONFIRM_TEXT = (
    "📤 Ushbu xabarni <b>{count}</b> ta foydalanuvchiga yuborishni tasdiqlaysizmi?"
)
BROADCAST_CONFIRM_BTN = "✅ Yuborish"
BROADCAST_CANCEL_BTN = "❌ Bekor qilish"
BROADCAST_STARTED_TEXT = "⏳ Xabar foydalanuvchilarga yuborilmoqda..."
BROADCAST_DONE_TEXT = (
    "✅ <b>Broadcast yakunlandi!</b>\n\n"
    "📨 Yuborildi: <b>{sent}</b>\n"
    "❌ Yuborilmadi: <b>{failed}</b>"
)
