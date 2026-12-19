"""Validate literal repository facts and collect narrowly matched editorial warnings."""

from __future__ import annotations

import json
import posixpath
import re
from dataclasses import dataclass, field
from difflib import get_close_matches
from pathlib import Path
from urllib.parse import unquote

from .markdown import Evidence, events
from .model import Finding, Options, Report, ScanError
from .tree import Tree, read_text

PATH = re.compile(r"[\w./@+-]+")
NAME = r"[A-Za-z0-9_@.-][A-Za-z0-9_:@./-]*"
PACKAGE = re.compile(rf"(?:npm|pnpm|yarn) run ({NAME})(?:\s+--\s+[\w .-]+)?")
SCRIPT = re.compile(r"(?:python3?|bash|sh|node)\s+([\w./-]+\.(?:py|sh|js|mjs|cjs))(?:\s+[\w .-]+)?")
OPPOSE = re.compile(r"(always|never|do not|must not|must) (.+)")


@dataclass
class Checker:
    tree: Tree
    options: Options
    previous: dict[tuple[str, str], tuple[str, int]] = field(default_factory=dict)
    polarity: dict[tuple[str, str, bool], tuple[str, int]] = field(default_factory=dict)
    scripts: dict[str, set[str]] = field(default_factory=dict)

    def path(
        self, doc: str, line: int, raw: str, base: str, *, script: bool = False
    ) -> Finding | None:
        target = raw
        key, kind = self.tree.locate(base, target)
        if kind == "blocked":
            return Finding(
                doc,
                line,
                "path.boundary",
                "warning",
                "deterministic",
                "Target is outside the checked inventory.",
                "Review the reference or use an included repository path.",
            )
        wanted = "dir" if target.endswith("/") else "file"
        if kind == "missing":
            return Finding(
                doc,
                line,
                "path.missing",
                "error",
                "deterministic",
                f"Missing target: {target}",
                self.tree.suggest(key, wanted, base),
            )
        if (wanted == "dir" or script) and kind != wanted:
            return Finding(
                doc,
                line,
                "path." + ("directory" if wanted == "dir" else "file"),
                "error",
                "deterministic",
                f"Expected a {wanted}: {target}",
                "Point to a target of the expected kind.",
            )
        return None

    def package(self, doc: str, line: int, name: str, scope: str) -> Finding | None:
        manifest = self.tree.manifest(scope)
        if manifest is None:
            return Finding(
                doc,
                line,
                "command.manifest",
                "error",
                "deterministic",
                "Package command has no enclosing package.json.",
                "Update the command or its project location.",
            )
        if manifest not in self.scripts:
            try:
                obj = json.loads(read_text(self.tree.root / manifest))
                scripts = obj.get("scripts", {}) if isinstance(obj, dict) else None
                if not isinstance(scripts, dict) or not all(
                    isinstance(v, str) for v in scripts.values()
                ):
                    raise ValueError
            except (ValueError, RecursionError) as exc:
                raise ScanError(f"Invalid package manifest or scripts table: {manifest}") from exc
            self.scripts[manifest] = set(scripts)
        if name not in self.scripts[manifest]:
            candidates = get_close_matches(name, sorted(self.scripts[manifest]), n=1)
            advice = (
                f"Check whether '{candidates[0]}' is intended."
                if candidates
                else "Update the script name or define it."
            )
            return Finding(
                doc,
                line,
                "command.script",
                "error",
                "deterministic",
                f"Script '{name}' is absent from {manifest}.",
                advice,
                manifest,
            )
        return None

    def rule(self, doc: str, item: Evidence) -> Finding | None:
        # Scoped Cursor/Copilot files may apply to disjoint globs. Compare only within each.
        group = (
            self.tree.scope(doc)
            if Path(doc).name in {"AGENTS.md", "CLAUDE.md", "GEMINI.md"}
            else f"file:{doc}"
        )
        phrase = " ".join(item.text.casefold().split()).rstrip(".!")
        prior = self.previous.setdefault((group, phrase), (doc, item.line))
        if prior != (doc, item.line):
            return Finding(
                doc,
                item.line,
                "rule.duplicate",
                "warning",
                "heuristic",
                "Repeated directive.",
                "Review both locations before consolidating.",
                *prior,
            )
        match = OPPOSE.fullmatch(phrase)
        if match:
            negative = match[1] in {"never", "do not", "must not"}
            other = self.polarity.get((group, match[2], not negative))
            self.polarity[group, match[2], negative] = (doc, item.line)
            if other:
                return Finding(
                    doc,
                    item.line,
                    "rule.opposite",
                    "warning",
                    "heuristic",
                    "Opposite directives share the same wording.",
                    "Compare their conditions and clarify which applies.",
                    *other,
                )
        return None

    def check(self, doc: str, item: Evidence) -> Finding | None:
        scope = self.tree.scope(doc)
        if item.kind == "frontmatter":
            return Finding(
                doc,
                item.line,
                "input.frontmatter",
                "error",
                "deterministic",
                item.text,
                "Correct the front matter and scan again.",
            )
        if item.kind == "rule":
            return self.rule(doc, item)
        if item.kind == "link":
            raw = item.text.split("#")[0].split("?")[0]
            if not raw or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", raw) or raw.startswith("//"):
                return None
            return self.path(doc, item.line, unquote(raw), posixpath.dirname(doc) or ".")
        value = item.text.strip().removeprefix("$ ").strip()
        if match := PACKAGE.fullmatch(value):
            return self.package(doc, item.line, match[1], scope)
        if match := SCRIPT.fullmatch(value):
            return self.path(doc, item.line, match[1], scope, script=True)
        if item.kind == "shell" and re.fullmatch(r"\./[\w./-]+", value):
            return self.path(doc, item.line, value, scope, script=True)
        if (
            item.kind == "code"
            and PATH.fullmatch(value)
            and (
                "/" in value
                or re.search(r"\.(?:md|toml|json|ya?ml|py|js|ts|sh|txt|tsx|css|rs|go)$", value)
            )
        ):
            return self.path(doc, item.line, value, scope)
        return None


def scan(root: Path) -> tuple[Report, Options]:
    if not root.is_dir():
        raise ScanError("Scan root must be an existing directory.")
    root = root.resolve()
    config = root / "agentproof.toml"
    try:
        data = read_text(config)
    except FileNotFoundError:
        data = ""
    options = Options.parse(data)
    tree = Tree.discover(root, options)
    checker = Checker(tree, options)
    report = Report(tree.docs)
    if not tree.docs:
        report.findings.append(
            Finding(
                ".",
                1,
                "input.empty",
                "warning",
                "deterministic",
                "No supported instruction files found.",
                "Check the scan root.",
            )
        )
    total_bytes = 0
    for doc in tree.docs:
        body = read_text(root / doc)
        total_bytes += len(body.encode())
        if total_bytes > 16 * 1024 * 1024:
            raise ScanError("Combined instruction size exceeds 16 MiB. Narrow the scan.")
        count = len(body.splitlines())
        if count > options.max_lines:
            report.findings.append(
                Finding(
                    doc,
                    options.max_lines + 1,
                    "size.lines",
                    "warning",
                    "heuristic",
                    f"{count} lines exceed the configured threshold of {options.max_lines}.",
                    "Consider splitting guidance by scope.",
                )
            )
        for item in events(body):
            result = checker.check(doc, item)
            if result:
                report.findings.append(result)
    report.findings = sorted({f for f in report.findings if f.rule not in options.ignore})
    return report, options
