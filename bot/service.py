from dataclasses import dataclass
from datetime import datetime, date
from secrets import choice

from .game import Game, InvalidGuess, daily_word
from .stats import Result, compute


@dataclass
class Session:
    id: int
    game: Game
    day: str | None

    @classmethod
    def load(cls, row):
        game = Game.from_state(row["answer"], row["mode"], row["state"])
        return cls(row["id"], game, row["day"])


class GameService:
    def __init__(self, storage, words, tz, salt):
        self.storage = storage
        self.words = words
        self.tz = tz
        self.salt = salt

    def now(self):
        return datetime.now(self.tz)

    def start(self, guild, user, mode):
        with self.storage.transaction(write=True) as db:
            now = self.now()
            day = now.date().isoformat() if mode == "daily" else None
            row = db.execute("""
                SELECT * FROM games WHERE guild_id=? AND user_id=? AND mode=?
                AND (day=? OR (mode='practice' AND finished=0))
                ORDER BY id DESC LIMIT 1
            """, (guild, user, mode, day)).fetchone()
            if row:
                return Session.load(row)
            if day:
                saved = db.execute(
                    "SELECT answer FROM games WHERE guild_id=? AND day=? AND mode='daily' ORDER BY id LIMIT 1",
                    (guild, day)).fetchone()
                answer = saved[0] if saved else daily_word(self.words.answers, now.date(), self.salt)
            else:
                answer = choice(self.words.answers)
            cur = db.execute("""
                INSERT INTO games(guild_id,user_id,mode,day,answer,started_at)
                VALUES(?,?,?,?,?,?)
            """, (guild, user, mode, day, answer, now.isoformat()))
            return Session(cur.lastrowid, Game(answer, mode), day)

    def guess(self, guild, user, session_id, word):
        with self.storage.transaction(write=True) as db:
            row = db.execute(
                "SELECT * FROM games WHERE id=? AND guild_id=? AND user_id=?",
                (session_id, guild, user)).fetchone()
            if not row:
                raise InvalidGuess("Партия не найдена")
            session = Session.load(row)
            now = self.now()
            if session.day and session.day != now.date().isoformat():
                raise InvalidGuess("Появилось новое слово")
            game = session.game
            # Если guess вызовет InvalidGuess, до UPDATE дело не дойдёт
            allowed = self.words.allowed
            if game.answer not in allowed:
                allowed = allowed | {game.answer}
            game.guess(word, allowed)
            db.execute("""
                UPDATE games SET state=?, attempts=?, finished=?, won=?, finished_at=?
                WHERE id=?
            """, (game.to_state(), len(game.attempts), game.finished, game.won,
                  now.isoformat() if game.finished else None, session_id))
            return session

    def stats(self, guild, user):
        with self.storage.transaction() as db:
            rows = db.execute("""
                SELECT day,won,attempts FROM games
                WHERE guild_id=? AND user_id=? AND mode='daily' AND finished=1
            """, (guild, user))
            results = [Result(date.fromisoformat(r[0]), bool(r[1]), r[2]) for r in rows]
        return compute(results, self.now().date())


    def share(self, guild, user, thread_id):
        with self.storage.transaction() as db:
            row = db.execute("""
                SELECT g.* FROM games g JOIN game_threads t ON t.game_id=g.id
                WHERE g.guild_id=? AND g.user_id=? AND t.thread_id=? AND g.finished=1
            """, (guild, user, thread_id)).fetchone()
        if row:
            session = Session.load(row)
            return session.game.share_text()
        return None
