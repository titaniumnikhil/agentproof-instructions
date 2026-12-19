import json
import os

import pytest

from agentproof_instructions.model import Options, ScanError
from agentproof_instructions.scan import scan
from agentproof_instructions.tree import MAX_BYTES, instruction


def put(root, name, body):
    path = root / name
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(body, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "name",
    [
        "AGENTS.md",
        "packages/a/AGENTS.md",
        "x/CLAUDE.md",
        ".cursorrules",
        "GEMINI.md",
        ".cursor/rules/testing.mdc",
        "x/.cursor/rules/a.md",
        ".github/copilot-instructions.md",
        ".github/instructions/x/frontend.instructions.md",
    ],
)
def test_discovery(name):
    assert instruction(name)


@pytest.mark.parametrize("name", ["README.md", ".cursor/test.mdc", ".github/instructions/a.md"])
def test_unrelated_files(name):
    assert not instruction(name)


def test_scoped_paths_and_suggestions(tmp_path):
    put(tmp_path, "pkg/docs/start.md", "start")
    put(
        tmp_path,
        "pkg/.cursor/rules/a.mdc",
        "---\ndescription: setup\n---\n[Guide](../../docs/start.md)\n"
        "Open " + chr(96) + "docs/start.md" + chr(96) + ".\n[Old](../../start.md)\n",
    )
    report, _ = scan(tmp_path)
    assert len(report.findings) == 1
    f = report.findings[0]
    assert (f.rule, f.line) == ("path.missing", 6)
    assert "../../docs/start.md" in f.advice


def test_link_paths(tmp_path):
    put(tmp_path, "guide one.md", "# intro")
    put(
        tmp_path,
        "AGENTS.md",
        "[Guide](guide%20one.md#intro) [web](https://example.org/test)\n"
        "[escape](../private.md) [wrong kind](guide%20one.md/)\n",
    )
    findings = scan(tmp_path)[0].findings
    assert {f.rule for f in findings} == {"path.boundary", "path.directory"}


def test_npm_scope_and_markdown_lines(tmp_path):
    put(tmp_path, "package.json", '{"scripts":{"root":"ok"}}')
    put(tmp_path, "pkg/package.json", '{"scripts":{"build":"never run"}}')
    put(tmp_path, "pkg/AGENTS.md", "# Build\n\n~~~bash\nnpm run build\npnpm run root\n~~~")
    (f,) = scan(tmp_path)[0].findings
    assert (f.line, f.rule, f.related_file) == (5, "command.script", "pkg/package.json")


@pytest.mark.parametrize(
    "command",
    [
        "python scripts/check.py",
        "node scripts/check.js",
        "bash scripts/check.sh",
        "./scripts/check.sh",
    ],
)
def test_missing_script(tmp_path, command):
    put(tmp_path, "AGENTS.md", f"~~~shell\n{command}\n~~~")
    (f,) = scan(tmp_path)[0].findings
    assert (f.rule, f.line) == ("path.missing", 2)


def test_script_directory(tmp_path):
    (tmp_path / "check.py").mkdir()
    put(tmp_path, "AGENTS.md", "~~~sh\npython check.py\n~~~")
    assert scan(tmp_path)[0].findings[0].rule == "path.file"


def test_code_and_comments_excluded(tmp_path):
    put(tmp_path, "AGENTS.md", "<!-- [ignore](nope.py) -->\n\n~~~python\nnpm run missing\n~~~")
    assert not scan(tmp_path)[0].findings


def test_rule_evidence_and_scope(tmp_path):
    put(tmp_path, "AGENTS.md", "Always run tests.\n\nAlways run tests!")
    put(tmp_path, "CLAUDE.md", "Never run tests.")
    put(tmp_path, "sub/CLAUDE.md", "Never run tests.")
    put(tmp_path, ".cursor/rules/lint.mdc", "Never run tests.")
    findings = scan(tmp_path)[0].findings
    assert [(f.rule, f.related_file, f.related_line) for f in findings] == [
        ("rule.duplicate", "AGENTS.md", 1),
        ("rule.opposite", "AGENTS.md", 1),
    ]
    assert {f.confidence for f in findings} == {"heuristic"}


@pytest.mark.parametrize("header", ["---\n[bad\n---\n", "---\ntags: x", "---\n- yes\n---\n"])
def test_bad_frontmatter(tmp_path, header):
    put(tmp_path, "GEMINI.md", header)
    assert scan(tmp_path)[0].findings[0].rule == "input.frontmatter"


@pytest.mark.parametrize(
    "input_text",
    [
        "limit=3",
        "ignore='x'",
        "max_lines=false",
        "ignore=['unknown']",
        "exclude_dirs=['a/b']",
        "invalid =",
        "max_lines=0",
    ],
)
def test_invalid_config(input_text):
    with pytest.raises(ScanError):
        Options.parse(input_text)


def test_config_and_ignored_dirs(tmp_path):
    put(tmp_path, "agentproof.toml", 'max_lines=1\nexclude_dirs=["sub"]\nignore=["path.missing"]')
    for prefix in ("node_modules", "sub", ".git"):
        put(tmp_path, prefix + "/AGENTS.md", "[missing](x)")
    put(tmp_path, "AGENTS.md", "# Hi\n\n[missing](x)")
    report, _ = scan(tmp_path)
    assert report.files == ["AGENTS.md"]
    assert [f.rule for f in report.findings] == ["size.lines"]


def test_missing_manifest(tmp_path):
    put(tmp_path, "AGENTS.md", "~~~sh\nyarn run build\n~~~")
    assert scan(tmp_path)[0].findings[0].rule == "command.manifest"


@pytest.mark.parametrize("manifest", ["[", "[]", '{"scripts":[]}', '{"scripts":{"x":3}}'])
def test_invalid_manifest(tmp_path, manifest):
    put(tmp_path, "AGENTS.md", "~~~sh\nyarn run build\n~~~")
    put(tmp_path, "package.json", manifest)
    with pytest.raises(ScanError):
        scan(tmp_path)


def test_unreadable_input(tmp_path):
    (tmp_path / "AGENTS.md").write_bytes(b"\xff")
    with pytest.raises(ScanError, match="UTF-8"):
        scan(tmp_path)
    (tmp_path / "AGENTS.md").write_bytes(b"x" * (MAX_BYTES + 1))
    with pytest.raises(ScanError, match="exceeds"):
        scan(tmp_path)


def test_directory_link(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    put(tmp_path, "outside/CLAUDE.md", "[broken](file.md)")
    try:
        (root / "link").symlink_to(tmp_path / "outside", target_is_directory=True)
    except OSError:
        if os.name != "nt":
            pytest.skip("Directory symlink permission unavailable")
        import _winapi

        _winapi.CreateJunction(str(tmp_path / "outside"), str(root / "link"))
    put(root, "AGENTS.md", "[check](link/CLAUDE.md)")
    report, _ = scan(root)
    assert report.files == ["AGENTS.md"]
    assert report.findings[0].rule == "path.boundary"


def test_content_is_never_executed(tmp_path):
    put(tmp_path, "AGENTS.md", "~~~sh\nnpm run test\npython marker.py\n~~~\n")
    put(tmp_path, "package.json", json.dumps({"scripts": {"test": "python marker.py"}}))
    put(tmp_path, "marker.py", "raise Exception('instruction command executed')")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert not scan(tmp_path)[0].findings
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
