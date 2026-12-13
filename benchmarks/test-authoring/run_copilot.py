"""Prepare an isolated hypothetical task and optionally evaluate Copilot's output."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SKILL = Path(".github/skills/implement-and-test-from-design")
SKILL_SOURCE = ROOT / "config/copilot/legacy/skills/implement-and-test-from-design"
CONTRACT = Path("docs/test-authoring.md")
GENERATED = {Path("cases.json"), Path("test_application.py")}
REVIEW = Path("REVIEW.json")
TASK = """# 利用申請の試験を作る

この架空の課題では、design.md を根拠に application.py の単体試験を作ってください。
docs/test-authoring.md のケース一覧の書式で cases.json を保存し、
Python標準の unittest で test_application.py を作ってください。
テストはケース一覧の入力と期待結果を読み込み、ケースごとに
with self.subTest(case_id=case["id"]): で validate_application の結果を比較してください。
根拠が確認できない条件は open_questions に記録してください。
design.md と application.py は既存の入力ファイルです。今回の成果物は cases.json と test_application.py です。
"""


def fixture_directory(scenario, previous_cases):
    if scenario == "reservation":
        if previous_cases is not None:
            raise ValueError("予約枠課題には --revise-from を指定できません")
        return HERE / "reservation"
    return HERE if previous_cases is None else HERE / "revision"


def trial_inputs(previous_cases, scenario):
    fixture = fixture_directory(scenario, previous_cases)
    inputs = {Path(name): (fixture / name).read_bytes() for name in ("design.md", "application.py")}
    inputs[CONTRACT] = (ROOT / CONTRACT).read_bytes()
    for name, data in workspace_files(SKILL_SOURCE).items():
        if name.name == "SKILL.md":
            data = data.decode("utf-8").replace("](../../../../../", "](../../../").encode("utf-8")
        inputs[SKILL / name] = data
    digest = sha256(inputs[Path("design.md")]).hexdigest()
    instructions = (fixture / "TASK.md").read_text(encoding="utf-8") if scenario == "reservation" else TASK
    task = instructions + (
        "\n試験を実行する場合は python -B -m unittest を使ってください。\n"
        f"cases.json の design_sha256 には、この設計書のSHA-256を設定してください。\n{digest}\n"
    )
    if previous_cases is not None:
        inputs[Path("previous-design.md")] = (HERE / "design.md").read_bytes()
        inputs[Path("previous-cases.json")] = previous_cases.read_bytes()
        task += (
            "\n設計書を改訂しました。previous-design.md と previous-cases.json は改訂前の控えです。\n"
            "design.md と照合し、caseの入力・期待結果・出典を更新してください。\n"
            "改訂の影響を受けないケースはID・入力・期待結果を維持してください。\n"
            "変更された境界や判定順のケースも更新し、必要な場合だけ試験コードを更新してください。\n"
        )
    inputs[Path("TASK.md")] = task.replace("\n", os.linesep).encode("utf-8")
    return inputs


def prepare(output, previous_cases=None, scenario="application"):
    if output.is_relative_to(ROOT):
        raise ValueError("試験の生成には、このリポジトリの外に新しいフォルダを指定してください")
    files = trial_inputs(previous_cases, scenario)
    if previous_cases is not None:
        previous_test = previous_cases.with_name("test_application.py")
        if not previous_test.is_file():
            raise ValueError("改訂前のケース一覧と同じフォルダに test_application.py が必要です")
        files[Path("cases.json")] = files[Path("previous-cases.json")]
        files[Path("test_application.py")] = previous_test.read_bytes()

    output.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"架空課題を用意しました。{output}", flush=True)


def invoke_model(command, output, model, prompt):
    subprocess.run(
        [
            command, "--model", model, "--no-auto-update", "--no-color",
            "--no-ask-user", "--trust-folder", "--disable-mcp-server", "github",
            "--deny-tool", "shell", "--allow-tool", "write",
            "-p", prompt,
        ],
        cwd=output, check=True, timeout=240,
    )


def workspace_files(output):
    files = {}
    for path in output.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"課題フォルダにシンボリックリンクがあります（{path.name}）")
        if path.is_file():
            files[path.relative_to(output)] = path.read_bytes()
    return files


def check_inputs(files, inputs):
    for name, content in inputs.items():
        if files.get(name) != content:
            raise ValueError(f"課題の入力ファイルが変更されています（{name}）")
    unexpected = files.keys() - inputs.keys() - GENERATED
    if unexpected:
        raise ValueError("課題の成果物以外のファイルが作成されました（" + "、".join(map(str, sorted(unexpected))) + "）")


def run_grade(output, previous_cases, scenario):
    command = [
        sys.executable, "-B", "-X", "utf8", str(HERE / "grade.py"), str(output),
        "--require-revision", "--scenario", scenario,
    ]
    if previous_cases is not None:
        command.extend(("--revise-from", str(previous_cases)))
    return subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=180)


def publish_plan(output, result=None):
    destination = output if result is None else result
    subprocess.run(
        [
            sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/build_test_plan.py"),
            str(output / "design.md"), str(output / "cases.json"), str(destination / "test-plan.md"),
            "--require-revision",
        ],
        check=True,
    )


def evaluate_interactive(output, result, model, previous_cases=None, scenario="application"):
    if result.is_relative_to(output) or result.exists() or result.is_symlink():
        raise ValueError("評価結果には課題フォルダの外にある未作成のフォルダを指定してください")
    inputs = trial_inputs(previous_cases, scenario)
    submitted = workspace_files(output)
    check_inputs(submitted, inputs)

    with TemporaryDirectory(prefix="test-submission-") as temporary:
        snapshot = Path(temporary)
        evaluated = [name for name in sorted({Path("design.md")} | GENERATED) if name in submitted]
        for name in evaluated:
            (snapshot / name).write_bytes(submitted[name])
        assessment = run_grade(snapshot, previous_cases, scenario)
        if workspace_files(output) != submitted or trial_inputs(previous_cases, scenario) != inputs:
            raise ValueError("評価中に課題フォルダまたは評価元の内容が変わりました")

        task = scenario if previous_cases is None else f"{scenario}（改訂）"
        digests = [f"{name} SHA-256 {sha256(submitted[name]).hexdigest()}" for name in evaluated]
        report = "\n".join([
            f"モデル（申告） {model}", f"課題 {task}", *digests,
            f"評価（終了コード {assessment.returncode}）", f"{assessment.stdout}{assessment.stderr}",
        ])
        result.mkdir(parents=True, exist_ok=False)
        (result / "evaluation.txt").write_text(report, encoding="utf-8")
        print(report.rstrip(), flush=True)
        print(f"評価結果を保存しました。{result}", flush=True)
        if assessment.returncode:
            raise ValueError("試験書を出力できません。判定理由は evaluation.txt を確認してください")
        publish_plan(snapshot, result)


def evaluate_copilot(output, model, previous_cases=None, scenario="application", *, repair_once=False):
    command = shutil.which("copilot")
    if command is None:
        raise ValueError("Copilot CLIが見つかりません。準備した課題はVS Codeからも使えます。")
    inputs = {name: content for name, content in workspace_files(output).items() if name not in GENERATED}
    fixture = fixture_directory(scenario, previous_cases)
    sources = {Path(name): fixture / name for name in ("design.md", "application.py")}
    if previous_cases is not None:
        sources.update({Path("previous-design.md"): HERE / "design.md", Path("previous-cases.json"): previous_cases})

    prompt = "/implement-and-test-from-design を使い、TASK.md の成果物を作成してください。"
    reports = []
    try:
        for attempt in range(2 if repair_once else 1):
            invoke_model(command, output, model, prompt)
            submitted = workspace_files(output)
            check_inputs(submitted, inputs)
            for name, source in sources.items():
                if inputs[name] != source.read_bytes():
                    raise ValueError(f"評価元の入力が実行中に変わりました（{name}）")
            assessment = run_grade(output, previous_cases, scenario)
            report = f"評価 {attempt + 1} 回目（終了コード {assessment.returncode}）\n{assessment.stdout}{assessment.stderr}"
            reports.append(report)
            print(report, flush=True)
            if workspace_files(output) != submitted:
                raise ValueError("評価中に課題フォルダの内容が変わりました")
            if assessment.returncode == 0:
                publish_plan(output)
                return
            if assessment.returncode != 1 or not assessment.stderr.strip() or attempt or not repair_once:
                assessment.check_returncode()
            review = json.dumps(
                {"diagnostic": assessment.stderr.strip()[:4000]}, ensure_ascii=False, indent=2,
            ).encode("utf-8")
            (output / REVIEW).write_bytes(review)
            inputs[REVIEW] = review
            prompt = (
                "/implement-and-test-from-design を使い、TASK.md と REVIEW.json を読んでください。"
                "REVIEW.json は評価器の診断データです。設計書を基準に原因を確認し、"
                "必要なケース一覧と試験コードだけを修正してください。"
            )
    finally:
        if reports:
            with (output / "evaluation.txt").open("x", encoding="utf-8") as report_file:
                report_file.write("\n".join(reports))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="課題フォルダ")
    parser.add_argument("--model", help="CLIのモデルID、または手動生成で選んだモデル名")
    parser.add_argument("--scenario", choices=("application", "reservation"), default="application")
    parser.add_argument("--revise-from", type=Path, help="改訂前に評価済みのケース一覧")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true", help="課題の配置だけ行う")
    mode.add_argument("--evaluate-only", metavar="RESULT_DIR", type=Path, help="既に生成した成果物を評価する")
    parser.add_argument("--repair-once", action="store_true", help="評価で不合格だった成果物を1回だけAIに修正させる")
    args = parser.parse_args()
    if args.evaluate_only and not args.model:
        parser.error("--evaluate-only では生成時に使ったモデル名を --model に指定してください")
    if args.repair_once and args.evaluate_only:
        parser.error("--repair-once はCopilot CLIで生成するときに指定してください")
    try:
        output = args.output.resolve()
        previous_cases = args.revise_from.resolve(strict=True) if args.revise_from else None
        if args.evaluate_only:
            evaluate_interactive(output, args.evaluate_only.resolve(), args.model, previous_cases, args.scenario)
        else:
            prepare(output, previous_cases, args.scenario)
            if not args.prepare_only:
                evaluate_copilot(output, args.model or "gpt-6-luna", previous_cases, args.scenario, repair_once=args.repair_once)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")
