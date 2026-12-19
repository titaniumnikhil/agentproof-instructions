"""Parse a deliberately bounded shell grammar without executing it."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Command:
    kind: Literal["directory", "package", "script", "make", "unsupported"]
    target: str
    directory: str = "."


def commands(value: str) -> list[Command]:
    """Only literal words and && chains have defined semantics."""
    value = value.strip().removeprefix("$ ")
    if not value or value.startswith("#"):
        return []
    if not re.match(
        r"(?i)^(?:npm|pnpm|yarn|cd|pushd|popd|set-location|python3?|node|sh|bash|make)(?:\s|$)|^\./",
        value,
    ):
        return []
    try:
        lexer = shlex.shlex(value, posix=True, punctuation_chars=";&|<>()")
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:
        return [Command("unsupported", "Unclosed shell quote.")]
    if not words:
        return []
    if any(c in value for c in ("$", chr(96), "\\", "\n")):
        return [Command("unsupported", "Shell expansion or escaping requires manual review.")]
    if any(w and all(c in ";&|<>()" for c in w) and w != "&&" for w in words):
        return [Command("unsupported", "Shell operators require manual review.")]
    parts: list[list[str]] = [[]]
    for word in words:
        if word == "&&":
            parts.append([])
        else:
            parts[-1].append(word)
    if any(not p for p in parts):
        return [Command("unsupported", "Incomplete command chain.")]
    result = []
    for part in parts:
        head, *args = part
        if head == "cd":
            result.append(
                Command("directory", args[0])
                if len(args) == 1
                else Command("unsupported", "Use a literal directory with cd.")
            )
        elif head.casefold() in {"pushd", "popd", "set-location"}:
            result.append(Command("unsupported", "Directory stack syntax requires manual review."))
        elif head in {"npm", "pnpm", "yarn"}:
            directory = "."
            flags = {"npm": {"--prefix"}, "pnpm": {"--dir", "-C"}, "yarn": {"--cwd"}}
            if len(args) >= 2 and args[0] in flags[head]:
                directory, args = args[1], args[2:]
            if len(args) >= 2 and args[0] == "run" and not args[1].startswith("-"):
                if len(args) > 2 and args[2] != "--":
                    result.append(
                        Command("unsupported", "Package run options require manual review.")
                    )
                else:
                    result.append(Command("package", args[1], directory))
            elif "run" in args:
                result.append(Command("unsupported", "Package options require manual review."))
        elif head in {"python", "python3", "node", "sh", "bash"}:
            if args and not args[0].startswith("-"):
                result.append(Command("script", args[0]))
        elif head.startswith("./"):
            result.append(Command("script", head))
        elif head == "make":
            if args and all(not a.startswith("-") and "=" not in a for a in args):
                result.extend(Command("make", a) for a in args)
            else:
                result.append(Command("unsupported", "Use explicit literal Make targets."))
    return result
