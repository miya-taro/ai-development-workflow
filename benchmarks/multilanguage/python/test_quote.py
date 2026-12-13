import json
from pathlib import Path

import pytest

from quote import calculate


CASES = json.loads(Path(__file__).parents[1].joinpath("cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_quote(case):
    assert calculate(**case["input"]) == case["expected"]
