import os
import re
import asyncio
import logging
import aiosqlite
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DB_PATH = "kino_bot.db"

_pg_pool = None


def is_postgres() -> bool:
    if not DATABASE_URL:
        return False
    try:
        import asyncpg
        return True
    except ImportError:
        logging.warning("DATABASE_URL berilgan lekin asyncpg o'rnatilmagan. SQLite dan foydalaniladi.")
        return False


async def get_pg_pool():
    global _pg_pool
    if _pg_pool is None:
        import asyncpg
        url = DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        _pg_pool = await asyncpg.create_pool(dsn=url)
    return _pg_pool


async def _execute(sql: str, *params):
    """Execute SQL statement (INSERT, UPDATE, DELETE)."""
    if is_postgres():
        pool = await get_pg_pool()
        count = 0
        def repl(match):
            nonlocal count
            count += 1
            return f"${count}"
        pg_sql = re.sub(r"\?", repl, sql)
        async with pool.acquire() as conn:
            return await conn.execute(pg_sql, *params)
    else:
        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute(sql, params)
            await db.commit()
            return cursor


async def _fetchrow(sql: str, *params):
    """Fetch single row as tuple-like or dict."""
    if is_postgres():
        pool = await get_pg_pool()
        count = 0
        def repl(match):
            nonlocal count
            count += 1
            return f"${count}"
        pg_sql = re.sub(r"\?", repl, sql)
        async with pool.acquire() as conn:
            return await conn.fetchrow(pg_sql, *params)
    else:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(sql, params) as cursor:
                return await cursor.fetchone()


async def _fetchall(sql: str, *params):
    """Fetch all rows."""
    if is_postgres():
        pool = await get_pg_pool()
        count = 0
        def repl(match):
            nonlocal count
            count += 1
            return f"${count}"
        pg_sql = re.sub(r"\?", repl, sql)
        async with pool.acquire() as conn:
            return await conn.fetch(pg_sql, *params)
    else:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(sql, params) as cursor:
                return await cursor.fetchall()


async def init_db():
    if is_postgres():
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                telegram_id BIGINT UNIQUE NOT NULL,
                is_admin INT DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS movies (
                code TEXT PRIMARY KEY,
                message_id BIGINT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS channels (
                id SERIAL PRIMARY KEY,
                chat_id BIGINT UNIQUE NOT NULL,
                invite_link TEXT
            );
            CREATE TABLE IF NOT EXISTS join_requests (
                user_id BIGINT NOT NULL,
                chat_id BIGINT NOT NULL,
                PRIMARY KEY (user_id, chat_id)
            );
            """)

            default_channels = [
                (-1006032728612, 'https://t.me/+jUkya1-4-R85NzA6'),
                (-1005888369891, 'https://t.me/+5888369891_invite'),
            ]
            for ch_id, inv_link in default_channels:
                await conn.execute(
                    """
                    INSERT INTO channels (chat_id, invite_link)
                    VALUES ($1, $2)
                    ON CONFLICT(chat_id) DO UPDATE SET invite_link = COALESCE(channels.invite_link, EXCLUDED.invite_link)
                    """,
                    ch_id, inv_link,
                )
    else:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                is_admin INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS movies (
                code TEXT PRIMARY KEY,
                message_id INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER UNIQUE NOT NULL,
                invite_link TEXT
            );
            CREATE TABLE IF NOT EXISTS join_requests (
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, chat_id)
            );
            ''')
            await db.commit()

            try:
                async with db.execute("PRAGMA table_info(channels)") as cursor:
                    columns = [row[1] for row in await cursor.fetchall()]
                    if "invite_link" not in columns:
                        await db.execute("ALTER TABLE channels ADD COLUMN invite_link TEXT")
                        await db.commit()
            except Exception as e:
                logging.exception("Failed to migrate channels table: %s", e)

            try:
                default_channels = [
                    (-1006032728612, 'https://t.me/+jUkya1-4-R85NzA6'),
                    (-1005888369891, 'https://t.me/+5888369891_invite'),
                ]
                for ch_id, inv_link in default_channels:
                    await db.execute(
                        """
                        INSERT INTO channels (chat_id, invite_link)
                        VALUES (?, ?)
                        ON CONFLICT(chat_id) DO UPDATE SET invite_link = COALESCE(channels.invite_link, excluded.invite_link)
                        """,
                        (ch_id, inv_link),
                    )
                await db.commit()
            except Exception as e:
                logging.exception("Failed to configure default channels: %s", e)

            try:
                async with db.execute("PRAGMA table_info(movies)") as cursor:
                    columns = [row[1] for row in await cursor.fetchall()]
                    if "file_id" in columns or "id" in columns:
                        await db.executescript('''
                        CREATE TABLE IF NOT EXISTS movies_new (
                            code TEXT PRIMARY KEY,
                            message_id INTEGER NOT NULL
                        );
                        INSERT OR IGNORE INTO movies_new (code, message_id)
                        SELECT code, COALESCE(message_id, CAST(file_id AS INTEGER))
                        FROM movies;
                        DROP TABLE movies;
                        ALTER TABLE movies_new RENAME TO movies;
                        ''')
                        await db.commit()
            except Exception as e:
                logging.exception("Failed to migrate movies table: %s", e)


async def save_join_request(user_id: int, chat_id: int) -> None:
    """Insert or replace a join request record."""
    await _execute(
        """
        INSERT INTO join_requests (user_id, chat_id)
        VALUES (?, ?)
        ON CONFLICT(user_id, chat_id) DO NOTHING
        """,
        int(user_id), int(chat_id),
    )


async def remove_join_request(user_id: int, chat_id: int) -> None:
    """Remove a join request record when user is declined, kicked, or left."""
    await _execute("DELETE FROM join_requests WHERE user_id = ? AND chat_id = ?", int(user_id), int(chat_id))


async def list_join_requests() -> list[tuple[int, int]]:
    """Return all pending join requests (user_id, chat_id)."""
    rows = await _fetchall("SELECT user_id, chat_id FROM join_requests")
    return [(r[0], r[1]) for r in rows]


async def has_join_request(user_id: int, chat_id: int) -> bool:
    """Return True if a join request exists for the given user and chat."""
    row = await _fetchrow("SELECT 1 FROM join_requests WHERE user_id = ? AND chat_id = ?", int(user_id), int(chat_id))
    return row is not None


async def add_channel(chat_id: int, invite_link: str) -> None:
    """Insert or replace a channel with its invite link."""
    await _execute(
        """
        INSERT INTO channels (chat_id, invite_link)
        VALUES (?, ?)
        ON CONFLICT(chat_id) DO UPDATE SET invite_link = excluded.invite_link
        """,
        int(chat_id), str(invite_link),
    )


async def update_channel_link(chat_id: int, invite_link: str) -> None:
    """Update invite link for an existing channel."""
    await _execute("UPDATE channels SET invite_link = ? WHERE chat_id = ?", str(invite_link), int(chat_id))


async def list_channels() -> list[tuple[int, str | None]]:
    """Return a list of tuples (chat_id, invite_link) for all channels."""
    rows = await _fetchall("SELECT chat_id, invite_link FROM channels")
    return [(r[0], r[1]) for r in rows]


async def delete_channel(chat_id: int) -> bool:
    """Delete a channel by chat_id."""
    res = await _execute("DELETE FROM channels WHERE chat_id = ?", int(chat_id))
    if DATABASE_URL:
        return "DELETE 0" not in str(res)
    return getattr(res, "rowcount", 0) > 0


async def add_movie(code: str, message_id: int | str) -> None:
    """Insert or replace a movie by its code and message_id."""
    await _execute(
        """
        INSERT INTO movies (code, message_id)
        VALUES (?, ?)
        ON CONFLICT(code) DO UPDATE SET message_id = excluded.message_id
        """,
        str(code).strip(), int(message_id),
    )


async def get_movie(code: str) -> dict | None:
    """Get movie by code, returning dict with code and message_id or None."""
    row = await _fetchrow("SELECT code, message_id FROM movies WHERE code = ?", str(code).strip())
    if row:
        return {"code": row[0], "message_id": row[1], "file_id": row[1]}
    return None


async def list_movies(limit: int = 50) -> list[dict]:
    """Return list of movies as dicts (code, message_id)."""
    rows = await _fetchall("SELECT code, message_id FROM movies LIMIT ?", int(limit))
    return [{"code": r[0], "message_id": r[1]} for r in rows]


async def update_movie_code(old_code: str, new_code: str) -> bool:
    """Update movie code."""
    res = await _execute(
        "UPDATE movies SET code = ? WHERE code = ?",
        str(new_code).strip(), str(old_code).strip(),
    )
    if DATABASE_URL:
        return "UPDATE 0" not in str(res)
    return getattr(res, "rowcount", 0) > 0


async def delete_movie(code: str) -> bool:
    """Delete a movie by code. Returns True if deleted, False otherwise."""
    res = await _execute("DELETE FROM movies WHERE code = ?", str(code).strip())
    if DATABASE_URL:
        return "DELETE 0" not in str(res)
    return getattr(res, "rowcount", 0) > 0


async def add_user(telegram_id: int) -> None:
    """Ensure a user exists in users table without changing admin status."""
    await _execute(
        """
        INSERT INTO users (telegram_id, is_admin)
        VALUES (?, 0)
        ON CONFLICT(telegram_id) DO NOTHING
        """,
        int(telegram_id),
    )


async def get_all_users() -> list[int]:
    """Return list of all user telegram IDs from users table."""
    rows = await _fetchall("SELECT telegram_id FROM users")
    return [r[0] for r in rows]


async def add_admin(telegram_id: int) -> None:
    """Add or promote user as admin in users table."""
    await _execute(
        """
        INSERT INTO users (telegram_id, is_admin)
        VALUES (?, 1)
        ON CONFLICT(telegram_id) DO UPDATE SET is_admin = 1
        """,
        int(telegram_id),
    )


async def remove_admin(telegram_id: int) -> bool:
    """Demote admin by telegram_id."""
    res = await _execute("UPDATE users SET is_admin = 0 WHERE telegram_id = ?", int(telegram_id))
    if DATABASE_URL:
        return "UPDATE 0" not in str(res)
    return getattr(res, "rowcount", 0) > 0


async def list_admins() -> list[int]:
    """Get list of all admin telegram IDs from users table."""
    rows = await _fetchall("SELECT telegram_id FROM users WHERE is_admin = 1")
    return [r[0] for r in rows]


async def is_db_admin(telegram_id: int) -> bool:
    """Check if telegram_id has admin rights in users table."""
    row = await _fetchrow("SELECT 1 FROM users WHERE telegram_id = ? AND is_admin = 1", int(telegram_id))
    return row is not None


if __name__ == '__main__':
    asyncio.run(init_db())
