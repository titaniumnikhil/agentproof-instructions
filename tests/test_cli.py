import json
import subprocess
import sys

import pytest

from agentproof_instructions.cli import main, printable


@pytest.mark.parametrize(
    ("body", "strict", "expected"),
    [
        ("# hello", False, 0),
        ("[oops](missing.md)", False, 1),
        ("Always run tests.\n\nNever run tests.", False, 0),
        ("Always run tests.\n\nNever run tests.", True, 1),
    ],
)
def test_json_cli(tmp_path, body, strict, expected):
    (tmp_path / "AGENTS.md").write_text(body, encoding="utf-8")
    args = [
        sys.executable,
        "-m",
        "agentproof_instructions.cli",
        "check",
        str(tmp_path),
        "--format",
        "json",
    ]
    proc = subprocess.run(args + (["--strict"] if strict else []), capture_output=True, text=True)
    assert proc.returncode == expected
    assert json.loads(proc.stdout)["files"] == ["AGENTS.md"]


def test_input_error(tmp_path, capsys):
    assert main(["check", str(tmp_path / "absent"), "--format", "json"]) == 2
    assert "error" in json.loads(capsys.readouterr().out)


def test_empty_root(tmp_path, capsys):
    assert main(["check", str(tmp_path), "--strict"]) == 1
    assert "input.empty" in capsys.readouterr().out


def test_terminal_escaping():
    assert "\x1b" not in printable("name\x1b[2J")
    assert "\n" not in printable("a\nb")
