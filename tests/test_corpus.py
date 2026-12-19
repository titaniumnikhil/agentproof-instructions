import json
from pathlib import Path

import pytest

from agentproof_instructions.scan import scan

CASES = json.loads(Path(__file__).with_name("corpus.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_labeled_example(tmp_path, case):
    for relative, content in case["files"].items():
        path = tmp_path / relative
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content, encoding="utf-8")
    report, _ = scan(tmp_path)
    actual = [[f.file, f.line, f.rule, f.severity, f.confidence] for f in report.findings]
    assert actual == case["expected"], case["description"]
