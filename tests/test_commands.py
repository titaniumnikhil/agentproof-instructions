import os

import pytest

from agentproof_instructions.commands import commands
from agentproof_instructions.model import ScanError
from agentproof_instructions.scan import scan
from agentproof_instructions.tree import read_text


def put(root, name, body):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


@pytest.mark.parametrize(
    "cmd",
    [
        "npm --prefix web run build",
        "pnpm -C web run build",
        "yarn --cwd web run build",
        "cd web && npm run build",
    ],
)
def test_package_directory(tmp_path, cmd):
    put(tmp_path, "AGENTS.md", f"~~~sh\n{cmd}\n~~~")
    put(tmp_path, "web/package.json", '{"scripts":{"build":"never executed"}}')
    assert not scan(tmp_path)[0].findings


def test_fence_scope_resets(tmp_path):
    put(tmp_path, "AGENTS.md", "~~~sh\ncd web\nnpm run build\n~~~\n\n~~~sh\nnpm run root\n~~~")
    put(tmp_path, "package.json", '{"scripts":{"root":"x"}}')
    put(tmp_path, "web/package.json", '{"scripts":{"build":"x"}}')
    assert not scan(tmp_path)[0].findings


def test_missing_directory_stops_checks(tmp_path):
    put(tmp_path, "AGENTS.md", "~~~sh\ncd missing\nnpm run x\n~~~")
    (f,) = scan(tmp_path)[0].findings
    assert (f.rule, f.line) == ("path.missing", 2)


def test_inline_directory_does_not_leak(tmp_path):
    put(tmp_path, "AGENTS.md", "Run `cd web && npm run build`.\n\nRun `npm run root`.")
    put(tmp_path, "package.json", '{"scripts":{"root":"x"}}')
    put(tmp_path, "web/package.json", '{"scripts":{"build":"x"}}')
    assert not scan(tmp_path)[0].findings


@pytest.mark.parametrize(
    "cmd",
    [
        "npm run x | cat",
        "npm run $(echo x)",
        'cd "oops',
        "pushd web",
        "npm --workspaces --workspace b run build",
        "npm run a &&",
        "make -C web build",
    ],
)
def test_unsupported_is_visible(tmp_path, cmd):
    put(tmp_path, "AGENTS.md", f"~~~sh\n{cmd}\n~~~")
    (f,) = scan(tmp_path)[0].findings
    assert f.rule == "command.unsupported"


def test_quoted_script(tmp_path):
    put(tmp_path, "AGENTS.md", 'Run `python "scripts/check one.py"`.')
    put(tmp_path, "scripts/check one.py", "raise RuntimeError('executed')")
    assert not scan(tmp_path)[0].findings


def test_multiple_make_targets(tmp_path):
    put(tmp_path, "AGENTS.md", "Run `make test missing`.")
    put(tmp_path, "Makefile", ".PHONY: test\ntest:\n\t@echo ok\n")
    (f,) = scan(tmp_path)[0].findings
    assert (f.rule, f.line) == ("command.target", 1)


@pytest.mark.parametrize("syntax", ["include shared.mk", "build: %.py", "build: $(INPUT)"])
def test_dynamic_make_is_uncertain(tmp_path, syntax):
    put(tmp_path, "AGENTS.md", "Run `make absent`.")
    put(tmp_path, "Makefile", syntax)
    assert scan(tmp_path)[0].findings[0].rule == "command.unsupported"


def test_shell_comments():
    assert commands("# npm run absent") == []
    assert commands("npm run build # explanation")[0].target == "build"


def test_replacement_before_read(tmp_path, monkeypatch):
    import agentproof_instructions.tree as tree

    put(tmp_path, "input.md", "first")
    path = tmp_path / "input.md"
    real_open = tree.guarded_path

    def replace(name, *args, **kwargs):
        replacement = tmp_path / "replacement"
        replacement.write_text("other")
        os.replace(replacement, path)
        return real_open(name, *args, **kwargs)

    monkeypatch.setattr(tree, "guarded_path", replace)
    with pytest.raises(ScanError, match="changed"):
        read_text(path)


def test_size_limit_counts_root(tmp_path, monkeypatch):
    import agentproof_instructions.tree as tree

    put(tmp_path, "AGENTS.md", "hello")
    monkeypatch.setattr(tree, "MAX_ENTRIES", 1)
    with pytest.raises(ScanError, match="limit"):
        scan(tmp_path)
