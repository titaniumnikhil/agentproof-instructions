"""Report contract and validated scan options."""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass, field
from typing import Literal

RULES = {
    "command.module",
    "command.workspace",
    "command.unsupported",
    "command.target",
    "path.missing",
    "path.directory",
    "path.file",
    "path.boundary",
    "command.script",
    "command.manifest",
    "rule.duplicate",
    "rule.opposite",
    "size.lines",
    "input.frontmatter",
    "input.empty",
}


class ScanError(Exception):
    """An incomplete scan, reported through exit code 2."""


@dataclass(frozen=True, order=True)
class Finding:
    file: str
    line: int
    rule: str
    severity: Literal["error", "warning"]
    confidence: Literal["deterministic", "heuristic"]
    message: str
    advice: str
    related_file: str | None = None
    related_line: int | None = None


@dataclass
class Report:
    files: list[str]
    findings: list[Finding] = field(default_factory=list)
    source: dict[str, str] = field(default_factory=dict)

    def json_data(self) -> dict[str, object]:
        data: dict[str, object] = {
            "schema_version": 1,
            "files": self.files,
            "findings": [asdict(item) for item in self.findings],
        }
        if self.source:
            data["source"] = self.source
        return data


@dataclass(frozen=True)
class Options:
    max_lines: int = 250
    ignore: tuple[str, ...] = ()
    exclude_dirs: tuple[str, ...] = ()

    @classmethod
    def parse(cls, data: str) -> Options:
        try:
            table = tomllib.loads(data)
        except (ValueError, RecursionError) as exc:
            raise ScanError("Invalid agentproof.toml syntax.") from exc
        if set(table) - {"max_lines", "ignore", "exclude_dirs"}:
            raise ScanError("Unknown option in agentproof.toml. See the configuration guide.")
        limit = table.get("max_lines", 250)
        if type(limit) is not int or not 1 <= limit <= 100000:
            raise ScanError("max_lines must be an integer from 1 to 100000.")
        values: dict[str, tuple[str, ...]] = {}
        for name in ("ignore", "exclude_dirs"):
            value = table.get(name, [])
            if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
                raise ScanError(f"{name} must be a list of nonempty strings.")
            values[name] = tuple(value)
        if set(values["ignore"]) - RULES:
            raise ScanError("Unknown rule ID in ignore.")
        if any("/" in s or "\\" in s or s in {".", ".."} for s in values["exclude_dirs"]):
            raise ScanError("exclude_dirs accepts directory names only.")
        return cls(limit, values["ignore"], values["exclude_dirs"])
