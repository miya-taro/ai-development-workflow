"""Verify the same design with C, pytest, PHPUnit, Node.js and a browser."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FAMILIES = ("c", "python", "php", "javascript", "browser")
SOURCE = {"c": "c/quote.c", "python": "python/quote.py", "php": "php/quote.php",
          "javascript": "web/quote.mjs", "browser": "web/quote.mjs"}
MUTATIONS = {
    "quantity-boundary": ("quantity > 10", "quantity >= 10"),
    "price-boundary": ("unit_price > 10000", "unit_price >= 10000"),
    "total-boundary": ("total > 50000", "total >= 50000"),
    "wrong-calculation": (" * ", " + "),
}


def command_for(family, tools, node):
    if family == "c":
        return [sys.executable, "-B", "c/run_tests.py", "--junit", "{junit}"]
    if family == "python":
        return [sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                "python/test_quote.py", "--junitxml={junit}"]
    if family == "php":
        return [str(tools / "php/php.exe"), "-n", "-d", f"extension_dir={tools / 'php/ext'}",
                "-d", "extension=mbstring", str(tools / "phpunit.phar"), "--no-configuration",
                "--do-not-cache-result", "--log-junit", "{junit}", "php/QuoteTest.php"]
    if family == "javascript":
        return [node, "--test", "--test-reporter=junit", "--test-reporter-destination={junit}", "web/quote.test.mjs"]
    return [sys.executable, "-B", "web/run_browser.py", "--junit", "{junit}"]


def run_trial(family, variant, output, tools, node, environment):
    name = f"{family}-{variant}"
    workspace = output / "workspaces" / name
    workspace.mkdir(parents=True)
    for filename in ("design.md", "cases.json", "browser-cases.json"):
        shutil.copyfile(HERE / filename, workspace / filename)
    folder = "web" if family in {"javascript", "browser"} else family
    shutil.copytree(HERE / folder, workspace / folder, ignore=shutil.ignore_patterns("__pycache__", "build", "cases_generated.h"))
    plan_name = "browser-cases.json" if family == "browser" else "cases.json"
    if variant in MUTATIONS:
        original, replacement = MUTATIONS[variant]
        source = workspace / SOURCE[family]
        content = source.read_text(encoding="utf-8")
        if content.count(original) != 1:
            raise ValueError(f"Cannot identify mutation {name}")
        source.write_text(content.replace(original, replacement), encoding="utf-8")
    elif variant in {"changed-input", "changed-expected"}:
        plan_path = workspace / plan_name
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        if variant == "changed-input":
            plan["cases"][0]["input"]["quantity"] = 2
        else:
            plan["cases"][0]["expected"]["total"] = 1001
        plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    elif variant == "wrong-background":
        source = workspace / "web/style.css"
        source.write_text(source.read_text(encoding="utf-8").replace("background: white", "background: black"), encoding="utf-8")
    elif variant == "overflow":
        source = workspace / "web/style.css"
        source.write_text(source.read_text(encoding="utf-8") + "\nmain { min-width: 700px; }\n", encoding="utf-8")
    destination = output / "results" / name
    command = [
        sys.executable, "-B", "-X", "utf8", str(REPO / "scripts/verify_test_plan.py"),
        str(workspace / "design.md"), str(workspace / plan_name), str(destination),
        "--project-dir", str(workspace), "--", *command_for(family, tools, node),
    ]
    execution = subprocess.run(command, env=environment, capture_output=True, encoding="utf-8", errors="replace", timeout=240)
    log = execution.stdout + execution.stderr
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.with_suffix(".log").write_text(log, encoding="utf-8")
    expected = variant == "baseline"
    if expected:
        if execution.returncode:
            raise ValueError(f"{name} failed. See {destination.with_suffix('.log')}\n{log[-3500:]}")
        results = list(ElementTree.parse(destination / "junit.xml").iter("testcase"))
        count = len(json.loads((workspace / plan_name).read_text(encoding="utf-8"))["cases"])
        if len(results) != count:
            raise ValueError(f"Unexpected case count for {name}: {len(results)} instead of {count}")
    elif execution.returncode == 0 or destination.exists() or "テスト結果に失敗またはエラー" not in log:
        raise ValueError(f"{name} did not produce a rejected assertion failure.\n{log[-3500:]}")
    print(f"{name}: {'accepted' if expected else 'defect detected, plan withheld'}", flush=True)
    return {"family": family, "variant": variant, "returncode": execution.returncode,
            "accepted": expected, "log": str(destination.with_suffix('.log'))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--family", choices=FAMILIES, action="append")
    parser.add_argument("--c-target", choices=("native", "wasi"), default="native")
    args = parser.parse_args()
    output = args.output.resolve()
    tools = args.tools.resolve()
    output.mkdir(parents=True, exist_ok=False)
    families = list(dict.fromkeys(args.family or FAMILIES))
    node = shutil.which("node") or ""
    environment = {
        **os.environ,
        "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
    }
    if "c" in families:
        zig = next((tools / "zig").glob("*/zig.exe"))
        environment.update({
            "UNITY_ROOT": str(tools / "unity"), "ZIG": str(zig),
            "C_TEST_TARGET": args.c_target,
            "ZIG_GLOBAL_CACHE_DIR": os.environ.get("ZIG_GLOBAL_CACHE_DIR", str(tools / "cache/zig")),
        })
    if {"javascript", "browser"}.intersection(families) or ("c" in families and args.c_target == "wasi"):
        if not node:
            raise ValueError("この試験にはNode.jsが必要です")
        environment["NODE"] = node
    if "browser" in families:
        environment.update({
            "NODE_PATH": str(tools / "node_modules"),
            "PLAYWRIGHT_CLI": str(tools / "node_modules/@playwright/test/cli.js"),
        })
    observations = []
    for family in families:
        variants = ["baseline", *MUTATIONS, "changed-input", "changed-expected"]
        if family == "browser":
            variants.extend(("wrong-background", "overflow"))
        for variant in variants:
            observations.append(run_trial(family, variant, output, tools, node, environment))
            (output / "results.json").write_text(json.dumps(observations, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
