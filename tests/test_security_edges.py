import os

import pytest

from agentproof_instructions.model import ScanError
from agentproof_instructions.scan import scan
from agentproof_instructions.tree import read_text


def test_mutation_during_read(tmp_path, monkeypatch):
    path = tmp_path / "AGENTS.md"
    path.write_text("first")
    original = os.fstat
    calls = 0

    def mutate(fd):
        nonlocal calls
        calls += 1
        if calls == 2:
            path.write_text("a longer changed document")
        return original(fd)

    monkeypatch.setattr(os, "fstat", mutate)
    with pytest.raises(PermissionError if os.name == "nt" else ScanError):
        read_text(path)


@pytest.mark.parametrize(
    "command",
    [
        "npm run build --workspaces --workspace second",
        "npm -C other run build",
        "yarn --prefix other run build",
    ],
)
def test_package_flags_do_not_validate_wrong_scope(tmp_path, command):
    (tmp_path / "AGENTS.md").write_text(f"~~~sh\n{command}\n~~~")
    (tmp_path / "package.json").write_text('{"scripts":{"build":"x"}}')
    assert scan(tmp_path)[0].findings[0].rule == "command.unsupported"


def test_script_trailing_slash_requires_file(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "AGENTS.md").write_text("~~~sh\n./scripts/\n~~~")
    assert scan(tmp_path)[0].findings[0].rule == "path.file"


def test_large_inventory_suggestion_and_order(tmp_path):
    for i in range(2000):
        (tmp_path / f"module{i}.py").touch()
    (tmp_path / "AGENTS.md").write_text("Open `module9999.py`.")
    first = scan(tmp_path)[0].json_data()
    assert first == scan(tmp_path)[0].json_data()
    assert first["findings"][0]["rule"] == "path.missing"


def test_encoded_traversal_boundary(tmp_path):
    (tmp_path / "AGENTS.md").write_text("[outside](%2e%2e/private.md)")
    assert scan(tmp_path)[0].findings[0].rule == "path.boundary"
