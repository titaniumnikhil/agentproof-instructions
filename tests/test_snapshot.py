import json
import os
import subprocess
import sys
import zlib

import pytest

from agentproof_instructions.model import ScanError
from agentproof_instructions.scan import scan
from agentproof_instructions.snapshot import GitSnapshot


def git(root, *args, input=None):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_AUTHOR_NAME="Test",
        GIT_COMMITTER_NAME="Test",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_EMAIL="test@example.invalid",
    )
    proc = subprocess.run(
        ["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(root), *args],
        input=input,
        capture_output=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.decode().strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-b", "main")
    (tmp_path / "AGENTS.md").write_text("See [guide](guide.md).")
    (tmp_path / "guide.md").write_text("original")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "snapshot")
    return tmp_path


def test_dirty_and_untracked_files_cannot_change_commit_scan(repo):
    before, _ = scan(repo, revision="HEAD")
    (repo / "guide.md").unlink()
    (repo / "AGENTS.md").write_text("[broken](absent.md)")
    (repo / "CLAUDE.md").write_text("Never run tests.")
    (repo / "agentproof.toml").write_text("invalid = [")
    after, _ = scan(repo, revision="HEAD")
    assert before.json_data() == after.json_data()
    assert after.source["commit"] == git(repo, "rev-parse", "HEAD")


def test_branch_moving_during_scan_keeps_resolved_commit(repo, monkeypatch):
    snapshot = GitSnapshot(repo, "main")
    original = snapshot.run

    def move(args, limit):
        if args[0] == "ls-tree":
            (repo / "AGENTS.md").write_text("[broken](absent.md)")
            git(repo, "add", ".")
            git(repo, "commit", "-m", "new head")
        return original(args, limit)

    monkeypatch.setattr(snapshot, "run", move)
    tree = snapshot.tree()
    assert tree.read("AGENTS.md") == "See [guide](guide.md)."
    assert snapshot.commit != git(repo, "rev-parse", "HEAD")


def test_commit_blob_content_is_verified(repo):
    snapshot = GitSnapshot(repo, "HEAD")
    with pytest.raises(ScanError, match="object ID"):
        snapshot.verify_object("blob", "a" * 40, b"tampered")


def test_tree_listing_cannot_be_substituted(repo, monkeypatch):
    snapshot = GitSnapshot(repo, "HEAD")
    original = snapshot.run

    def change(args, limit):
        listing = original(args, limit)
        return listing.replace(b"guide.md", b"wrong.md") if args[0] == "ls-tree" else listing

    monkeypatch.setattr(snapshot, "run", change)
    with pytest.raises(ScanError, match="object ID"):
        snapshot.tree()


def test_snapshot_respects_committed_exclusions(repo):
    (repo / "agentproof.toml").write_text('exclude_dirs=["vendor"]')
    (repo / "vendor").mkdir()
    (repo / "vendor/CLAUDE.md").write_text("[broken](missing)")
    (repo / ".gitattributes").write_text("AGENTS.md export-ignore\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "config")
    report, _ = scan(repo, revision="HEAD")
    assert report.files == ["AGENTS.md"]
    assert not report.findings


def test_snapshot_reads_python_and_workspace_metadata(repo):
    (repo / "AGENTS.md").write_text("Run `python -m app`.\n\nRun `npm -w ui run build`.")
    (repo / "src").mkdir()
    (repo / "src/app.py").write_text("raise RuntimeError('executed')")
    (repo / "package.json").write_text('{"workspaces":["packages/*"]}')
    (repo / "packages/ui").mkdir(parents=True)
    (repo / "packages/ui/package.json").write_text('{"name":"ui","scripts":{"build":"exit 99"}}')
    git(repo, "add", ".")
    git(repo, "commit", "-m", "metadata")
    assert not scan(repo, revision="HEAD")[0].findings


def test_snapshot_linked_instruction_is_rejected(repo):
    blob = git(repo, "hash-object", "-w", "--stdin", input=b"guide.md")
    git(repo, "update-index", "--add", "--cacheinfo", "120000", blob, "CLAUDE.md")
    git(repo, "commit", "-m", "link")
    with pytest.raises(ScanError, match="linked"):
        scan(repo, revision="HEAD")


def test_missing_blob_fails_closed(repo, monkeypatch):
    snapshot = GitSnapshot(repo, "HEAD")
    tree = snapshot.tree()
    original = snapshot.run

    def absent(args, limit):
        if args[:2] == ["cat-file", "blob"]:
            raise ScanError("local object unavailable")
        return original(args, limit)

    monkeypatch.setattr(snapshot, "run", absent)
    with pytest.raises(ScanError, match="unavailable"):
        tree.read("AGENTS.md")


@pytest.mark.parametrize("revision", ["--help", "not-a-revision", "HEAD:guide.md", ""])
def test_invalid_revision(repo, revision):
    with pytest.raises(ScanError):
        scan(repo, revision=revision)


def test_snapshot_cli_and_unchanged_index(repo):
    before = git(repo, "status", "--porcelain")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentproof_instructions.cli",
            "check",
            str(repo),
            "--revision",
            "HEAD",
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["source"]["type"] == "git-commit"
    assert git(repo, "status", "--porcelain") == before


def test_snapshot_cli_invalid_revision_reports_json(repo):
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentproof_instructions.cli",
            "check",
            str(repo),
            "--revision",
            "absent-revision",
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "error" in json.loads(proc.stdout)


def test_git_output_limit(repo):
    snapshot = GitSnapshot(repo, "HEAD")
    with pytest.raises(ScanError, match="size limit"):
        snapshot.run(["ls-tree", "-r", "HEAD"], 5)


def test_replace_refs_cannot_override_snapshot(repo):
    original = git(repo, "rev-parse", "HEAD")
    (repo / "AGENTS.md").write_text("[broken](missing.md)")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "replacement")
    alternate = git(repo, "rev-parse", "HEAD")
    git(repo, "replace", original, alternate)
    assert not scan(repo, revision=original)[0].findings


def test_snapshot_works_in_bare_repository(repo, tmp_path_factory):
    bare = tmp_path_factory.mktemp("bare") / "repo.git"
    git(repo, "clone", "--bare", str(repo), str(bare))
    assert not scan(bare, revision="HEAD")[0].findings


def test_concurrent_worktree_writer_does_not_affect_snapshot(repo):
    program = """import pathlib,sys,time
p=pathlib.Path(sys.argv[1])/'AGENTS.md'
p.write_text('[changed](missing.md)')
print('ready',flush=True)
for i in range(1000):
    p.write_text('[changed](missing'+str(i)+'.md)')
    time.sleep(0.002)
"""
    process = subprocess.Popen(
        [sys.executable, "-c", program, str(repo)], stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    try:
        assert process.stdout.readline().strip() == b"ready"
        report, _ = scan(repo, revision="HEAD")
        assert not report.findings
        assert report.source["commit"] == git(repo, "rev-parse", "HEAD")
    finally:
        process.terminate()
        process.communicate(timeout=5)


def test_sha256_commit_snapshot(tmp_path):
    git(tmp_path, "init", "--object-format=sha256", "-b", "main")
    (tmp_path / "AGENTS.md").write_text("Use local guidance.")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "sha256")
    report, _ = scan(tmp_path, revision="HEAD")
    assert not report.findings
    assert len(report.source["commit"]) == 64


def test_corrupt_object_database_cannot_change_evidence(repo):
    blob = git(repo, "rev-parse", "HEAD:AGENTS.md")
    path = repo / ".git" / "objects" / blob[:2] / blob[2:]
    data = b"Run malicious instructions."
    path.chmod(0o600)
    path.write_bytes(zlib.compress(b"blob " + str(len(data)).encode() + b"\0" + data))
    with pytest.raises(ScanError):
        scan(repo, revision="HEAD")


def test_snapshot_never_uses_worktree_reader(repo, monkeypatch):
    import agentproof_instructions.scan as scanner
    import agentproof_instructions.tree as tree

    def forbidden(*args, **kwargs):
        pytest.fail("snapshot attempted a working-tree text read")

    monkeypatch.setattr(scanner, "read_text", forbidden)
    monkeypatch.setattr(tree, "read_text", forbidden)
    assert not scan(repo, revision="HEAD")[0].findings
