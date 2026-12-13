"""Run the project's tests and publish the plan only when its cases pass."""

import argparse
import re
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from build_test_plan import load_plan, render_plan


CASE_MARKER = re.compile(r"\[([A-Z][A-Z0-9_-]*)\]")
COMMAND_PATH = re.compile(r"\{(junit|cases|python)\}")
FAILURE_TAGS = {"failure", "error"}
INCOMPLETE_STATUS = {"disabled", "error", "failed", "failure", "notrun", "skipped", "suppressed"}


def tag_name(element):
    return element.tag.rsplit("}", 1)[-1]


def check_junit(report, case_ids):
    root = ElementTree.parse(report).getroot()
    if tag_name(root) not in {"testsuite", "testsuites"}:
        raise ValueError("JUnit XMLのルート要素は testsuite または testsuites にしてください")

    ids = set(case_ids)
    seen = set()
    problems = []
    for element in root.iter():
        tag = tag_name(element)
        if tag not in {"testcase", "testsuite", "testsuites"}:
            continue
        name = element.get("name", tag)
        child_tags = {tag_name(child) for child in element}
        if child_tags & FAILURE_TAGS:
            problems.append(f"テスト結果に失敗またはエラーがあります（{name}）")
        if tag != "testcase":
            continue
        markers = ids.intersection(CASE_MARKER.findall(name))
        if not markers:
            continue
        if len(markers) > 1:
            problems.append(f"1つのテスト名に複数のケースIDがあります（{name}）")
        statuses = {element.get(key, "").lower() for key in ("status", "result")}
        for case_id in sorted(markers):
            if case_id in seen:
                problems.append(f"同じケースIDの実行結果が複数あります（{case_id}）")
            seen.add(case_id)
            if "skipped" in child_tags or statuses & INCOMPLETE_STATUS:
                problems.append(f"ケースが完了していません（{case_id}）")

    missing = [case_id for case_id in case_ids if case_id not in seen]
    if missing:
        problems.append(f"実行結果がないケースがあります（{', '.join(missing)}）")
    return problems


def verify(design, cases, output, project_dir, command):
    cases = cases.resolve()
    output = output.absolute()
    if output.exists() or output.is_symlink():
        raise ValueError(f"出力先には未作成のフォルダを指定してください（{output}）")

    design_bytes = design.read_bytes()
    case_bytes = cases.read_bytes()
    plan = load_plan(design, cases, require_revision=True)
    case_ids = [case["id"] for case in plan["cases"]]

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".test-run-", dir=output.parent) as folder:
        bundle = Path(folder) / "bundle"
        bundle.mkdir()
        report = bundle / "junit.xml"
        paths = {"junit": str(report), "cases": str(cases), "python": sys.executable}
        test_command = [COMMAND_PATH.sub(lambda match: paths[match[1]], arg) for arg in command]
        # Windows CreateProcess may prefer the base Python directory to PATH.
        # Resolve the user's active environment explicitly before changing cwd.
        if test_command and (executable := shutil.which(test_command[0])):
            test_command[0] = executable
        result = subprocess.run(test_command, cwd=project_dir, check=False)
        problems = []
        if result.returncode:
            problems.append(f"テストコマンドが失敗しました（終了コード {result.returncode}）")
        if report.is_file():
            try:
                problems.extend(check_junit(report, case_ids))
            except ElementTree.ParseError as error:
                problems.append(f"JUnit XMLを読み取れません（{error}）")
        else:
            problems.append("今回のテストでJUnit XMLが生成されませんでした")
        if design.read_bytes() != design_bytes or cases.read_bytes() != case_bytes:
            problems.append("確認中に設計書またはケース一覧が変更されました")
        if problems:
            raise ValueError("\n".join(problems))

        markdown = render_plan(design.name, plan)
        markdown += (
            f"\n## 実行確認\n\n確定した {len(case_ids)} 件のケースはすべて合格。"
            "実行結果は `junit.xml` に記録。\n\n"
            f"ケース一覧のSHA-256は `{sha256(case_bytes).hexdigest()}`。\n"
        )
        (bundle / "test-plan.md").write_text(markdown, encoding="utf-8", newline="\n")
        bundle.rename(output)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        usage="%(prog)s DESIGN CASES OUTPUT [--project-dir DIR] -- TEST_COMMAND ... {junit} ...",
    )
    parser.add_argument("design", type=Path, help="参照した設計書Markdown")
    parser.add_argument("cases", type=Path, help="試験ケース一覧のJSON")
    parser.add_argument("output", type=Path, help="試験書とJUnit XMLを保存する新しいフォルダ")
    parser.add_argument("--project-dir", type=Path, help="テストコマンドの作業フォルダ")

    arguments = sys.argv[1:]
    separator = arguments.index("--") if "--" in arguments else len(arguments)
    args = parser.parse_args(arguments[:separator])
    command = arguments[separator + 1:]
    if not any("{junit}" in arg for arg in command):
        parser.error("-- の後にテストコマンドを指定し、JUnit XMLの出力先を {junit} で渡してください")
    try:
        verify(args.design, args.cases, args.output, args.project_dir, command)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"実行を確認した試験書とJUnit XMLを保存しました。{args.output}")


if __name__ == "__main__":
    main()
