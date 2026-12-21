"""Normalize a small, explicit English directive grammar for review warnings."""

from __future__ import annotations

import re
from dataclasses import dataclass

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


@dataclass(frozen=True)
class Claim:
    action: str
    negative: bool
    context: str = ""
    choice: str = ""


def claims(text: str) -> list[Claim]:
    """Parse supported obligations, shared conditions and exclusive tool choices."""
    phrase = " ".join(text.casefold().replace("’", "'").split()).strip(".! ")
    phrase = phrase.replace(chr(96), "")
    context = ""
    leading = re.fullmatch(r"(if|when|unless) (.+?), (.+)", phrase)
    trailing = re.fullmatch(r"(.+?) (if|when|unless|before|after) (.+)", phrase)
    if leading:
        relation, condition, phrase = leading.groups()
        context = ("if" if relation == "when" else relation) + " " + condition
    elif trailing:
        phrase, relation, condition = trailing.groups()
        context = ("if" if relation == "when" else relation) + " " + condition
    if re.search(r"\b(if|unless|when|except|until|before|after|or|but|instead)\b", phrase):
        return []
    # Explicit exclusivity avoids assuming that two tools cannot coexist.
    choice = re.fullmatch(
        r"(?:you must |must |always )?use only (npm|pnpm|yarn|pip|uv|poetry)"
        r"(?: for (.+))?",
        phrase,
    )
    if choice:
        return [
            Claim("exclusive tool for " + (choice[2] or "this project"), False, context, choice[1])
        ]
    modal_passive = re.fullmatch(
        r"(.+?) (?:must|should|shall)( not)? be (run|executed|edited|modified|removed|deleted|used)",
        phrase,
    )
    if modal_passive:
        subject, negated, verb = modal_passive.groups()
        verb = {
            "executed": "run",
            "edited": "edit",
            "modified": "edit",
            "removed": "remove",
            "deleted": "remove",
            "used": "use",
        }.get(verb, verb)
        phrase = ("never " if negated else "always ") + verb + " " + subject
    passive = re.fullmatch(r"(.+?) (?:is|are) (required|mandatory|prohibited|forbidden)", phrase)
    if passive:
        noun, status = passive.groups()
        noun = re.sub(r"^(?:the )?execution of ", "run ", noun)
        noun = re.sub(r"^(?:running|executing) ", "run ", noun)
        noun = re.sub(r"^(?:editing|modifying) ", "edit ", noun)
        if noun in {"tests", "testing", "the test suite"}:
            noun = "run tests"
        elif noun in {"unit tests", "integration tests", "end-to-end tests"}:
            noun = "run " + noun
        phrase = ("never " if status in {"prohibited", "forbidden"} else "always ") + noun
    # A conjunctive obligation entails each supported action.
    parts = re.split(r"\s+and\s+", phrase)
    if len(parts) > 4:
        return []
    result: list[Claim] = []
    for part in parts:
        meaning = directive(part)
        if meaning is None:
            return []
        action, negative = meaning
        if (
            result
            and result[0].negative
            and not negative
            and not re.match(r"(?:always|you must|must|should|shall) ", part)
        ):
            return []
        result.append(Claim(action, negative, context))
    return result


def opposing(first: Claim, second: Claim) -> bool:
    if first.context != second.context:
        return False
    if first.choice or second.choice:
        return (
            bool(first.choice and second.choice)
            and first.action == second.action
            and first.choice != second.choice
        )
    if first.negative == second.negative:
        return False
    negative, positive = (first, second) if first.negative else (second, first)
    if negative.action == positive.action:
        return True
    # A prohibition on all tests also covers individual test categories.
    categories = {"run unit tests", "run integration tests", "run end-to-end tests"}
    return (
        negative.action in {"run tests", "run all tests"}
        and positive.action in categories | {"run all tests"}
    ) or (positive.action == "run all tests" and negative.action in categories)
