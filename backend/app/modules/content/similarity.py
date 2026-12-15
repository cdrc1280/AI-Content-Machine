"""Catches a topic the channel already covered, before any work is spent on it."""

import re

from app.modules.content.meaning import Meaning

COMMON = frozenset(
    """
a an and are as at be been but by can did do does for from had has have how if in into is it its more
most no not of on one or our so than that the their them then there these they this to was were what when
where which who why will with you your ang ng sa na ay mga si ni kung paano bakit story history fact
facts truth secret secrets behind real true about video
""".split()  # noqa: SIM905  readable as text
)
TOO_CLOSE = 0.75
MAYBE_WORDS = 0.5
# Measured on sample pairs: rewordings scored 0.74 to 0.93, but two different Titanic stories also 0.80. So meaning
# alone never refuses a topic; it only picks what the scout looks at.
MAYBE_MEANING = 0.6
NEAREST = 3


class Covered:
    """Everything the channel already covered, to compare new topics with."""

    def __init__(self, topics: list[str]) -> None:
        self._topics = list(topics)
        self._meaning = Meaning(self._topics)

    def add(self, topic: str) -> None:
        self._topics.append(topic)
        self._meaning.add(topic)

    def duplicate(self, topic: str) -> str | None:
        """The earlier topic that shares nearly all meaningful words with this one."""
        scored = [(shared_words(topic, other), other) for other in self._topics]
        score, other = max(scored, default=(0.0, ""))
        return other if score >= TOO_CLOSE else None

    def nearest(self, topic: str) -> list[tuple[float, str]]:
        """The few earlier topics that may be the same, closest first. Whether they are is a judgment."""
        by_words = [shared_words(topic, other) for other in self._topics]
        by_meaning = self._meaning.scores(topic) or [0.0] * len(self._topics)
        close = [
            (max(words, meaning), other)
            for words, meaning, other in zip(by_words, by_meaning, self._topics, strict=True)
            if words >= MAYBE_WORDS or meaning >= MAYBE_MEANING
        ]
        return sorted(close, reverse=True)[:NEAREST]


def shared_words(topic: str, other: str) -> float:
    """The share of the shorter one's meaningful words that the other one has too."""
    mine, theirs = _words(topic), _words(other)
    if mine and mine == theirs:
        return 1.0
    smaller = min(len(mine), len(theirs))
    return len(mine & theirs) / smaller if smaller >= 2 else 0.0


def overlap(topic: str, text: str) -> float:
    """The share of the topic's meaningful words that the text contains."""
    mine = _words(topic)
    return len(mine & _words(text)) / len(mine) if mine else 0.0


def _words(text: str) -> frozenset[str]:
    found = re.findall(r"[^\W_]+", text.lower())
    return frozenset(_stem(w) for w in found if w not in COMMON and len(w) > 1)


def _stem(word: str) -> str:
    if word.endswith(("us", "ss", "is")):
        return word
    for ending in ("es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[: -len(ending)]
    return word
