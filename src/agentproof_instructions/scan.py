"""Validate literal repository facts and collect narrowly matched editorial warnings."""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field, replace
from difflib import get_close_matches
from pathlib import Path
from urllib.parse import unquote

from .audit import ACTIVE_AUDIT, InputAudit
from .commands import Command, commands
from .markdown import Evidence, events
from .model import Finding, Options, Report, ScanError
from .project import ProjectMetadata
from .semantics import Claim, claims, opposing
from .tree import Tree, read_text

PATH = re.compile(r"[\w./@+-]+")


@dataclass
class Checker:
    tree: Tree
    options: Options
    previous: dict[tuple[str, str], tuple[str, int]] = field(default_factory=dict)
    semantic: dict[tuple[str, str, str], dict[Claim, tuple[str, int]]] = field(default_factory=dict)
    sections: list[tuple[int, str]] = field(default_factory=list)
    scripts: dict[str, set[str]] = field(default_factory=dict)
    directory: str | None = "."
    metadata: ProjectMetadata = field(init=False)

    def __post_init__(self) -> None:
        self.metadata = ProjectMetadata(self.tree)

    def command_findings(self, doc: str, item: Evidence, parsed: list[Command]) -> list[Finding]:
        scope = self.directory if item.kind == "shell" else self.tree.scope(doc)
        if scope is None:
            return []
        findings = []
        for command in parsed:
            result = None
            if command.kind == "unsupported":
                findings.append(
                    Finding(
                        doc,
                        item.line,
                        "command.unsupported",
                        "warning",
                        "deterministic",
                        command.target,
                        "Review this command manually.",
                    )
                )
                if item.kind == "shell":
                    self.directory = None
                break
            if command.kind == "directory":
                key, kind = self.tree.locate(scope, command.target)
                result = self.path(doc, item.line, command.target.rstrip("/") + "/", scope)
                if kind != "dir":
                    if result:
                        findings.append(result)
                    if item.kind == "shell":
                        self.directory = None
                    break
                scope = key
                if item.kind == "shell":
                    self.directory = scope
            elif command.kind in {"package", "workspace"}:
                key, kind = self.tree.locate(scope, command.directory)
                if kind != "dir":
                    result = self.path(doc, item.line, command.directory.rstrip("/") + "/", scope)
                elif command.kind == "package":
                    result = self.package(doc, item.line, command.target, key)
                else:
                    findings.extend(self.workspace(doc, item.line, key, command))
            elif command.kind == "module":
                problem = self.metadata.module_problem(scope, command.target)
                if problem:
                    result = Finding(
                        doc,
                        item.line,
                        "command.module",
                        "warning",
                        "heuristic",
                        problem,
                        "Review the module name, package entry point and intended Python environment.",
                    )
            elif command.kind == "script":
                result = self.path(doc, item.line, command.target, scope, script=True)
            elif command.kind == "make":
                result = self.make(doc, item.line, command.target, scope)
            if result:
                findings.append(result)
        return findings

    def workspace(self, doc: str, line: int, scope: str, command: Command) -> list[Finding]:
        selected = self.metadata.select(scope, command.manager, command.selector)
        if selected.problem:
            return [
                Finding(
                    doc,
                    line,
                    "command.unsupported" if selected.uncertain else "command.workspace",
                    "warning" if selected.uncertain else "error",
                    "deterministic",
                    selected.problem,
                    "Review the workspace configuration and selector.",
                    selected.evidence,
                )
            ]
        if not command.target:
            return []
        findings = []
        for manifest in selected.manifests:
            result = self.package_script(doc, line, command.target, manifest)
            if result:
                findings.append(result)
        if command.manager == "pnpm" and len(findings) < len(selected.manifests):
            return [
                replace(
                    f,
                    severity="warning",
                    confidence="heuristic",
                    advice=f.advice + " Filtered runs can skip packages without this script.",
                )
                for f in findings
            ]
        return findings

    def make(self, doc: str, line: int, target: str, scope: str) -> Finding | None:
        key = next(
            (
                posixpath.join(scope, name)
                for name in ("GNUmakefile", "makefile", "Makefile")
                if posixpath.normpath(posixpath.join(scope, name)) in self.tree.kinds
            ),
            None,
        )
        if key is None:
            return Finding(
                doc,
                line,
                "command.manifest",
                "error",
                "deterministic",
                "Make command has no Makefile in its working directory.",
                "Update the command or add its build file.",
            )
        body = self.tree.read(posixpath.normpath(key))
        # Dynamic Make features can introduce targets outside this file.
        dynamic = re.search(r"(?m)^(?:-?include|sinclude|define|ifeq|ifneq|ifdef|ifndef)\b", body)
        if dynamic or any(c in body for c in ("$", "%", "\\")):
            return Finding(
                doc,
                line,
                "command.unsupported",
                "warning",
                "deterministic",
                "Makefile uses dynamic syntax.",
                "Review target availability manually.",
                key,
            )
        targets = {
            t for match in re.finditer(r"(?m)^([\w. /-]+):(?!=)", body) for t in match[1].split()
        }
        if target not in targets:
            return Finding(
                doc,
                line,
                "command.target",
                "error",
                "deterministic",
                f"Target '{target}' is absent from {key}.",
                "Update the target or define it in the Makefile.",
                key,
            )
        return None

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
        wanted = "dir" if target.endswith("/") and not script else "file"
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
        return self.package_script(doc, line, name, manifest)

    def package_script(self, doc: str, line: int, name: str, manifest: str) -> Finding | None:
        if manifest not in self.scripts:
            scripts = self.metadata.package(manifest).get("scripts", {})
            if not isinstance(scripts, dict) or not all(
                isinstance(v, str) for v in scripts.values()
            ):
                raise ScanError(f"Invalid package scripts table: {manifest}")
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
        group += "/" + "/".join(title for _, title in self.sections)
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
        for claim in claims(phrase):
            domain = (
                "run tests"
                if claim.action
                in {
                    "run tests",
                    "run all tests",
                    "run unit tests",
                    "run integration tests",
                    "run end-to-end tests",
                }
                else claim.action
            )
            entries = self.semantic.setdefault((group, claim.context, domain), {})
            other = next(
                (location for previous, location in entries.items() if opposing(previous, claim)),
                None,
            )
            entries.setdefault(claim, (doc, item.line))
            if other is not None:
                return Finding(
                    doc,
                    item.line,
                    "rule.opposite",
                    "warning",
                    "heuristic",
                    "Directives impose incompatible requirements in the same checked context.",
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
        value = item.text.strip()
        if re.fullmatch(r"@[\w.-]+/[\w.-]+", value):
            return None
        if (
            item.kind == "code"
            and PATH.fullmatch(value)
            and (
                "/" in value
                or re.search(r"\.(?:md|toml|json|ya?ml|py|js|ts|sh|txt|tsx|css|rs|go)$", value)
            )
        ):
            if "..." in value.split("/"):
                return None
            result = self.path(doc, item.line, value, scope)
            if result:
                return replace(
                    result,
                    severity="warning",
                    confidence="heuristic",
                    advice=result.advice + " Inline paths may be contextual shorthand.",
                )
        return None


def scan(root: Path, *, revision: str | None = None) -> tuple[Report, Options]:
    if revision is not None:
        from .snapshot import GitSnapshot

        try:
            snapshot = GitSnapshot(root, revision)
            return scan_checkout(root, snapshot.tree())
        except ValueError as exc:
            raise ScanError("Malformed Git snapshot metadata.") from exc
    audit = InputAudit()
    token = ACTIVE_AUDIT.set(audit)
    try:
        report, options = scan_checkout(root)
    finally:
        ACTIVE_AUDIT.reset(token)
    for path, expected in audit.inputs.items():
        if read_text(path) != expected:
            raise ScanError("Scan evidence changed before verification. Retry the scan.")
    return report, options


def scan_checkout(root: Path, snapshot: Tree | None = None) -> tuple[Report, Options]:
    if not root.is_dir():
        raise ScanError("Scan root must be an existing directory.")
    root = root.resolve()
    if snapshot is not None:
        data = snapshot.read("agentproof.toml") if "agentproof.toml" in snapshot.kinds else ""
    else:
        config = root / "agentproof.toml"
        try:
            data = read_text(config)
        except FileNotFoundError:
            data = ""
    options = Options.parse(data)
    tree = snapshot if snapshot is not None else Tree.discover(root, options)
    if snapshot is not None:
        from .snapshot import apply_exclusions

        apply_exclusions(tree, options)
    checker = Checker(tree, options)
    report = Report(tree.docs, source=tree.source)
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
        checker.sections = []
        body = tree.read(doc)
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
            if item.kind == "section":
                level = int(item.text[1])
                checker.sections = [(n, title) for n, title in checker.sections if n < level]
                checker.sections.append((level, item.text[3:].casefold()))
                continue
            if item.kind == "reset":
                checker.directory = tree.scope(doc)
                continue
            if item.kind in {"code", "shell"}:
                inline_path = item.kind == "code" and PATH.fullmatch(item.text)
                parsed = [] if inline_path else commands(item.text)
                if parsed:
                    report.findings.extend(checker.command_findings(doc, item, parsed))
                    continue
            result = checker.check(doc, item)
            if result:
                report.findings.append(result)
    tree.verify(options)
    report.findings = sorted({f for f in report.findings if f.rule not in options.ignore})
    return report, options
