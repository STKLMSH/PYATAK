from datetime import date, timedelta
from dataclasses import dataclass, field


@dataclass
class Result:
    day: date
    won: bool
    attempts: int


@dataclass
class Stats:
    played: int = 0
    won: int = 0
    streak: int = 0
    best_streak: int = 0
    distribution: dict[int, int] = field(default_factory=dict)

def compute(results: list[Result], today: date) -> Stats:
    stats = Stats()
    run = 0
    previous: date | None = None
    for r in sorted(results, key=lambda x: x.day):
        stats.played += 1
        if r.won:
            stats.won += 1
            stats.distribution[r.attempts] = stats.distribution.get(r.attempts, 0) + 1
            run = run + 1 if previous is not None and r.day - previous == timedelta(days=1) and run else 1
        else:
            run = 0
        stats.best_streak = max(stats.best_streak, run)
        previous = r.day
    alive = previous is not None and (today - previous) <= timedelta(days=1)
    stats.streak = run if alive else 0
    return stats

def format_stats(stats: Stats) -> str:
    percent = round(100 * stats.won / stats.played) if stats.played else 0
    lines = [
        f"Игр             {stats.played:>4}",
        f"Победы          {stats.won:>4} ({percent}%)",
        f"Текущая серия   {stats.streak:>4}",
        f"Лучшая серия    {stats.best_streak:>4}",
        "",
        "Попытка        Победы",
    ]
    for attempt in range(1, 7):
        squares = "■" * attempt
        count = stats.distribution.get(attempt, 0)
        lines.append(f"{squares:<6}  {attempt}-я    {count:>6}")
    return "```\n" + "\n".join(lines) + "\n```"
