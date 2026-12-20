import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bot.game import InvalidGuess
from bot.words import Dictionary
from bot.storage import Storage
from bot.service import GameService


class Fixture:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite3"
        self.words = Dictionary(["кабан"], Dictionary.load().allowed)
        self.service = GameService(Storage(self.path), self.words, timezone.utc, "test")
        self.now = datetime(2026, 3, 5, 23, 59, tzinfo=timezone.utc)
        self.service.now = lambda: self.now
        self.id = self.service.start(1, 2, "daily").id

    def guess(self, word):
        return self.service.guess(1, 2, self.id, word)


class ServiceTests(Fixture, unittest.TestCase):
    def test_restart(self):
        self.guess("банан")
        fresh = GameService(Storage(self.path), self.words, timezone.utc, "test")
        fresh.now = self.service.now
        self.assertEqual(fresh.start(1, 2, "daily").game.to_state(), "банан")

    def test_access(self):
        for guild, user in [(1, 3), (2, 2)]:
            with self.assertRaises(InvalidGuess):
                self.service.guess(guild, user, self.id, "банан")

    def test_midnight(self):
        self.now += timedelta(minutes=1)
        with self.assertRaises(InvalidGuess):
            self.guess("кабан")
        self.assertNotEqual(self.id, self.service.start(1, 2, "daily").id)

    def test_race(self):
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(self.guess, ["банан", "маска"]))
        self.assertEqual(len(self.guess("кабан").game.attempts), 3)

    def test_double_start(self):
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(lambda _: self.service.start(1, 8, "practice"), range(2))
        self.assertEqual(a.id, b.id)

    def test_sixth(self):
        for word in "банан маска лодка лампа кошка".split():
            self.guess(word)
        self.assertTrue(self.guess("кабан").game.won)
        self.assertEqual(self.service.storage.top(1)[0]["average"], 6)
        self.assertFalse(self.service.storage.top(2))
        self.assertEqual(self.service.start(1, 2, "daily").id, self.id)

    def test_practice(self):
        sid = self.service.start(1, 2, "practice").id
        self.service.guess(1, 2, sid, "кабан")
        self.assertNotEqual(self.service.start(1, 2, "practice").id, sid)
        self.assertEqual(self.service.stats(1, 2).played, 0)

    def test_streak(self):
        for _ in range(2):
            self.id = self.service.start(1, 2, "daily").id
            self.guess("кабан")
            self.now += timedelta(days=1)
        self.assertEqual(self.service.stats(1, 2).streak, 2)
        self.now += timedelta(days=1)
        self.assertEqual(self.service.stats(1, 2).streak, 0)
