from agentproof_instructions.scan import scan


def test_working_directory_change(tmp_path):
    (tmp_path / "AGENTS.md").write_text("~~~bash\ncd other\nnpm run build\n~~~")
    (finding,) = scan(tmp_path)[0].findings
    assert (finding.rule, finding.line) == ("path.missing", 2)


def test_multiline_code_is_opaque(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Example `inside\n[link](wrong.md)\nspan`.")
    assert scan(tmp_path)[0].findings == []


def test_inline_locations_in_lists(tmp_path):
    (tmp_path / "AGENTS.md").write_text("- Check `ok.py`\n  and `bad.py`.\n")
    (tmp_path / "ok.py").touch()
    (f,) = scan(tmp_path)[0].findings
    assert (f.line, f.rule) == (2, "path.missing")


def test_nearby_typo(tmp_path):
    (tmp_path / "AGENTS.md").write_text("[Guide](guid.md)")
    (tmp_path / "guide.md").touch()
    assert "guide.md" in scan(tmp_path)[0].findings[0].advice


def test_custom_file_within_dotgithub(tmp_path):
    directory = tmp_path / ".github" / "tools"
    directory.mkdir(parents=True)
    (directory / "AGENTS.md").write_text("Open `tool.py`.")
    (directory / "tool.py").touch()
    assert not scan(tmp_path)[0].findings
