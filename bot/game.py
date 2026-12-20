from __future__ import annotations
from dataclasses import dataclass, field
from collections.abc import Set

from enum import StrEnum
from collections import Counter
from datetime import date
import hashlib


class Mark(StrEnum):
    HIT = "hit"
    NEAR = "near"
    MISS = "miss"

    @property
    def square(self) -> str:
        return { Mark.HIT: "🟩", Mark.NEAR: "🟨", Mark.MISS: "⬛"}[self]

def score(guess: str, answer: str) -> list[Mark]:
    if len(guess) != len(answer):
        raise ValueError("Длины слов не совпадают")
    marks = [Mark.MISS] * len(guess)
    stock:Counter[str] = Counter()
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            marks[i] = Mark.HIT
        else:
            stock[a] += 1
    for i, g in enumerate(guess):
        if marks[i] is Mark.MISS and stock[g] > 0:
            marks[i] = Mark.NEAR
            stock[g] -= 1
    return marks

def normalize(word: str) -> str:
    return word.strip().lower().replace("ё", "е")

def daily_word(answers: list[str], day: date, salt: str = "pyat-bukv") -> str:
    digest = hashlib.sha256(f"{salt}:{day.isoformat()}".encode()).digest()
    return answers[int.from_bytes(digest[:8], "big") % len(answers)]


WORD_LENGTH = 5
MAX_ATTEMPTS = 6


class InvalidGuess(ValueError):
    pass


@dataclass
class Attempt:
    word: str
    marks: list[Mark]


@dataclass
class Game:
    answer: str
    mode: str = "practice"
    # У каждой новой партии свой пустой список
    attempts: list[Attempt] = field(default_factory=list)
    max_attempts: int = MAX_ATTEMPTS

    @property
    def won(self) -> bool:
        return bool(self.attempts) and self.attempts[-1].word == self.answer

    @property
    def finished(self) -> bool:
        return self.won or len(self.attempts) >= self.max_attempts

    def to_state(self) -> str:
        return ",".join(a.word for a in self.attempts)

    def keyboard(self) -> dict[str, Mark]:
        """Для каждой буквы сохраняем самую точную подсказку"""
        priority = {Mark.MISS: 0, Mark.NEAR: 1, Mark.HIT: 2}
        best = {}
        for attempt in self.attempts:
            for letter, mark in zip(attempt.word, attempt.marks):
                if letter not in best or priority[mark] > priority[best[letter]]:
                    best[letter] = mark
        return best

    def guess(self, raw: str, allowed: Set[str]) -> Attempt:
        if self.finished:
            raise InvalidGuess("Партия уже окончена")
        word = normalize(raw)
        if len(word) != WORD_LENGTH or not word.isalpha():
            raise InvalidGuess(f"Требуется слово из {WORD_LENGTH} букв")
        if not all("а" <= ch <= "я" for ch in word):
            raise InvalidGuess("Можно использовать только русские буквы")
        if word not in allowed:
            raise InvalidGuess(f"**{word}** нет в словаре")
        if any(a.word == word for a in self.attempts):
            raise InvalidGuess("Это слово уже было")
        attempt = Attempt(word, score(word, self.answer))
        self.attempts.append(attempt)
        return attempt
    
    def share_text(self) -> str:
        if not self.finished:
            raise InvalidGuess("Не удалось поделиться")
        target = "слово дня" if self.mode == "daily" else "слово"
        result = f"не отгадал {target}"
        if self.won and len(self.attempts) == 1:
            result = f"отгадал {target} с первой попытки!"
        elif self.won:
            count = len(self.attempts)
            unit = "попытки" if count <= 4 else "попыток"
            result = f"отгадал {target} за {count} {unit}"
        rows = ["".join(mark.square for mark in a.marks) for a in self.attempts]
        return "\n".join([result, *rows])

    @classmethod
    def from_state(cls, answer: str, mode: str, state: str) -> Game:
        game = cls(answer, mode)
        for word in filter(None, state.split(",")):
            game.attempts.append(Attempt(word, score(word, answer)))
        return game
