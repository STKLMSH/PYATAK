from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

@dataclass(frozen=True)
class Dictionary:
    answers: list[str]
    allowed: frozenset[str]

    @classmethod
    def load(cls, folder: Path = DATA) -> Dictionary:
        read = lambda name: [w.strip() for w in (folder / name).read_text(encoding="utf-8").split() if w.strip()]
        answers = read("answers.txt")
        allowed = frozenset(read("allowed.txt")) | frozenset(answers)
        if not answers:
            raise ValueError("Список загадываемых слов пуст")
        return cls(answers, allowed)