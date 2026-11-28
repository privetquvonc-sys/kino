import logging
from aiogram import Bot
import db

ALLOWED_STATUSES = {"member", "administrator", "creator"}
NOT_SUBSCRIBED_STATUSES = {"left", "kicked"}


async def check_subscription(bot: Bot, user_id: int) -> list[dict]:
    """
    Checks user subscription for all required channels in db.
    Returns a list of channels (dict with 'chat_id' and 'invite_link')
    that the user is NOT subscribed to.
    """
    not_subscribed = []
    try:
        channels = await db.list_channels()
    except Exception as e:
        logging.exception("Error fetching channels from database: %s", e)
        return not_subscribed

    for channel in channels:
        # channel is tuple (chat_id, invite_link) or dict-like
        if isinstance(channel, (list, tuple)):
            chat_id, invite_link = channel[0], channel[1]
        elif isinstance(channel, dict):
            chat_id, invite_link = channel.get("chat_id"), channel.get("invite_link")
        else:
            chat_id, invite_link = getattr(channel, "chat_id", None), getattr(channel, "invite_link", None)

        channel_dict = {"chat_id": chat_id, "invite_link": invite_link}

        try:
            # 1. Check pending join request in DB
            has_request = await db.has_join_request(user_id, chat_id)
            if has_request:
                continue

            # 2. Check chat member status via Telegram API
            member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)

            if member.status in ALLOWED_STATUSES:
                continue

            # If not subscribed and no pending request
            not_subscribed.append(channel_dict)
        except Exception as e:
            # Check if pending join request exists even if API call failed
            try:
                if await db.has_join_request(user_id, chat_id):
                    continue
            except Exception:
                pass
            logging.exception(
                "Error checking subscription for user %s in channel %s: %s",
                user_id,
                chat_id,
                e,
            )
            # On error, treat as not subscribed
            not_subscribed.append(channel_dict)


    return not_subscribed

