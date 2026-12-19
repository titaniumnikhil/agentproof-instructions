import json
import os

import pytest

from agentproof_instructions.model import ScanError
from agentproof_instructions.scan import scan


def put(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def package(root, directory, name, scripts):
    put(root, f"{directory}/package.json", json.dumps({"name": name, "scripts": scripts}))


def check(root, command):
    put(root, "AGENTS.md", f"Run `{command}`.")
    return scan(root)[0].findings


@pytest.mark.parametrize(
    ("module", "files", "expected"),
    [
        ("app", {"app.py": "raise RuntimeError('do not execute')"}, None),
        ("app.tools", {"src/app/tools.py": ""}, None),
        ("app", {"app/__main__.py": ""}, None),
        ("app", {"app/__init__.py": ""}, "command.module"),
        ("app.missing", {"app/__init__.py": ""}, "command.module"),
        ("json.tool", {}, None),
        ("missing_module", {}, "command.module"),
        ("pytest", {"pyproject.toml": '[project.optional-dependencies]\ndev=["pytest>=8"]'}, None),
        ("my_tool", {"pyproject.toml": '[dependency-groups]\ndev=["my-tool"]'}, None),
        ("external_lib", {"pyproject.toml": '[project]\ndependencies=["external-lib>=1"]'}, None),
    ],
)
def test_module_cases(tmp_path, module, files, expected):
    for name, content in files.items():
        put(tmp_path, name, content)
    findings = check(tmp_path, f"python -m {module}")
    assert [f.rule for f in findings] == ([expected] if expected else [])
    if expected:
        assert findings[0].confidence == "heuristic"
        assert findings[0].severity == "warning"


def test_nested_module_scope(tmp_path):
    put(tmp_path, "web/src/tool.py", "raise RuntimeError")
    put(tmp_path, "AGENTS.md", "~~~sh\ncd web && python -m tool\n~~~")
    assert not scan(tmp_path)[0].findings


def test_module_never_imports_package(tmp_path):
    put(tmp_path, "danger/__init__.py", "raise RuntimeError('imported')")
    put(tmp_path, "danger/__main__.py", "raise RuntimeError('executed')")
    assert not check(tmp_path, "python -m danger")


def test_bad_python_manifest(tmp_path):
    put(tmp_path, "pyproject.toml", "bad = [")
    with pytest.raises(ScanError, match="Invalid Python"):
        check(tmp_path, "python -m other")


def test_requirements_literal_dependencies(tmp_path):
    put(tmp_path, "requirements-dev.txt", "# comment\nmy-tool[cli]>=2\n-r external.txt\n")
    assert not check(tmp_path, "python -m my_tool")
    assert check(tmp_path, "python -m external")[0].rule == "command.module"


def test_workspace_metadata_budget(monorepo):
    from agentproof_instructions.model import Options
    from agentproof_instructions.project import ProjectMetadata
    from agentproof_instructions.tree import Tree

    metadata = ProjectMetadata(Tree.discover(monorepo, Options()))
    metadata.metadata_bytes = 16 * 1024 * 1024
    with pytest.raises(ScanError, match="Combined project metadata"):
        metadata.select(".", "pnpm", "@team/ui")


@pytest.fixture
def monorepo(tmp_path):
    put(
        tmp_path,
        "package.json",
        '{"name":"root","workspaces":["packages/*","!packages/excluded"],"scripts":{"build":"root"}}',
    )
    put(tmp_path, "pnpm-workspace.yaml", "packages:\n  - 'packages/*'\n  - '!packages/excluded'\n")
    package(tmp_path, "packages/ui", "@team/ui", {"build": "echo ui"})
    package(tmp_path, "packages/api", "@team/api", {"test": "echo api"})
    package(tmp_path, "packages/excluded", "@team/excluded", {"build": "echo excluded"})
    package(tmp_path, "unrelated", "stray", {"build": "echo stray"})
    return tmp_path


@pytest.mark.parametrize(
    "command",
    [
        "npm run build --workspace=@team/ui",
        "npm -w @team/ui run build",
        "npm --workspace packages/ui run build",
        "yarn workspace @team/ui run build",
        "pnpm --filter @team/ui run build",
        "pnpm -F ui run build",
        "pnpm --filter ./packages/ui run build",
        "pnpm --filter=@team/ui run build",
        "pnpm --filter @team/ui run build --watch",
        "pnpm --filter @team/ui exec tool",
    ],
)
def test_valid_selectors(monorepo, command):
    assert not check(monorepo, command)


@pytest.mark.parametrize(
    "command",
    [
        "npm run build --workspace @team/api",
        "pnpm --filter @team/api run build",
        "yarn workspace @team/api run build",
        'pnpm --filter "@team/*" run build',
        "npm -w packages run build",
        "npm -w @team/ui -w @team/api run build",
        "npm run build --workspaces",
        'pnpm --filter "./packages/**" run build',
    ],
)
def test_workspace_script_missing(monorepo, command):
    (f,) = check(monorepo, command)
    assert (f.rule, f.related_file) == ("command.script", "packages/api/package.json")


@pytest.mark.parametrize(
    "command",
    [
        "npm -w @team/excluded run build",
        "yarn workspace stray run build",
        "pnpm --filter @team/excluded run build",
        "pnpm --filter missing run build",
        "pnpm --filter missing exec tool",
    ],
)
def test_unselected_members(monorepo, command):
    assert check(monorepo, command)[0].rule == "command.workspace"


@pytest.mark.parametrize(
    "command",
    [
        "pnpm --filter @team/ui... run build",
        "pnpm --filter '!@team/ui' run build",
        "npm -w ../outside run build",
        "npm --workspaces -w @team/api run build",
    ],
)
def test_unsupported_selectors(monorepo, command):
    assert check(monorepo, command)[0].rule == "command.unsupported"


def test_ambiguous_short_pnpm_name(monorepo):
    package(monorepo, "packages/other", "@other/ui", {"build": "echo"})
    assert check(monorepo, "pnpm --filter ui run build")[0].rule == "command.unsupported"


def test_nested_workspaces_use_nearest_root(monorepo):
    put(monorepo, "nested/package.json", '{"workspaces":["packages/**"]}')
    package(monorepo, "nested/packages/ui", "@team/ui", {"test": "ok"})
    put(monorepo, "nested/AGENTS.md", "Run `npm -w @team/ui run build`.")
    (f,) = scan(monorepo)[0].findings
    assert f.related_file == "nested/packages/ui/package.json"


def test_workspace_config_bad_patterns(monorepo):
    put(monorepo, "pnpm-workspace.yaml", "packages: ['packages/{a,b}']")
    assert check(monorepo, "pnpm --filter @team/ui run build")[0].rule == "command.unsupported"


def test_regex_script_is_uncertain(monorepo):
    (f,) = check(monorepo, 'pnpm --filter @team/ui run "/build.*/"')
    assert f.rule == "command.unsupported"


def test_invalid_member_manifest(monorepo):
    put(monorepo, "packages/ui/package.json", "not-json")
    with pytest.raises(ScanError, match="Invalid package"):
        check(monorepo, "npm -w @team/ui run build")


def test_default_pnpm_membership(monorepo):
    put(monorepo, "pnpm-workspace.yaml", "catalog: {}")
    assert not check(monorepo, "pnpm -F @team/ui run build")


def test_yaml_object_tag_is_not_executed(monorepo):
    put(monorepo, "pnpm-workspace.yaml", "!!python/object/apply:os.system ['ignored']")
    with pytest.raises(ScanError, match="mapping"):
        check(monorepo, "pnpm --filter @team/ui run build")


def test_linked_workspace_config(monorepo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "secret.yaml"
    outside.write_text("packages: ['packages/*']")
    path = monorepo / "pnpm-workspace.yaml"
    path.unlink()
    if os.name == "nt":
        # File symlinks may require developer mode; directory junctions are tested elsewhere.
        try:
            path.symlink_to(outside)
        except OSError:
            put(monorepo, "pnpm-workspace.yaml/placeholder", "")
    else:
        path.symlink_to(outside)
    with pytest.raises(ScanError, match="unlinked"):
        check(monorepo, "pnpm --filter @team/ui run build")
