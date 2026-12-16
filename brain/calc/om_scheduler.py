"""MemOS-style working-memory monitor (scheduler), re-implemented from its description.

Each item in the monitor has sorting_score, keywords_score and recording_count.
importance = 0.9 * sorting + min(kw * 0.05, 5) * 0.05 + min(count * 0.05, 2) * 0.05
(the 0.05 weight is applied twice, as MemOS writes it).

One run (`step`):
- keywords_score of every item (monitor and retrieved) = sum over the run's goal keywords of the
  item text's count of that keyword;
- the retrieved list in order gives sorting_score = N - idx; an item already in the monitor gets
  recording_count += 1, a new one starts at 1;
- of the monitor items not retrieved this run, the top KEEP_UNRETRIEVED by importance stay, with
  scores reset to (0, 0, 1); the rest are dropped;
- the monitor is truncated to CAPACITY by importance.
Ties in importance are broken by item id. "Active" = in the monitor.

Goal keywords are Kiwi nouns (NNG, NNP) of the goal words; the tokenizer is passed in.
Pure functions: no IO, no clock, no global state.
"""

from typing import Callable, Iterable, Mapping, NamedTuple, Sequence

CAPACITY = 30
KEEP_UNRETRIEVED = 3
NOUN_TAGS = ("NNG", "NNP")

ACTIVE = "active"
LATENT = "latent"


class Entry(NamedTuple):
    sorting: float
    keywords: float
    count: int


def importance(e: Entry) -> float:
    return (0.9 * e.sorting
            + min(e.keywords * 0.05, 5) * 0.05
            + min(e.count * 0.05, 2) * 0.05)


def goal_keywords(goal_words: Iterable[str],
                  tokenize: Callable[[str], Iterable[tuple[str, str]]]) -> list[str]:
    """Distinct nouns (in order) of the goal words. `tokenize(text)` yields (form, tag)."""
    out: list[str] = []
    for word in goal_words:
        for form, tag in tokenize(word):
            if tag in NOUN_TAGS and form not in out:
                out.append(form)
    return out


def keyword_score(text: str, keywords: Iterable[str]) -> int:
    return sum(text.count(k) for k in keywords)


def _ranked(monitor: Mapping[str, Entry]) -> list[str]:
    return sorted(monitor, key=lambda i: (-importance(monitor[i]), i))


def step(monitor: Mapping[str, Entry], retrieved: Sequence[str], keywords: Sequence[str],
         texts: Mapping[str, str], capacity: int = CAPACITY,
         keep: int = KEEP_UNRETRIEVED) -> dict[str, Entry]:
    """One run of the monitor. Returns the new monitor; the input is not changed."""
    order = list(dict.fromkeys(retrieved))
    n = len(order)
    hit = set(order)
    new: dict[str, Entry] = {}
    for idx, item in enumerate(order):
        old = monitor.get(item)
        count = old.count + 1 if old is not None else 1
        new[item] = Entry(float(n - idx), float(keyword_score(texts[item], keywords)), count)
    rest = {i: Entry(e.sorting, float(keyword_score(texts[i], keywords)), e.count)
            for i, e in monitor.items() if i not in hit}
    for item in _ranked(rest)[:keep]:
        new[item] = Entry(0.0, 0.0, 1)
    return {i: new[i] for i in _ranked(new)[:capacity]}


def run(runs: Sequence[tuple[Sequence[str], Sequence[str]]], texts: Mapping[str, str],
        capacity: int = CAPACITY, keep: int = KEEP_UNRETRIEVED) -> dict[str, Entry]:
    """Apply `step` for each (retrieved, keywords) pair, from an empty monitor."""
    monitor: dict[str, Entry] = {}
    for retrieved, keywords in runs:
        monitor = step(monitor, retrieved, keywords, texts, capacity, keep)
    return monitor


def states(monitor: Mapping[str, Entry], items: Iterable[str]) -> dict[str, str]:
    return {i: ACTIVE if i in monitor else LATENT for i in items}
