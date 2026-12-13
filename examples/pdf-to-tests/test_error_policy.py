"""The case data also supplies the published test plan."""
import json
from pathlib import Path

import pytest

from error_policy import error_policy


CASES = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[f"[{case['id']}]" for case in CASES])
def test_guidance(case):
    assert error_policy(**case["input"]) == case["expected"]
