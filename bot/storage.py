from contextlib import contextmanager, closing
from pathlib import Path
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    mode        TEXT    NOT NULL CHECK (mode IN('daily', 'practice')),
    day         TEXT,
    answer      TEXT    NOT NULL,
    state       TEXT    NOT NULL DEFAULT '',
    finished    INTEGER NOT NULL DEFAULT 0,
    won         INTEGER NOT NULL DEFAULT 0,
    attempts    INTEGER NOT NULL DEFAULT 0,
    started_at  TEXT    NOT NULL,
    finished_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS games_daily ON games (guild_id, user_id, day) WHERE mode = 'daily';
CREATE INDEX IF NOT EXISTS games_user ON games (guild_id, user_id, mode, finished);
CREATE TABLE IF NOT EXISTS game_threads (
    game_id INTEGER PRIMARY KEY REFERENCES games(id),
    thread_id INTEGER UNIQUE NOT NULL,
    board_id INTEGER
);
"""


class Storage:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(SCHEMA)

    @contextmanager
    def transaction(self, write=False):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db

    def top(self, guild):
        with self.transaction() as db:
            return db.execute("""
                SELECT user_id, SUM(won) AS wins, COUNT(*) AS played,
                       AVG(CASE WHEN won THEN attempts END) AS average
                FROM games WHERE guild_id=? AND mode='daily' AND finished=1
                GROUP BY user_id HAVING SUM(won)>0
                ORDER BY wins DESC, average ASC, user_id LIMIT 10
            """, (guild,)).fetchall()

    def binding(self, game_id):
        with self.transaction() as db:
            return db.execute("SELECT * FROM game_threads WHERE game_id=?", (game_id,)).fetchone()

    def bind(self, game_id, thread_id, board_id):
        with self.transaction(write=True) as db:
            db.execute("""
                INSERT INTO game_threads(game_id,thread_id,board_id) VALUES(?,?,?)
                ON CONFLICT(game_id) DO UPDATE SET
                    thread_id=excluded.thread_id, board_id=excluded.board_id
            """, (game_id, thread_id, board_id))

    def active_thread(self, guild, user, thread_id):
        with self.transaction() as db:
            return db.execute("""
                SELECT t.* FROM game_threads t JOIN games g ON g.id=t.game_id
                WHERE t.thread_id=? AND g.guild_id=? AND g.user_id=? AND g.finished=0
            """, (thread_id, guild, user)).fetchone()
