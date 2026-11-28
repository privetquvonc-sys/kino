import logging
from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, ChatJoinRequest, ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Message
from config import STORAGE_CHAT_ID
import db
from services.subscription import check_subscription

router = Router()


def build_subscription_markup(missing_channels: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for i, ch in enumerate(missing_channels, start=1):
        url = ch.get("invite_link")
        if url:
            buttons.append([InlineKeyboardButton(text=f"Kanal {i}", url=url)])
    buttons.append([InlineKeyboardButton(text="Tasdiqlash", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(CommandStart())
async def cmd_start(message: Message):
    try:
        user_id = message.from_user.id
        missing = await check_subscription(message.bot, user_id)
        if missing:
            markup = build_subscription_markup(missing)
            await message.answer(
                "Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
                reply_markup=markup,
            )
        else:
            await message.answer(
                "Xush kelibsiz! Kino kodini yuboring."
            )
    except Exception as e:
        logging.exception("/start handler error: %s", e)
        try:
            await message.answer("Xatolik yuz berdi. Qayta urinib ko'ring.")
        except Exception:
            pass


@router.callback_query(F.data == "check_sub")
async def handle_check_sub(callback: CallbackQuery):
    try:
        user_id = callback.from_user.id
        missing = await check_subscription(callback.bot, user_id)
        if missing:
            await callback.answer(
                "Siz barcha kanallarga obuna bo'lmadingiz!", show_alert=True
            )
            markup = build_subscription_markup(missing)
            try:
                await callback.message.edit_text(
                    "Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
                    reply_markup=markup,
                )
            except Exception:
                pass
        else:
            await callback.answer("Obuna tasdiqlandi!")
            try:
                await callback.message.edit_text(
                    "Obuna muvaffaqiyatli tasdiqlandi! Kino kodini yuboring."
                )
            except Exception:
                await callback.message.answer(
                    "Obuna muvaffaqiyatli tasdiqlandi! Kino kodini yuboring."
                )
    except Exception as e:
        logging.exception("check_sub callback error: %s", e)
        try:
            await callback.answer("Xatolik yuz berdi.", show_alert=True)
        except Exception:
            pass


@router.chat_join_request()
async def handle_join(event: ChatJoinRequest):
    try:
        await db.save_join_request(event.from_user.id, event.chat.id)
    except Exception as e:
        logging.exception("Chat join request handler error: %s", e)


@router.chat_member()
async def handle_chat_member_update(event: ChatMemberUpdated):
    try:
        # If user left or was kicked/declined, remove pending join request record
        if event.new_chat_member.status in ("left", "kicked"):
            if hasattr(db, "remove_join_request"):
                await db.remove_join_request(event.from_user.id, event.chat.id)
    except Exception as e:
        logging.exception("Chat member update handler error: %s", e)


@router.message(F.text, ~F.text.startswith("/"))
async def handle_movie_code(message: Message):
    try:
        user_id = message.from_user.id
        missing = await check_subscription(message.bot, user_id)
        if missing:
            markup = build_subscription_markup(missing)
            await message.answer(
                "Kino olishdan oldin quyidagi kanallarga obuna bo'ling:",
                reply_markup=markup,
            )
            return

        code = message.text.strip()
        movie = None
        if hasattr(db, "get_movie"):
            movie = await db.get_movie(code)

        if not movie:
            await message.answer("Bunday kodli kino topilmadi.")
            return

        # movie can be dict or tuple/list: (id, code, file_id/msg_id, description)
        if isinstance(movie, dict):
            msg_id = movie.get("file_id") or movie.get("message_id")
        else:
            msg_id = movie[2]

        try:
            msg_id = int(msg_id)
        except (ValueError, TypeError):
            logging.error("Invalid message_id for movie %s: %s", code, msg_id)
            await message.answer("Kino yuklashda xatolik yuz berdi.")
            return

        await message.bot.copy_message(
            chat_id=message.chat.id,
            from_chat_id=STORAGE_CHAT_ID,
            message_id=msg_id,
        )
    except Exception as e:
        logging.exception("handle_movie_code error: %s", e)
        try:
            await message.answer("Xatolik yuz berdi. Qayta urinib ko'ring.")
        except Exception:
            pass
