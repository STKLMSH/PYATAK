"""Необязательная пересборка словаря из OpenCorpora"""
import re
from pathlib import Path
import pymorphy3
from bot.game import normalize

data = Path(__file__).resolve().parent / "data"
bad = {"Name", "Surn", "Patr", "Geox", "Orgn", "Trad", "Abbr", "Erro", "Vulg", "Obsc"}
words = set()
for word, tag, *_ in pymorphy3.MorphAnalyzer().dictionary.iter_known_words():
    word = normalize(word)
    if "NOUN" in tag and "nomn" in tag and not bad.intersection(tag.grammemes):
        if ("sing" in tag or "Pltm" in tag) and re.fullmatch("[а-я]{5}", word):
            words.add(word)
(data / "allowed.txt").write_text("\n".join(sorted(words)) + "\n", encoding="utf-8")
print(len(words))
