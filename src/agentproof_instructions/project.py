"""Read repository metadata without loading project code."""

from __future__ import annotations

import json
import posixpath
import re
import sys
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

import yaml
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

from .model import ScanError
from .tree import Tree, read_text


def ancestors(scope: str) -> tuple[PurePosixPath, ...]:
    path = PurePosixPath(scope)
    return path, *path.parents


def dependency_name(value: str) -> str | None:
    match = re.match(r"\s*([a-zA-Z0-9][a-zA-Z0-9_.-]*)(?=\s*(?:[<>=!~;@\[#]|$))", value)
    return match[1].lower().replace("-", "_").replace(".", "_") if match else None


def matching_path(path: str, pattern: str) -> bool:
    """Match directory segments; ** may consume zero or more segments."""
    segments = path.split("/")
    positions = {0}
    for part in pattern.split("/"):
        if part == "**":
            if positions:
                positions = set(range(min(positions), len(segments) + 1))
        else:
            positions = {
                i + 1 for i in positions if i < len(segments) and fnmatchcase(segments[i], part)
            }
        if not positions:
            return False
    return len(segments) in positions


def workspace_patterns(value: object) -> tuple[str, ...] | None:
    if not isinstance(value, list) or len(value) > 128:
        return None
    result = []
    for item in value:
        if not isinstance(item, str) or len(item) > 256:
            return None
        exclude = item.startswith("!")
        parts = item.removeprefix("!").removeprefix("./").rstrip("/").split("/")
        if any(
            not re.fullmatch(r"[\w.*?-]+", p) or p in {".", ".."} or ("**" in p and p != "**")
            for p in parts
        ):
            return None
        result.append(("!" if exclude else "") + "/".join(parts))
    return tuple(result)


@dataclass(frozen=True)
class WorkspaceResult:
    manifests: tuple[str, ...] = ()
    problem: str = ""
    evidence: str | None = None
    uncertain: bool = False


@dataclass
class ProjectMetadata:
    tree: Tree
    packages: dict[str, dict[str, object]] = field(default_factory=dict)
    workspaces: dict[tuple[str, str], WorkspaceResult] = field(default_factory=dict)
    python_dependencies: dict[str, set[str]] = field(default_factory=dict)
    selections: dict[tuple[str, str, str], WorkspaceResult] = field(default_factory=dict)
    metadata_bytes: int = 0

    def read(self, path: str) -> str:
        if self.tree.kinds.get(path) != "file":
            raise ScanError(f"Expected an unlinked project metadata file: {path}")
        body = read_text(self.tree.root / path)
        self.metadata_bytes += len(body.encode("utf-8"))
        if self.metadata_bytes > 16 * 1024 * 1024:
            raise ScanError("Combined project metadata exceeds 16 MiB.")
        return body

    def package(self, path: str) -> dict[str, object]:
        if path not in self.packages:
            try:
                obj = json.loads(self.read(path))
                if not isinstance(obj, dict):
                    raise ValueError
            except (ValueError, RecursionError) as exc:
                raise ScanError(f"Invalid package manifest: {path}") from exc
            self.packages[path] = {
                key: obj[key] for key in ("name", "scripts", "workspaces") if key in obj
            }
        return self.packages[path]

    def membership(self, scope: str, manager: str) -> WorkspaceResult:
        for parent in ancestors(scope):
            config = (
                parent / ("pnpm-workspace.yaml" if manager == "pnpm" else "package.json")
            ).as_posix()
            if config not in self.tree.kinds:
                continue
            key = (manager, config)
            if key in self.workspaces:
                return self.workspaces[key]
            if manager == "pnpm":
                try:
                    node = yaml.compose(self.read(config), Loader=yaml.BaseLoader)
                except (yaml.YAMLError, RecursionError) as exc:
                    raise ScanError(f"Invalid workspace YAML: {config}") from exc
                if not isinstance(node, MappingNode):
                    raise ScanError(f"Expected a workspace YAML mapping: {config}")
                values = [
                    v for k, v in node.value if isinstance(k, ScalarNode) and k.value == "packages"
                ]
                if len(values) > 1:
                    raise ScanError(f"Duplicate packages key: {config}")
                if not values:
                    # pnpm defaults to all subdirectories.
                    raw: object = ["**"]
                elif isinstance(values[0], SequenceNode) and all(
                    isinstance(v, ScalarNode) for v in values[0].value
                ):
                    raw = [v.value for v in values[0].value]
                else:
                    raw = None
            else:
                obj = self.package(config)
                if "workspaces" not in obj:
                    continue
                raw = obj["workspaces"]
                if isinstance(raw, dict):
                    raw = raw.get("packages")
            patterns = workspace_patterns(raw)
            if patterns is None:
                result = WorkspaceResult(
                    problem="Workspace membership uses unsupported patterns.",
                    evidence=config,
                    uncertain=True,
                )
            else:
                result = self.discover_members(parent, config, manager, patterns)
            self.workspaces[key] = result
            return result
        return WorkspaceResult(problem="No enclosing workspace configuration found.")

    def discover_members(
        self, root: PurePosixPath, config: str, manager: str, patterns: tuple[str, ...]
    ) -> WorkspaceResult:
        matches = []
        candidates = [key for key in self.tree.kinds if posixpath.basename(key) == "package.json"]
        if len(candidates) > 5000:
            return WorkspaceResult(
                problem="Workspace inventory exceeds 5,000 manifests.",
                evidence=config,
                uncertain=True,
            )
        positives = [p for p in patterns if not p.startswith("!")]
        negatives = [p[1:] for p in patterns if p.startswith("!")]
        for path in sorted(candidates):
            parent = PurePosixPath(path).parent
            if not parent.is_relative_to(root):
                continue
            relative = parent.relative_to(root).as_posix()
            if relative == "." and manager != "pnpm":
                continue
            if relative == "." or (
                any(matching_path(relative, p) for p in positives)
                and not any(matching_path(relative, p) for p in negatives)
            ):
                if self.tree.kinds[path] != "file":
                    raise ScanError(f"Expected an unlinked workspace manifest: {path}")
                matches.append(path)
        return WorkspaceResult(tuple(matches), evidence=config)

    def select(self, scope: str, manager: str, selector: str) -> WorkspaceResult:
        key = (scope, manager, selector)
        if key not in self.selections:
            self.selections[key] = self.resolve_selector(scope, manager, selector)
        return self.selections[key]

    def resolve_selector(self, scope: str, manager: str, selector: str) -> WorkspaceResult:
        if manager == "npm" and selector == "--workspaces":
            members = self.membership(scope, manager)
            if not members.problem and not members.manifests:
                return WorkspaceResult(
                    problem="Workspace configuration contains no checked members.",
                    evidence=members.evidence,
                )
            return members
        pattern = manager == "pnpm" and ("*" in selector or "?" in selector)
        valid = r"[\w@./*?-]+" if pattern else r"[\w@./-]+"
        if (
            len(selector) > 256
            or "..." in selector
            or not re.fullmatch(valid, selector)
            or any(p == ".." for p in selector.split("/"))
            or selector.startswith("/")
        ):
            return WorkspaceResult(
                problem="Workspace selector requires manual review.", uncertain=True
            )
        members = self.membership(scope, manager)
        if members.problem:
            return members
        selected = []
        short_names = []
        directory = posixpath.normpath(posixpath.join(scope, selector))
        root = posixpath.dirname(members.evidence or "") or "."
        root_directory = posixpath.normpath(posixpath.join(root, selector))
        for path in members.manifests:
            name = self.package(path).get("name")
            parent = posixpath.dirname(path) or "."
            if name == selector or (
                manager == "npm"
                and (
                    parent in {directory, root_directory}
                    or parent.startswith(root_directory + "/")
                    or parent.startswith(directory + "/")
                )
            ):
                selected.append(path)
            elif manager == "pnpm":
                relative = posixpath.relpath(parent, scope)
                if selector.startswith("./") and (
                    matching_path(relative, selector[2:])
                    or (not pattern and parent.startswith(directory + "/"))
                ):
                    selected.append(path)
                elif (
                    pattern
                    and not selector.startswith("./")
                    and isinstance(name, str)
                    and fnmatchcase(name, selector)
                ):
                    selected.append(path)
                elif isinstance(name, str) and name.rsplit("/", 1)[-1] == selector:
                    short_names.append(path)
        if not selected and manager == "pnpm":
            selected = short_names
        if not selected:
            return WorkspaceResult(
                problem=f"No declared workspace matches '{selector}'.", evidence=members.evidence
            )
        if len(selected) > 1 and manager != "npm" and not (pattern or selector.startswith("./")):
            return WorkspaceResult(
                problem=f"Workspace selector '{selector}' is ambiguous.",
                evidence=members.evidence,
                uncertain=True,
            )
        return WorkspaceResult(tuple(selected), evidence=members.evidence)

    def declared_dependencies(self, scope: str) -> set[str]:
        for parent in ancestors(scope):
            key = (parent / "pyproject.toml").as_posix()
            requirements = [
                (parent / name).as_posix()
                for name in ("requirements.txt", "requirements-dev.txt", "requirements-test.txt")
            ]
            inputs = [p for p in [key, *requirements] if p in self.tree.kinds]
            if not inputs:
                continue
            if key not in self.python_dependencies:
                names = self.pyproject_dependencies(key) if key in inputs else set()
                for path in requirements:
                    if path in inputs:
                        for row in self.read(path).splitlines():
                            if name := dependency_name(row):
                                names.add(name)
                self.python_dependencies[key] = names
            return self.python_dependencies[key]
        return set()

    def pyproject_dependencies(self, key: str) -> set[str]:
        try:
            obj = tomllib.loads(self.read(key))
        except (ValueError, RecursionError) as exc:
            raise ScanError(f"Invalid Python project manifest: {key}") from exc
        project = obj.get("project", {})
        groups = obj.get("dependency-groups", {})
        if not isinstance(project, dict) or not isinstance(groups, dict):
            raise ScanError(f"Invalid Python dependency metadata: {key}")
        extras = project.get("optional-dependencies", {})
        if not isinstance(extras, dict):
            raise ScanError(f"Invalid optional dependencies: {key}")
        names = set()
        for entries in [project.get("dependencies", []), *extras.values(), *groups.values()]:
            if isinstance(entries, list):
                for entry in entries:
                    if isinstance(entry, str) and (name := dependency_name(entry)):
                        names.add(name)
        return names

    def module_problem(self, scope: str, module: str) -> str | None:
        top = module.split(".")[0]
        relative = module.replace(".", "/")
        found_local = False
        for base in (scope, posixpath.join(scope, "src")):
            stem = posixpath.normpath(posixpath.join(base, relative))
            # Inspect inventory only; never call importlib on project code.
            if any(
                self.tree.kinds.get(path) == "file"
                for path in (stem + ".py", stem + "/__main__.py")
            ):
                return None
            top_path = posixpath.normpath(posixpath.join(base, top))
            if (
                self.tree.kinds.get(top_path) == "dir"
                or self.tree.kinds.get(top_path + ".py") == "file"
            ):
                found_local = True
        if found_local:
            return f"Local module '{module}' has no matching .py or package __main__.py in the checked layout."
        if top in sys.stdlib_module_names or top.lower() in self.declared_dependencies(scope):
            return None
        return f"Module '{module}' was not found in the checked layout or declared dependencies."
