"""Parse a deliberately bounded shell grammar without executing it."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Command:
    kind: Literal["directory", "package", "workspace", "module", "script", "make", "unsupported"]
    target: str
    directory: str = "."
    manager: str = ""
    selector: str = ""


DIRECTORY_FLAGS = {"npm": {"--prefix"}, "pnpm": {"--dir", "-C"}, "yarn": {"--cwd"}}
SELECTOR_FLAGS = {"npm": {"--workspace", "-w"}, "pnpm": {"--filter", "-F"}, "yarn": {"workspace"}}


def normalize_options(args: list[str], flags: set[str]) -> list[str]:
    normalized: list[str] = []
    for arg in args:
        flag, sep, value = arg.partition("=")
        if sep and flag in flags:
            normalized.extend((flag, value))
        else:
            normalized.append(arg)
    return normalized


@dataclass
class PackageOptions:
    directory: str = "."
    directory_seen: bool = False
    chosen: list[str] = field(default_factory=list)

    def consume(self, manager: str, args: list[str], *, allow_directory: bool) -> list[str]:
        while args:
            flag = args[0]
            if manager == "npm" and flag in {"--workspaces", "-ws"}:
                self.chosen.append("--workspaces")
                args = args[1:]
                continue
            is_directory = allow_directory and flag in DIRECTORY_FLAGS[manager]
            is_selector = flag in SELECTOR_FLAGS[manager]
            if not (is_directory or is_selector):
                break
            if len(args) < 2 or not args[1] or args[1].startswith("-"):
                raise ValueError("Expected a literal package option value.")
            value, args = args[1], args[2:]
            if is_directory and not self.directory_seen:
                self.directory, self.directory_seen = value, True
            elif is_selector and (manager == "npm" or not self.chosen):
                self.chosen.append(value)
            else:
                raise ValueError("Repeated package directory or workspace options.")
        return args


def package_command(manager: str, args: list[str]) -> list[Command]:
    options = PackageOptions()
    try:
        args = options.consume(
            manager,
            normalize_options(args, DIRECTORY_FLAGS[manager] | SELECTOR_FLAGS[manager]),
            allow_directory=True,
        )
        return package_run(manager, args, options)
    except ValueError as exc:
        return [Command("unsupported", str(exc))]


def package_run(manager: str, args: list[str], options: PackageOptions) -> list[Command]:
    directory, chosen = options.directory, options.chosen
    if manager == "pnpm" and chosen and args:
        if args[0] == "exec" and len(args) > 1 and not args[1].startswith("-"):
            return [Command("workspace", "", directory, manager, chosen[0])]
        if args[0] in {"test", "build", "lint", "typecheck"}:
            return [Command("workspace", args[0], directory, manager, chosen[0])]
    if len(args) < 2 or args[0] != "run" or args[1].startswith("-"):
        if "run" in args or chosen:
            return [Command("unsupported", "Package options require manual review.")]
        return []
    script, rest = args[1], args[2:]
    if manager == "pnpm" and script.startswith("/") and script.endswith("/"):
        return [
            Command("unsupported", "Regular-expression script selectors require manual review.")
        ]
    if manager == "npm":
        rest = options.consume(manager, rest, allow_directory=False)
    if manager != "pnpm" and rest and rest[0] != "--":
        return [Command("unsupported", "Package run options require manual review.")]
    if chosen:
        if "--workspaces" in chosen:
            if len(set(chosen)) != 1:
                return [
                    Command(
                        "unsupported",
                        "Combined all-workspace and named selectors require manual review.",
                    )
                ]
            return [Command("workspace", script, directory, manager, "--workspaces")]
        return [
            Command("workspace", script, directory, manager, selector)
            for selector in dict.fromkeys(chosen)
        ]
    return [Command("package", script, directory)]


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
            result.extend(package_command(head, args))
        elif head in {"python", "python3"} and args and args[0] == "-m":
            if len(args) >= 2 and all(part.isidentifier() for part in args[1].split(".")):
                result.append(Command("module", args[1]))
            else:
                result.append(Command("unsupported", "Expected a dotted Python module name."))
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
