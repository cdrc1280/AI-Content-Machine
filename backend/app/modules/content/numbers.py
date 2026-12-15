"""Finds numbers that appear in a text but not in the checked script. A wrong number is the easiest false claim."""

import re

WORDS = {
    word: str(n)
    for n, group in enumerate(
        [
            "zero", "one isa isang", "two dalawa dalawang", "three tatlo tatlong", "four apat", "five lima limang",
            "six anim", "seven pito pitong", "eight walo walong", "nine siyam", "ten sampu sampung", "eleven",
            "twelve",
        ]
    )
    for word in group.split()
}  # fmt: skip


def foreign_numbers(text: str, checked: str) -> list[str]:
    return sorted(_numbers(text, spelled=False) - _numbers(checked, spelled=True))


def _numbers(text: str, *, spelled: bool) -> set[str]:
    digits = {re.sub(r"[,.](?=\d{3}\b)", "", n) for n in re.findall(r"\d+(?:[.,]\d+)*", text)}
    if not spelled:
        return digits
    return digits | {WORDS[w] for w in re.findall(r"\w+", text.lower()) if w in WORDS}
