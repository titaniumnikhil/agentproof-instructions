"""Bounded inventory of a stationary checkout. All public paths use forward slashes."""

from __future__ import annotations

import os
import posixpath
import stat
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from difflib import get_close_matches
from pathlib import Path, PurePosixPath

from .audit import ACTIVE_AUDIT
from .filesystem import guarded_entries, guarded_path
from .model import Options, ScanError

SKIP = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".tox",
    ".nox",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    "dist",
    "build",
}
MAX_BYTES = 512 * 1024
MAX_ENTRIES = 100_000


def fingerprint(info: os.stat_result) -> tuple[int, ...]:
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
        info.st_nlink,
        getattr(info, "st_file_attributes", 0),
    )


def is_link(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def read_text(path: Path) -> str:
    for parent in path.parents:
        if is_link(parent.lstat()):
            raise ScanError("Input parent became a filesystem link.")
    info = path.lstat()
    if is_link(info) or not stat.S_ISREG(info.st_mode):
        raise ScanError(f"Expected a regular, unlinked file: {path.name}")
    if info.st_size <= MAX_BYTES:
        with guarded_path(path) as descriptor:
            if not isinstance(descriptor, int):
                raise ScanError("Expected a file descriptor.")
            text = decode_input(path, info, descriptor)
            audit = ACTIVE_AUDIT.get()
            if audit is not None:
                audit.record(path, text)
            return text
    raise ScanError(f"Input exceeds {MAX_BYTES} bytes: {path.name}")


def decode_input(path: Path, info: os.stat_result, descriptor: int) -> str:
    with os.fdopen(os.dup(descriptor), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode) or (
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
        ) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns):
            raise ScanError("Input changed while being opened.")
        data = stream.read(MAX_BYTES + 1)
        after = os.fstat(stream.fileno())
        if (opened.st_size, opened.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ScanError("Input changed while being read.")
    if len(data) <= MAX_BYTES:
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ScanError(f"Expected UTF-8 text: {path.name}") from exc
    raise ScanError(f"Input exceeds {MAX_BYTES} bytes: {path.name}")


def instruction(name: str) -> bool:
    p = PurePosixPath(name)
    return (
        p.name in {"AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules"}
        or (p.parent.parts[-2:] == (".cursor", "rules") and p.suffix in {".md", ".mdc"})
        or name == ".github/copilot-instructions.md"
        or (name.startswith(".github/instructions/") and name.endswith(".instructions.md"))
    )


@dataclass
class Tree:
    root: Path
    kinds: dict[str, str] = field(default_factory=lambda: {".": "dir"})
    docs: list[str] = field(default_factory=list)
    names: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    siblings: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    fingerprints: dict[str, tuple[int, ...]] = field(default_factory=dict)
    reader: Callable[[str], str] | None = None
    source: dict[str, str] = field(default_factory=dict)

    def read(self, key: str) -> str:
        if self.reader is not None:
            return self.reader(key)
        return read_text(self.root / key)

    @classmethod
    def discover(cls, root: Path, options: Options) -> Tree:
        tree = cls(root)
        tree.fingerprints["."] = fingerprint(root.lstat())
        stack = [root]
        excluded = SKIP.union(options.exclude_dirs)
        while stack:
            directory = stack.pop()
            if is_link(directory.lstat()):
                raise ScanError("Directory became a filesystem link during discovery.")
            with guarded_entries(directory) as entries:
                for item in entries:
                    path = directory / item.name
                    key = path.relative_to(root).as_posix()
                    info = item.stat(follow_symlinks=False)
                    kind = "blocked"
                    if not is_link(info):
                        if stat.S_ISDIR(info.st_mode):
                            if item.name not in excluded:
                                stack.append(path)
                                kind = "dir"
                        elif stat.S_ISREG(info.st_mode):
                            kind = "file"
                    tree.kinds[key] = kind
                    if kind == "file" or kind == "dir":
                        tree.fingerprints[key] = fingerprint(info)
                        tree.names[item.name].append(key)
                        tree.siblings[posixpath.dirname(key)].append(key)
                    if instruction(key) and kind != "dir":
                        if kind == "blocked":
                            raise ScanError(f"Instruction file is linked or inaccessible: {key}")
                        tree.docs.append(key)
                    if len(tree.kinds) > MAX_ENTRIES or len(tree.docs) > 1000:
                        raise ScanError("Inventory limit reached. Narrow the scan directory.")
        for key in tree.fingerprints:
            if tree.kinds[key] == "dir":
                tree.fingerprints[key] = fingerprint((root / key).lstat())
        tree.docs.sort()
        return tree

    def verify(self, options: Options) -> None:
        if self.reader is not None:
            return
        fresh = Tree.discover(self.root, options)
        if fresh.kinds != self.kinds or fresh.fingerprints != self.fingerprints:
            raise ScanError("Checkout changed during scanning. Retry from a stable checkout.")

    def locate(self, base: str, target: str) -> tuple[str, str]:
        key = posixpath.normpath(posixpath.join(base, target))
        if key.startswith(("/", "../")) or key == ".." or ":" in key or "\\" in key:
            return key, "blocked"
        if any(self.kinds.get(p.as_posix()) == "blocked" for p in PurePosixPath(key).parents):
            return key, "blocked"
        return key, self.kinds.get(key, "missing")

    def suggest(self, key: str, wanted: str, base: str) -> str:
        p = PurePosixPath(key)
        exact = self.names.get(p.name, [])
        if len(exact) == 1 and self.kinds[exact[0]] == wanted:
            return f"Check whether {posixpath.relpath(exact[0], base)} is the intended target."
        siblings = self.siblings.get(posixpath.dirname(key), [])
        if not exact and len(siblings) <= 200 and len(p.name) <= 128:
            cousins = [posixpath.basename(k) for k in siblings if self.kinds[k] == wanted]
            matches = get_close_matches(p.name, sorted(cousins), n=2, cutoff=0.72)
            if len(matches) == 1:
                match = (p.parent / matches[0]).as_posix()
                return f"Check whether {posixpath.relpath(match, base)} is the intended target."
        return "Update the reference or restore its target."

    def scope(self, doc: str) -> str:
        parts = PurePosixPath(doc).parts
        if parts[:-1][-2:] == (".cursor", "rules"):
            return "/".join(parts[:-3]) or "."
        if doc == ".github/copilot-instructions.md" or doc.startswith(".github/instructions/"):
            return "."
        return posixpath.dirname(doc) or "."

    def manifest(self, scope: str) -> str | None:
        for base in (PurePosixPath(scope), *PurePosixPath(scope).parents):
            key = (base / "package.json").as_posix()
            if key in self.kinds:
                if self.kinds[key] != "file":
                    raise ScanError(f"Expected an unlinked package manifest: {key}")
                return key
        return None
