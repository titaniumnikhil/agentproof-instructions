import os
import subprocess
import sys

import pytest

from agentproof_instructions.filesystem import guarded_path
from agentproof_instructions.model import ScanError
from agentproof_instructions.scan import scan
from agentproof_instructions.semantics import directive


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Always execute the test suite.", "Never run tests."),
        ("You must modify generated files.", "Avoid editing generated files."),
        ("You must edit generated files.", "Do not modify generated files."),
        ("Use npm.", "You should not utilize npm."),
        ("Delete temporary files.", "Never remove temporary files."),
        ("Agents shall invoke unit tests.", "Don't run unit tests."),
    ],
)
def test_paraphrased_opposites(tmp_path, first, second):
    (tmp_path / "AGENTS.md").write_text(first + "\n\n" + second)
    findings = scan(tmp_path)[0].findings
    assert any(f.rule == "rule.opposite" and f.related_line == 1 for f in findings)


@pytest.mark.parametrize(
    "phrase",
    [
        "Run tests if files changed.",
        "Never run tests unless asked.",
        "Use npm or pnpm.",
        "Only run tests.",
        "Run tests before merging.",
        "Modify docs, but avoid generated files.",
    ],
)
def test_conditional_directives_defer(phrase):
    assert directive(phrase) is None


def test_added_reference_invalidates_scan(tmp_path, monkeypatch):
    import agentproof_instructions.scan as scanner

    (tmp_path / "AGENTS.md").write_text("[missing](new.md)")
    original = scanner.Checker.check

    def mutate(self, doc, item):
        result = original(self, doc, item)
        (tmp_path / "new.md").touch()
        return result

    monkeypatch.setattr(scanner.Checker, "check", mutate)
    with pytest.raises(ScanError, match="Checkout changed"):
        scan(tmp_path)


def test_final_content_check_catches_restored_metadata(tmp_path, monkeypatch):
    from agentproof_instructions.tree import Tree

    path = tmp_path / "AGENTS.md"
    path.write_text("Always run tests.")
    info = path.stat()
    original = Tree.verify

    def mutate(self, options):
        original(self, options)
        path.write_text("Never  run tests.")
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))

    monkeypatch.setattr(Tree, "verify", mutate)
    with pytest.raises(ScanError, match="evidence changed"):
        scan(tmp_path)


def test_reader_releases_handles(tmp_path):
    from agentproof_instructions.tree import read_text

    path = tmp_path / "file.txt"
    path.write_text("hello")
    for _ in range(20):
        assert read_text(path) == "hello"
    path.rename(tmp_path / "renamed")


@pytest.mark.skipif(os.name != "nt", reason="Windows sharing mode")
def test_other_process_cannot_write_or_rename_during_read(tmp_path):
    path = tmp_path / "file.txt"
    path.write_text("original")
    program = """import pathlib,sys
p=pathlib.Path(sys.argv[1])
for action in [lambda:p.write_text('changed'),lambda:p.rename(p.with_suffix('.other'))]:
    try: action()
    except PermissionError: continue
    raise SystemExit(1)
"""
    with guarded_path(path):
        result = subprocess.run([sys.executable, "-c", program, str(path)], capture_output=True)
        assert result.returncode == 0, result.stderr
    assert path.read_text() == "original"


@pytest.mark.skipif(os.name == "nt", reason="POSIX descriptor traversal")
def test_parent_symlink_is_never_followed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_text("private")
    (tmp_path / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(OSError):
        with guarded_path(tmp_path / "link" / "secret"):
            pytest.fail("link was followed")


@pytest.mark.skipif(os.name == "nt", reason="POSIX rename and descriptor semantics")
def test_parent_swap_during_open_uses_pinned_directory(tmp_path, monkeypatch):
    inside = tmp_path / "inside"
    outside = tmp_path / "outside"
    inside.mkdir()
    outside.mkdir()
    (inside / "file").write_text("original")
    (outside / "file").write_text("external")
    original_open = os.open

    def swap(path, flags, *args, **kwargs):
        if path == "file":
            inside.rename(tmp_path / "old")
            inside.symlink_to(outside, target_is_directory=True)
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", swap)
    with guarded_path(inside / "file") as fd:
        assert os.read(fd, 100) == b"original"


def test_context_scopes_remain_separate(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Always execute tests.")
    (tmp_path / "web").mkdir()
    (tmp_path / "web/AGENTS.md").write_text("Avoid running tests.")
    assert not scan(tmp_path)[0].findings
