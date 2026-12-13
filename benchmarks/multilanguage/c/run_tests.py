"""Compile the C tests and convert their Unity output with Unity's own tool."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--junit", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    unity = Path(os.environ["UNITY_ROOT"])
    cases = json.loads((here.parent / "cases.json").read_text(encoding="utf-8"))["cases"]
    entries = ["static const TestCase cases[] = {"]
    for case in cases:
        values = [f"[{case['id']}]", case["input"]["quantity"], case["input"]["unit_price"],
                  case["expected"]["code"], case["expected"]["total"]]
        entries.append("    {" + ", ".join(json.dumps(value) for value in values) + "},")
    entries.append("};")
    (here / "cases_generated.h").write_text("\n".join(entries) + "\n", encoding="utf-8")
    build = here / "build"
    build.mkdir(exist_ok=True)
    wasi = os.environ.get("C_TEST_TARGET", "native") == "wasi"
    executable = build / ("quote_test.wasm" if wasi else "quote_test.exe")
    target = ["-target", "wasm32-wasi", "-DUNITY_EXCLUDE_SETJMP_H"] if wasi else []
    subprocess.run([
        os.environ["ZIG"], "cc", *target, "-std=c99", "-Wall", "-Wextra", "-I", str(unity / "src"),
        "quote.c", "test_quote.c", str(unity / "src/unity.c"), "-o", str(executable),
    ], cwd=here, check=True)
    command = [os.environ["NODE"], str(here / "run_wasi.cjs"), str(executable)] if wasi else [str(executable)]
    execution = subprocess.run(command, capture_output=True, text=True, check=False)
    print(execution.stdout, end="", flush=True)
    print(execution.stderr, end="", file=sys.stderr, flush=True)
    raw = args.junit.parent / "unity-results"
    raw.mkdir()
    suffix = "testpass" if execution.returncode == 0 else "testfail"
    (raw / f"quote.{suffix}").write_text(execution.stdout, encoding="utf-8")
    subprocess.run([
        sys.executable, "-B", str(unity / "auto/stylize_as_junit.py"), str(raw), "-o", str(args.junit),
    ], check=True)
    return execution.returncode


if __name__ == "__main__":
    sys.exit(main())
