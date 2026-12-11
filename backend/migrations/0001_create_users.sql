-- Users table. Timestamps are unix seconds.
-- Columns avoid NULL on purpose: D1 bindings reject Python None.
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL DEFAULT '',
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
  is_verified INTEGER NOT NULL DEFAULT 0,
  verify_token_hash TEXT NOT NULL DEFAULT '',
  verify_expires INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_users_verify_token ON users (verify_token_hash);
