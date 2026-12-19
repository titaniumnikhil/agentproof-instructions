"""Normalize a small, explicit English directive grammar for review warnings."""

from __future__ import annotations

import re

PREFIX = re.compile(
    r"^(?:(?:you |agents? )?(?:must|should|shall)( not)? |"
    r"(do not|don't|never|avoid) |(always) )?(.*)$"
)
ALIASES = {
    "execute": "run",
    "invoke": "run",
    "modify": "edit",
    "change": "edit",
    "delete": "remove",
    "erase": "remove",
    "utilize": "use",
    "editing": "edit",
    "modifying": "edit",
    "running": "run",
    "executing": "run",
    "using": "use",
    "deleting": "remove",
    "removing": "remove",
    "committing": "commit",
}
ACTIONS = {"run", "edit", "remove", "use", "commit", "install", "format", "test"}


def directive(text: str) -> tuple[str, bool] | None:
    phrase = " ".join(text.casefold().replace("’", "'").split()).strip(".! ")
    # Conditions and alternatives need richer scope reasoning.
    if re.search(r"\b(if|unless|when|except|until|before|after|only|or|but|instead)\b", phrase):
        return None
    match = PREFIX.fullmatch(phrase)
    if not match:
        return None
    negative = bool(match[1] or match[2])
    action = match[4].replace("unit test suite", "unit tests")
    action = action.replace("the test suite", "tests").replace("test suite", "tests")
    words = action.split()
    if not words:
        return None
    verb = ALIASES.get(words[0], words[0])
    if verb not in ACTIONS or len(words) < 2 or any(c in action for c in ",;:?!"):
        return None
    # Normalize inline code delimiters around literal objects.
    obj = " ".join(words[1:]).replace(chr(96), "")
    return f"{verb} {obj}", negative
