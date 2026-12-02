import logging
from aiogram import Bot, F, Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import CallbackQuery, ChatJoinRequest, ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Message
from config import STORAGE_CHAT_ID
import db
from services.subscription import check_subscription
import texts

router = Router()

# Deep-link orqali kelgan va obunani kutayotgan kino kodlari: {user_id: code}
pending_movie_codes: dict[int, str] = {}


def build_subscription_markup(missing_channels: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for i, ch in enumerate(missing_channels, start=1):
        url = ch.get("invite_link")
        if url:
            buttons.append([InlineKeyboardButton(text=texts.CHANNEL_BUTTON_TEXT.format(i=i), url=url)])
    buttons.append([InlineKeyboardButton(text=texts.CONFIRM_BUTTON_TEXT, callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def _send_movie_by_code(bot: Bot, chat_id: int, code: str) -> None:
    """Look up a movie by code and copy it from storage to chat_id."""
    movie = None
    if hasattr(db, "get_movie"):
        movie = await db.get_movie(code)

    if not movie:
        await bot.send_message(chat_id=chat_id, text=texts.MOVIE_NOT_FOUND_TEXT)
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
        await bot.send_message(chat_id=chat_id, text=texts.MOVIE_LOAD_ERROR_TEXT)
        return

    await bot.copy_message(
        chat_id=chat_id,
        from_chat_id=STORAGE_CHAT_ID,
        message_id=msg_id,
    )


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    try:
        user_id = message.from_user.id
        if hasattr(db, "add_user"):
            try:
                await db.add_user(user_id)
            except Exception as db_err:
                logging.exception("add_user error for %s: %s", user_id, db_err)
        code = command.args.strip() if command.args else ""
        missing = await check_subscription(message.bot, user_id)
        if missing:
            if code:
                pending_movie_codes[user_id] = code
            else:
                pending_movie_codes.pop(user_id, None)
            markup = build_subscription_markup(missing)
            await message.answer(
                texts.START_SUBSCRIBE_TEXT,
                reply_markup=markup,
            )
        else:
            pending_movie_codes.pop(user_id, None)
            if code:
                await _send_movie_by_code(message.bot, message.chat.id, code)
            else:
                await message.answer(
                    texts.START_WELCOME_TEXT
                )
    except Exception as e:
        logging.exception("/start handler error: %s", e)
        try:
            await message.answer(texts.ERROR_TEXT)
        except Exception:
            pass


@router.callback_query(F.data == "check_sub")
async def handle_check_sub(callback: CallbackQuery):
    try:
        user_id = callback.from_user.id
        missing = await check_subscription(callback.bot, user_id)
        if missing:
            await callback.answer(
                texts.SUB_NOT_CONFIRMED_ALERT, show_alert=True
            )
            markup = build_subscription_markup(missing)
            try:
                await callback.message.edit_text(
                    texts.SUBSCRIBE_REQUIRED_TEXT,
                    reply_markup=markup,
                )
            except Exception:
                pass
        else:
            await callback.answer(texts.SUB_CONFIRMED_ALERT)
            pending_code = pending_movie_codes.pop(user_id, None)
            if pending_code:
                try:
                    await callback.message.edit_text(texts.SUB_CONFIRMED_SENDING_TEXT)
                except Exception:
                    pass
                await _send_movie_by_code(
                    callback.bot, callback.message.chat.id, pending_code
                )
            else:
                try:
                    await callback.message.edit_text(
                        texts.SUB_CONFIRMED_TEXT
                    )
                except Exception:
                    await callback.message.answer(
                        texts.SUB_CONFIRMED_TEXT
                    )
    except Exception as e:
        logging.exception("check_sub callback error: %s", e)
        try:
            await callback.answer(texts.ERROR_ALERT_TEXT, show_alert=True)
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
                texts.SUBSCRIBE_REQUIRED_TEXT,
                reply_markup=markup,
            )
            return

        code = message.text.strip()
        await _send_movie_by_code(message.bot, message.chat.id, code)
    except Exception as e:
        logging.exception("handle_movie_code error: %s", e)
        try:
            await message.answer(texts.ERROR_TEXT)
        except Exception:
            pass
