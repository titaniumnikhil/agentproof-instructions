"""Scan a verified Git object graph without reading or checking out its files."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import threading
from collections import defaultdict
from pathlib import Path, PurePosixPath

from .model import Options, ScanError
from .tree import MAX_BYTES, MAX_ENTRIES, SKIP, Tree, instruction

MAX_LISTING = 32 * 1024 * 1024


class GitSnapshot:
    def __init__(self, root: Path, revision: str):
        executable = shutil.which("git")
        if executable is None:
            raise ScanError("Git is required for --revision.")
        if not root.is_dir() or not revision or revision.startswith("-") or len(revision) > 1024:
            raise ScanError("Expected an existing repository directory and a commit revision.")
        self.root = root.resolve()
        self.executable = executable
        self.env = {
            key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")
        }
        self.env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_NO_LAZY_FETCH="1",
            GIT_TERMINAL_PROMPT="0",
            GIT_OPTIONAL_LOCKS="0",
        )
        version = re.search(rb"git version (\d+)\.(\d+)", self.run(["version"], 256))
        if version is None or (int(version[1]), int(version[2])) < (2, 45):
            raise ScanError("Snapshot mode requires Git 2.45 or newer.")
        self.commit = (
            self.run(["rev-parse", "--verify", "--end-of-options", revision + "^{commit}"], 256)
            .decode("ascii")
            .strip()
        )
        if not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", self.commit):
            raise ScanError("Git did not resolve the revision to a commit object.")
        commit = self.object("commit", self.commit, MAX_BYTES)
        first = commit.split(b"\n", 1)[0]
        if not first.startswith(b"tree "):
            raise ScanError("Git commit has no root tree.")
        self.root_tree = first[5:].decode("ascii")
        self.blobs: dict[str, str] = {}
        self.cache: dict[str, str] = {}
        self.total = 0

    def run(self, args: list[str], limit: int) -> bytes:
        try:
            process = subprocess.Popen(
                [
                    self.executable,
                    "--no-pager",
                    "-C",
                    str(self.root),
                    "-c",
                    "core.fsmonitor=false",
                    "-c",
                    "core.hooksPath=" + os.devnull,
                    *args,
                ],
                env=self.env,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise ScanError("Could not start Git snapshot reader.") from exc
        timer = threading.Timer(30, process.kill)
        timer.daemon = True
        data = bytearray()
        try:
            timer.start()
            assert process.stdout is not None
            with process.stdout:
                while chunk := process.stdout.read(min(65536, limit + 1 - len(data))):
                    data.extend(chunk)
                    if len(data) > limit:
                        raise ScanError("Git snapshot input exceeds its size limit.")
            if process.wait() != 0:
                raise ScanError(
                    "Git snapshot could not be read. Check the revision and local objects."
                )
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
            process.wait()
        return bytes(data)

    def verify_object(self, kind: str, oid: str, data: bytes) -> None:
        algorithm = "sha1" if len(oid) == 40 else "sha256"
        digest = hashlib.new(
            algorithm, kind.encode() + b" " + str(len(data)).encode() + b"\0" + data
        )
        if digest.hexdigest() != oid:
            raise ScanError("Git object content does not match its object ID.")

    def object(self, kind: str, oid: str, limit: int) -> bytes:
        data = self.run(["cat-file", kind, oid], limit)
        self.verify_object(kind, oid, data)
        return data

    def read(self, key: str) -> str:
        if key not in self.blobs:
            raise ScanError(f"Expected an unlinked snapshot file: {key}")
        if key not in self.cache:
            data = self.object("blob", self.blobs[key], MAX_BYTES)
            self.total += len(data)
            if self.total > 33 * 1024 * 1024:
                raise ScanError("Combined snapshot evidence exceeds 33 MiB.")
            try:
                self.cache[key] = data.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise ScanError(f"Expected UTF-8 snapshot input: {key}") from exc
        return self.cache[key]

    def tree(self) -> Tree:
        listing = self.run(["ls-tree", "-r", "-t", "-z", "--full-tree", self.commit], MAX_LISTING)
        tree = Tree(
            self.root,
            reader=self.read,
            source={"type": "git-commit", "commit": self.commit, "tree": self.root_tree},
        )
        raw_trees: dict[str, bytearray] = defaultdict(bytearray)
        tree_ids = {".": self.root_tree}
        for record in listing.split(b"\0"):
            if not record:
                continue
            header, raw_path = record.split(b"\t", 1)
            mode, kind, oid = header.split()
            try:
                key = raw_path.decode("utf-8")
                object_id = oid.decode("ascii")
            except UnicodeDecodeError as exc:
                raise ScanError("Snapshot paths must use UTF-8.") from exc
            path = PurePosixPath(key)
            if (
                len(raw_path) > 4096
                or path.is_absolute()
                or any(p in {"", ".", ".."} for p in key.split("/"))
                or "\\" in key
            ):
                raise ScanError("Snapshot contains an unsupported path.")
            if key in tree.kinds or len(tree.kinds) >= MAX_ENTRIES:
                raise ScanError("Snapshot inventory limit or duplicate path detected.")
            if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", object_id):
                raise ScanError("Invalid snapshot object ID.")
            parent = path.parent.as_posix()
            raw_trees[parent].extend(
                mode.lstrip(b"0")
                + b" "
                + raw_path.rsplit(b"/", 1)[-1]
                + b"\0"
                + bytes.fromhex(object_id)
            )
            if kind == b"tree" and mode == b"040000":
                tree.kinds[key] = "dir"
                tree_ids[key] = object_id
            elif kind == b"blob" and mode in {b"100644", b"100755"}:
                tree.kinds[key] = "file"
                self.blobs[key] = object_id
            else:
                tree.kinds[key] = "blocked"
        for key, tree_id in tree_ids.items():
            self.verify_object("tree", tree_id, bytes(raw_trees[key]))
        if set(raw_trees) - set(tree_ids):
            raise ScanError("Snapshot listing contains a path without its parent tree.")
        return tree


def apply_exclusions(tree: Tree, options: Options) -> None:
    """Apply the working-tree inclusion policy to a virtual commit inventory."""
    excluded = SKIP.union(options.exclude_dirs)
    kinds = {".": "dir"}
    for key, kind in tree.kinds.items():
        if key == ".":
            continue
        parts = PurePosixPath(key).parts
        if any(part in excluded for part in parts[:-1]):
            continue
        kinds[key] = "blocked" if kind == "dir" and parts[-1] in excluded else kind
    tree.kinds = kinds
    tree.names.clear()
    tree.siblings.clear()
    tree.docs.clear()
    for key, kind in sorted(kinds.items()):
        if key == ".":
            continue
        if kind in {"dir", "file"}:
            tree.names[PurePosixPath(key).name].append(key)
            parent = PurePosixPath(key).parent.as_posix()
            tree.siblings[parent if parent != "." else ""].append(key)
        if instruction(key) and kind != "dir":
            if kind == "blocked":
                raise ScanError(f"Snapshot instruction file is linked or inaccessible: {key}")
            tree.docs.append(key)
    if len(tree.docs) > 1000:
        raise ScanError("Snapshot contains more than 1,000 instruction files.")
