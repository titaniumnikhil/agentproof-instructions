"""Recheck the exact text used as scan evidence before returning a report."""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

from .model import ScanError


@dataclass
class InputAudit:
    inputs: dict[Path, str] = field(default_factory=dict)
    total: int = 0

    def record(self, path: Path, text: str) -> None:
        if path in self.inputs:
            if self.inputs[path] != text:
                raise ScanError("Input changed between reads.")
            return
        self.total += len(text.encode("utf-8"))
        if self.total > 33 * 1024 * 1024:
            raise ScanError("Combined scan evidence exceeds 33 MiB.")
        self.inputs[path] = text


ACTIVE_AUDIT: ContextVar[InputAudit | None] = ContextVar("agentproof_input_audit", default=None)
