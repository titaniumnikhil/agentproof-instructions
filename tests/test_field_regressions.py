import pytest

from agentproof_instructions.commands import commands
from agentproof_instructions.scan import scan


@pytest.mark.parametrize("text", ["x | y", "&&", "<CURSOR:expected_name>", "fn(x)", "it/..."])
def test_code_fragments_are_not_shell_commands(text):
    assert commands(text) == []


def test_inline_shorthand_is_heuristic(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Put cases under `generics/legacy/`.")
    (f,) = scan(tmp_path)[0].findings
    assert (f.severity, f.confidence) == ("warning", "heuristic")


def test_ellipsis_is_not_a_literal_file(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Use `it/...` for integration tests.")
    assert not scan(tmp_path)[0].findings


def test_missing_makefile(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Run `make build`.")
    assert scan(tmp_path)[0].findings[0].rule == "command.manifest"


def test_cd_boundary(tmp_path):
    (tmp_path / "AGENTS.md").write_text("~~~sh\ncd .. && npm run build\n~~~")
    (f,) = scan(tmp_path)[0].findings
    assert f.rule == "path.boundary"


def test_inline_relative_directory_is_a_path(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "AGENTS.md").write_text("Read files in `./docs/`.")
    assert not scan(tmp_path)[0].findings
