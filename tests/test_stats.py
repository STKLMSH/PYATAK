import unittest
from datetime import date, timedelta

from bot.stats import Result, Stats, compute


class StatsTests(unittest.TestCase):
    def test_loss_on_sixth_is_not_a_win(self):
        day = date(2026, 12, 20)
        results = [Result(day - timedelta(days=i), i != 0, n)
                   for i, n in enumerate([6, 3, 3, 6, 1])]
        s = compute(results, day)
        self.assertEqual((s.played, s.won, s.streak, s.best_streak), (5, 4, 0, 4))
        self.assertEqual(s.distribution, {1: 1, 3: 2, 6: 1})

    def test_text_stats(self):
        from bot.stats import format_stats
        for s in (Stats(), Stats(played=12, won=12, distribution={4: 12})):
            rows = format_stats(s).splitlines()[-7:-1]
            self.assertEqual(len(rows), 6)
            for i, row in enumerate(rows, 1):
                self.assertEqual(row.split(), ["■" * i, f"{i}-я", str(s.distribution.get(i, 0))])
