import unittest
from bot.game import Game, InvalidGuess, Mark, normalize, score
from bot.words import Dictionary


class GameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game("кабан")
        self.allowed = Dictionary.load().allowed

    def test_duplicates(self):
        self.assertEqual(score("банан", "кабан"),
                         [Mark.NEAR, Mark.HIT, Mark.MISS, Mark.HIT, Mark.HIT])

    def test_normalize(self):
        self.assertEqual(normalize("  БЕРЁГ  "), "берег")

    def test_invalid(self):
        for word in ("кот", "12345", "apple", "абвгд"):
            with self.subTest(word=word), self.assertRaises(InvalidGuess):
                self.game.guess(word, self.allowed)
            self.assertEqual(self.game.attempts, [])

    def test_repeat(self):
        self.game.guess("банан", self.allowed)
        with self.assertRaises(InvalidGuess):
            self.game.guess(" БАНАН ", self.allowed)
        self.assertEqual(self.game.to_state(), "банан")

    def test_keyboard(self):
        self.game.guess("банан", self.allowed)
        self.game.guess("сосна", self.allowed)
        self.assertEqual(self.game.keyboard()["н"], Mark.HIT)

    def test_independent(self):
        self.game.guess("банан", self.allowed)
        self.assertEqual(Game("маска").attempts, [])

    def test_restore(self):
        self.game.guess("банан", self.allowed)
        self.game.guess("кабан", self.allowed)
        restored = Game.from_state("кабан", "practice", self.game.to_state())
        self.assertEqual(restored, self.game)
        self.assertTrue(restored.won)

    def test_win(self):
        self.game.guess("кабан", self.allowed)
        self.assertTrue(self.game.finished)
        with self.assertRaises(InvalidGuess):
            self.game.guess("маска", self.allowed)
        self.assertNotIn("кабан", self.game.share_text())

    def test_loss(self):
        for word in "кукла лампа лодка кошка сосна стена".split():
            self.game.guess(word, self.allowed)
        self.assertTrue(self.game.finished)
        self.assertFalse(self.game.won)
        with self.assertRaises(InvalidGuess):
            self.game.guess("кабан", self.allowed)


if __name__ == "__main__":
    unittest.main()
