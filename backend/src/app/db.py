"""Data access. One repository, two executors: Cloudflare D1 in production, SQLite in tests."""
import sqlite3
import time


class D1Executor:
    """Runs SQL against a D1 binding (env.DB) from inside a Python Worker."""

    def __init__(self, binding):
        self.binding = binding

    async def fetch_one(self, sql: str, params: list):
        row = await self.binding.prepare(sql).bind(*params).first()
        if row is None or not hasattr(row, "to_py"):
            return None
        return row.to_py()

    async def execute(self, sql: str, params: list) -> None:
        await self.binding.prepare(sql).bind(*params).run()


class SqliteExecutor:
    """Same interface backed by sqlite3, used by the test-suite."""

    def __init__(self, path: str = ":memory:"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def apply_schema(self, sql: str) -> None:
        self.conn.executescript(sql)

    async def fetch_one(self, sql: str, params: list):
        row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    async def execute(self, sql: str, params: list) -> None:
        self.conn.execute(sql, params)
        self.conn.commit()


class EmailTaken(Exception):
    pass


class UserRepo:
    def __init__(self, executor):
        self.ex = executor

    async def get_by_email(self, email: str):
        return await self.ex.fetch_one("SELECT * FROM users WHERE email = ?", [email])

    async def get_by_id(self, user_id: int):
        return await self.ex.fetch_one("SELECT * FROM users WHERE id = ?", [user_id])

    async def get_by_verify_hash(self, token_hash: str):
        return await self.ex.fetch_one(
            "SELECT * FROM users WHERE verify_token_hash = ? AND verify_token_hash != ''",
            [token_hash],
        )

    async def create(self, email: str, display_name: str, password_hash: str, role: str,
                     verify_hash: str, verify_expires: int) -> None:
        try:
            await self.ex.execute(
                "INSERT INTO users (email, display_name, password_hash, role, is_verified, "
                "verify_token_hash, verify_expires, created_at) VALUES (?, ?, ?, ?, 0, ?, ?, ?)",
                [email, display_name, password_hash, role, verify_hash, verify_expires,
                 int(time.time())],
            )
        except Exception as exc:  # sqlite3.IntegrityError or a D1 JS error
            if "UNIQUE" in str(exc).upper():
                raise EmailTaken() from exc
            raise

    async def set_verification(self, user_id: int, verify_hash: str, verify_expires: int) -> None:
        await self.ex.execute(
            "UPDATE users SET verify_token_hash = ?, verify_expires = ? WHERE id = ?",
            [verify_hash, verify_expires, user_id],
        )

    async def mark_verified(self, user_id: int) -> None:
        await self.ex.execute(
            "UPDATE users SET is_verified = 1, verify_token_hash = '', verify_expires = 0 "
            "WHERE id = ?",
            [user_id],
        )
