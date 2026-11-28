# Kino Bot - project rules

## Project
Telegram movie bot. Python 3.12+, aiogram 3, SQLite (aiosqlite).
Run with: python main.py

## Behavior (do not change without asking)
1. /start -> show required channels as URL buttons + "✅ Tasdiqlash" button.
2. ✅ Tasdiqlash -> check every required channel with `get_chat_member`. A user is considered subscribed if their status is **member**, **administrator**, or **creator**, **or** if they have sent a join request for that channel (recorded in `join_requests`).
3. Subscribed user sends a movie code -> bot sends the movie using copy_message from the storage channel.
4. Check subscription on EVERY code request, against the current channel list.
5. Admin only (ADMIN_IDS): add/delete movie, add/delete/list channels, stats.

## Structure
main.py, config.py, db.py, handlers/user.py, handlers/admin.py,
services/subscription.py, .env, .gitignore, requirements.txt

## Rules
- Secrets only in .env (BOT_TOKEN, ADMIN_IDS, STORAGE_CHAT_ID).
  Never hardcode or print them. .env must be in .gitignore.
- One small task per request. Do not add features I did not ask for.
- Read the relevant files before editing. Change only what is needed.
- Wrap every Telegram API call in try/except, log errors, never crash.
- Everything async, no blocking calls.
- User-facing messages in Uzbek (Latin).
- After each task: run a syntax check and tell me how to test in 3 lines.
- Keep answers short. Do not paste full files in chat.
