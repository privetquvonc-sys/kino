import aiosqlite
import asyncio
import logging

DB_PATH = 'kino_bot.db'


async def init_db():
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

        # Migration: ensure invite_link column exists in channels
        try:
            async with db.execute("PRAGMA table_info(channels)") as cursor:
                columns = [row[1] for row in await cursor.fetchall()]
                if "invite_link" not in columns:
                    await db.execute("ALTER TABLE channels ADD COLUMN invite_link TEXT")
                    await db.commit()
        except Exception as e:
            logging.exception("Failed to migrate channels table: %s", e)

        # Ensure active channels are configured in db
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

        # Migration: ensure movies table schema has code as PRIMARY KEY and message_id
        try:
            async with db.execute("PRAGMA table_info(movies)") as cursor:
                columns = [row[1] for row in await cursor.fetchall()]
                # If movies table was created with old schema (has file_id or id)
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
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO join_requests (user_id, chat_id) VALUES (?, ?)",
            (user_id, chat_id),
        )
        await db.commit()


async def remove_join_request(user_id: int, chat_id: int) -> None:
    """Remove a join request record when user is declined, kicked, or left."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM join_requests WHERE user_id = ? AND chat_id = ?",
            (user_id, chat_id),
        )
        await db.commit()


async def has_join_request(user_id: int, chat_id: int) -> bool:
    """Return True if a join request exists for the given user and chat."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM join_requests WHERE user_id = ? AND chat_id = ?",
            (user_id, chat_id),
        ) as cursor:
            row = await cursor.fetchone()
            return row is not None


async def add_channel(chat_id: int, invite_link: str) -> None:
    """Insert or replace a channel with its invite link."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO channels (chat_id, invite_link)
            VALUES (?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET invite_link = excluded.invite_link
            """,
            (chat_id, invite_link),
        )
        await db.commit()


async def update_channel_link(chat_id: int, invite_link: str) -> None:
    """Update invite link for an existing channel."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE channels SET invite_link = ? WHERE chat_id = ?",
            (invite_link, chat_id),
        )
        await db.commit()


async def list_channels() -> list[tuple[int, str | None]]:
    """Return a list of tuples (chat_id, invite_link) for all channels."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT chat_id, invite_link FROM channels") as cursor:
            return await cursor.fetchall()


async def add_movie(code: str, message_id: int | str) -> None:
    """Insert or replace a movie by its code and message_id."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO movies (code, message_id)
            VALUES (?, ?)
            ON CONFLICT(code) DO UPDATE SET message_id = excluded.message_id
            """,
            (str(code).strip(), int(message_id)),
        )
        await db.commit()


async def get_movie(code: str) -> dict | None:
    """Get movie by code, returning dict with code and message_id or None."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT code, message_id FROM movies WHERE code = ?",
            (str(code).strip(),),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return {"code": row[0], "message_id": row[1], "file_id": row[1]}
            return None


async def list_movies(limit: int = 50) -> list[dict]:
    """Return list of movies as dicts (code, message_id)."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT code, message_id FROM movies ORDER BY rowid DESC LIMIT ?",
            (limit,),
        ) as cursor:
            rows = await cursor.fetchall()
            return [{"code": r[0], "message_id": r[1]} for r in rows]


async def update_movie_code(old_code: str, new_code: str) -> bool:
    """Update movie code."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "UPDATE movies SET code = ? WHERE code = ?",
            (str(new_code).strip(), str(old_code).strip()),
        )
        await db.commit()
        return cursor.rowcount > 0


async def delete_channel(chat_id: int) -> bool:
    """Delete a channel by chat_id."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "DELETE FROM channels WHERE chat_id = ?",
            (chat_id,),
        )
        await db.commit()
        return cursor.rowcount > 0


async def delete_movie(code: str) -> bool:
    """Delete a movie by code. Returns True if deleted, False otherwise."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "DELETE FROM movies WHERE code = ?",
            (str(code).strip(),),
        )
        await db.commit()
        return cursor.rowcount > 0


async def add_admin(telegram_id: int) -> None:
    """Add or promote user as admin in users table."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO users (telegram_id, is_admin)
            VALUES (?, 1)
            ON CONFLICT(telegram_id) DO UPDATE SET is_admin = 1
            """,
            (telegram_id,),
        )
        await db.commit()


async def remove_admin(telegram_id: int) -> bool:
    """Demote admin by telegram_id."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "UPDATE users SET is_admin = 0 WHERE telegram_id = ?",
            (telegram_id,),
        )
        await db.commit()
        return cursor.rowcount > 0


async def list_admins() -> list[int]:
    """Get list of all admin telegram IDs from users table."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT telegram_id FROM users WHERE is_admin = 1") as cursor:
            rows = await cursor.fetchall()
            return [r[0] for r in rows]


async def is_db_admin(telegram_id: int) -> bool:
    """Check if telegram_id has admin rights in users table."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM users WHERE telegram_id = ? AND is_admin = 1",
            (telegram_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row is not None


# Optionally run init on import for development
if __name__ == '__main__':
    asyncio.run(init_db())
