import pytest

from agentproof_instructions.scan import scan


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (
            "If source files change, run tests.",
            "Never execute the test suite when source files change.",
        ),
        ("Run tests before merging.", "Never execute tests before merging."),
        ("Testing is mandatory.", "Never run tests."),
        ("Editing generated files is prohibited.", "You must modify generated files."),
        ("Use only npm for dependencies.", "Use only pnpm for dependencies."),
        ("Run unit tests.", "Never run tests."),
        ("Always run all tests.", "Avoid running integration tests."),
        ("Run tests and format code.", "Never format code."),
        ("Unit tests must be run.", "Avoid executing unit tests."),
        ("Generated files must not be edited.", "Modify generated files."),
        ("Integration tests are mandatory.", "Never execute integration tests."),
    ],
)
def test_supported_semantic_conflicts(tmp_path, first, second):
    (tmp_path / "AGENTS.md").write_text(first + "\n\n" + second)
    findings = scan(tmp_path)[0].findings
    assert any(f.rule == "rule.opposite" and f.related_line == 1 for f in findings)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("If source changes, run tests.", "Never run tests if only documentation changes."),
        ("Use npm for dependencies.", "Use pnpm for dependencies."),
        ("Use only npm for frontend.", "Use only pnpm for backend."),
        ("Run integration tests.", "Never run unit tests."),
        ("Use npm or pnpm.", "Avoid using npm."),
        ("Never run tests and edit files.", "Run tests."),
    ],
)
def test_distinct_semantic_contexts(tmp_path, first, second):
    (tmp_path / "AGENTS.md").write_text(first + "\n\n" + second)
    assert not scan(tmp_path)[0].findings


def test_platform_headings_do_not_contradict(tmp_path):
    (tmp_path / "AGENTS.md").write_text("## Windows\n\nRun tests.\n\n## Linux\n\nNever run tests.")
    assert not scan(tmp_path)[0].findings


def test_same_section_across_assistants(tmp_path):
    (tmp_path / "AGENTS.md").write_text("## Testing\n\nTesting is mandatory.")
    (tmp_path / "CLAUDE.md").write_text("## Testing\n\nNever run tests.")
    findings = scan(tmp_path)[0].findings
    assert findings[0].rule == "rule.opposite"
    assert findings[0].related_file == "AGENTS.md"
