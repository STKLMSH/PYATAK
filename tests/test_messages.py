import unittest
from bot.bot import heading
from bot.game import Game, InvalidGuess
from bot.render import KEYS
from bot.service import Session


class MessageTests(unittest.TestCase):
    def test_four_equal_rows(self):
        self.assertEqual([len(row) for row in KEYS], [8] * 4)
        self.assertEqual("".join(KEYS), "".join(chr(i) for i in range(ord("а"), ord("я")+1)))

    def test_heading(self):
        for mode, title in [("daily", "Слово дня"), ("practice", "Тренировка")]:
            game = Game.from_state("кабан", mode, "банан,маска")
            self.assertEqual(heading(Session(1, game, None)), f"**{title} | Попытка 3/6**")
            with self.assertRaises(InvalidGuess):
                game.share_text()

    def test_inflection(self):
        words = ["банан", "маска", "лампа", "сосна", "слово", "котел"]
        for n, unit in enumerate(["попытку", "попытки", "попытки", "попытки", "попыток", "попыток"], 1):
            state = ",".join(words[:n-1] + ["кабан"])
            game = Game.from_state("кабан", "daily", state)
            self.assertEqual(game.share_text().splitlines()[0], "отгадал слово дня с первой попытки!" if n == 1 else f"отгадал слово дня за {n} {unit}")
        for mode, target in [("daily", "слово дня"), ("practice", "слово")]:
            game = Game.from_state("кабан", mode, ",".join(words))
            self.assertEqual(game.share_text().splitlines()[0], "не отгадал " + target)
