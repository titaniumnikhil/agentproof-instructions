"""Extract located evidence from a conservative, line-oriented Markdown grammar."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

import yaml
from markdown_it import MarkdownIt
from yaml.nodes import MappingNode

MD = MarkdownIt("commonmark")
SHELL = {"", "sh", "shell", "bash", "console", "zsh", "powershell", "ps1"}


@dataclass(frozen=True)
class Evidence:
    kind: Literal["link", "code", "shell", "rule", "frontmatter", "reset", "section"]
    line: int
    text: str


def events(text: str) -> Iterator[Evidence]:
    lines = text.splitlines()
    offset = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i, s in enumerate(lines[1:201], 1) if s.strip() == "---"), None)
        if end is None:
            yield Evidence("frontmatter", 1, "Missing closing delimiter within 200 lines.")
            return
        try:
            node = yaml.compose("\n".join(lines[1:end]), Loader=yaml.BaseLoader)
            if node is not None and not isinstance(node, MappingNode):
                yield Evidence("frontmatter", 1, "Expected a YAML mapping.")
        except (yaml.YAMLError, RecursionError) as exc:
            mark = getattr(exc, "problem_mark", None)
            yield Evidence("frontmatter", mark.line + 2 if mark else 1, "Invalid YAML header.")
        offset = end + 1
    body = "\n".join(lines[offset:])
    env: dict[str, object] = {}
    for block in MD.parse(body, env):
        if not block.map:
            continue
        start = block.map[0] + offset + 1
        if block.type == "heading_open" and block.tag != "h1":
            yield Evidence(
                "section", start, block.tag + " " + lines[start - 1].lstrip("# ").strip()
            )
        if block.type == "fence" and block.info.strip().lower() in SHELL:
            yield Evidence("reset", start, "")
            for i, value in enumerate(block.content.splitlines(), start + 1):
                yield Evidence("shell", i, value)
        if block.type != "inline":
            continue
        # A multiline comment or code span can hide apparent directives on interior lines.
        if "<!--" in block.content:
            continue
        values = block.content.splitlines()
        rows = [MD.parseInline(s, env)[0].children or [] for s in values]
        inline_codes = [c.content for row in rows for c in row if c.type == "code_inline"]
        block_codes = [c.content for c in block.children or [] if c.type == "code_inline"]
        if inline_codes != block_codes:
            continue
        for i, (value, children) in enumerate(zip(values, rows, strict=True), start):
            for child in children:
                if child.type in {"link_open", "image"}:
                    dest = child.attrGet("href" if child.type == "link_open" else "src")
                    if isinstance(dest, str):
                        yield Evidence("link", i, dest)
                elif child.type == "code_inline":
                    yield Evidence("code", i, child.content)
            if (
                re.search(
                    r"\b(?:must|should|shall)(?: not)? be (?:run|executed|edited|modified|removed|deleted|used)\b",
                    value,
                    re.I,
                )
                or re.search(
                    r"\b(?:is|are) (?:required|mandatory|prohibited|forbidden)\b", value, re.I
                )
                or re.match(
                    r"(?i)^(?:(?:you|agents?)\s+)?(?:if|when|unless|always|never|do not|don't|must|should|shall|avoid|use|run|execute|invoke|edit|modify|change|delete|remove|erase|utilize|commit|install|format|test)\s+",
                    value.strip(),
                )
            ):
                yield Evidence("rule", i, value.strip())
