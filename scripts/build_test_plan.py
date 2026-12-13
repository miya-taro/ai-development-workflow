"""Check design citations in a case list and render a Markdown test plan."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory


def text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} に文字列を指定してください")
    return value.strip()


def sources(entries, lines, label, required=True):
    if not isinstance(entries, list) or (required and not entries):
        raise ValueError(f"{label} に設計書の行番号と引用を指定してください")
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"{label} の各出典には line と quote が必要です")
        line = entry.get("line")
        quote = text(entry.get("quote"), label)
        if type(line) is not int or not 1 <= line <= len(lines) or quote not in lines[line - 1]:
            raise ValueError(f"{label} の出典が設計書の {line} 行目と一致しません（{quote}）")


def reject_constant(value):
    raise ValueError(f"JSONに使用できない数値です（{value}）")


def validate_coverage(entries, lines, cases, questions):
    if not isinstance(entries, list) or not entries:
        raise ValueError("coverage に試験条件と対応を1件以上指定してください")
    case_lines = {case["id"]: {source["line"] for source in case["sources"]} for case in cases}
    question_lines = {}
    for item in questions:
        question = text(item["question"], "要確認事項")
        question_lines.setdefault(question, set()).update(source["line"] for source in item.get("sources", []))
    conditions = set()
    mapped = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("coverage の条件をオブジェクトで指定してください")
        condition = text(entry.get("condition"), "試験条件")
        if condition in conditions:
            raise ValueError(f"試験条件が重複しています（{condition}）")
        conditions.add(condition)
        sources(entry.get("sources"), lines, condition)
        cited_lines = {source["line"] for source in entry["sources"]}
        choices = entry.keys() & {"case_ids", "question", "reason"}
        if len(choices) != 1:
            raise ValueError(f"{condition} に case_ids、question、reason のいずれか1つを指定してください")
        if "case_ids" in entry:
            ids = entry["case_ids"]
            if not isinstance(ids, list) or not ids or not all(isinstance(key, str) for key in ids):
                raise ValueError(f"{condition} に対応するケースIDの配列を指定してください")
            if len(ids) != len(set(ids)) or set(ids) - case_lines.keys():
                raise ValueError(f"{condition} のケースIDが存在しないか重複しています")
            for key in ids:
                if not cited_lines <= case_lines[key]:
                    raise ValueError(f"{key} に試験条件の出典が不足しています（{condition}）")
            mapped.update(ids)
        elif "question" in entry:
            question = text(entry["question"], condition)
            if question not in question_lines or not cited_lines <= question_lines[question]:
                raise ValueError(f"{condition} に対応する要確認事項と出典がありません")
        else:
            text(entry["reason"], condition)
    if missing := case_lines.keys() - mapped:
        raise ValueError("試験条件に対応付けられていないケースがあります（" + "、".join(sorted(missing)) + "）")


def load_plan(design, cases, *, require_revision=False):
    """Return validated case data with citations checked against the current design."""
    design_bytes = design.read_bytes()
    plan = json.loads(cases.read_text(encoding="utf-8-sig"), parse_constant=reject_constant)
    if not isinstance(plan, dict):
        raise ValueError("ケース一覧の先頭はオブジェクトにしてください")
    revision = plan.get("design_sha256")
    if revision is None:
        if require_revision:
            raise ValueError("対象の設計書のSHA-256を design_sha256 に指定してください")
    elif not isinstance(revision, str) or revision.lower() != sha256(design_bytes).hexdigest():
        raise ValueError("設計書の版がケース一覧と一致しません。変更箇所と期待結果を照合してください")
    lines = design_bytes.decode("utf-8-sig").splitlines()
    for field in ("title", "scope"):
        text(plan.get(field), field)
    confirmed = plan.get("cases")
    if not isinstance(confirmed, list) or not confirmed:
        raise ValueError("cases に確定した試験ケースを1件以上指定してください")

    ids = set()
    for case in confirmed:
        if not isinstance(case, dict):
            raise ValueError("試験ケースをオブジェクトで指定してください")
        text(case.get("id"), "ケースID")
        key = case["id"]
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]*", key) or key in ids:
            raise ValueError(f"試験ケースのIDが無効か重複しています（{key}）")
        ids.add(key)
        text(case.get("scenario"), key)
        sources(case.get("sources"), lines, key)
        if not isinstance(case.get("input"), dict) or "expected" not in case:
            raise ValueError(f"{key} に input オブジェクトと expected を指定してください")

    questions = plan.get("open_questions", [])
    if not isinstance(questions, list):
        raise ValueError("open_questions は配列で指定してください")
    for question in questions:
        if not isinstance(question, dict):
            raise ValueError("要確認事項をオブジェクトで指定してください")
        label = text(question.get("question"), "要確認事項")
        sources(question.get("sources", []), lines, label, required=False)
    if "coverage" in plan:
        validate_coverage(plan["coverage"], lines, confirmed, questions)
    return plan


def cell(value):
    """Render source text and JSON values as literal Markdown cell content."""
    return re.sub(r"""([\\|`*_{}\[\]()<>!@#$~^"'.-])""", r"\\\1", " ".join(value.splitlines()))


def json_value(value):
    return json.dumps(value, ensure_ascii=False)


def describe_input(values):
    literal = {}
    repeated = []
    for key, value in values.items():
        if isinstance(value, str) and len(value) > 32 and value.count(value[0]) == len(value):
            repeated.append(f"{key} は {json_value(value[0])} を {len(value)} 文字")
        else:
            literal[key] = value
    parts = [json_value(literal)] if literal or not repeated else []
    return "、".join(parts + repeated)


def render_plan(design_name, plan):
    lines = [
        f"# {cell(plan['title'])}", "",
        "## 試験ケース", "",
        f"試験対象は{cell(plan['scope'])}。参照した設計書は {cell(design_name)}。",
        "連続する同じ文字は文字と回数で示す。実行に使う入力はケース一覧に記録している。",
    ]
    if revision := plan.get("design_sha256"):
        lines.append(f"設計書の版は {revision[:12].lower()}（SHA-256の先頭12桁）。")
    lines.extend([
        "",
        "| ケースID | 期待結果 | 設計書の根拠 | 観点・入力 |",
        "| --- | --- | --- | --- |",
    ])
    for case in plan["cases"]:
        evidence = "、".join(dict.fromkeys(f"L{source['line']}" for source in case["sources"]))
        values = (
            case["id"],
            json_value(case["expected"]),
            evidence,
            f"{case['scenario']}。入力 {describe_input(case['input'])}",
        )
        lines.append("| " + " | ".join(map(cell, values)) + " |")
    coverage = plan.get("coverage", [])
    if coverage:
        lines.extend((
            "", "## 試験条件の対応", "",
            "条件の抽出範囲とケースの妥当性は設計書と照合する。対象外と要確認の項目を含む。", "",
            "| 設計書の条件 | 対応 | ケースID・理由 | 根拠 |",
            "| --- | --- | --- | --- |",
        ))
        for entry in coverage:
            if "case_ids" in entry:
                status, detail = "試験ケース", "、".join(entry["case_ids"])
            elif "question" in entry:
                status, detail = "要確認", entry["question"]
            else:
                status, detail = "対象外", entry["reason"]
            evidence = "、".join(dict.fromkeys(f"L{source['line']}" for source in entry["sources"]))
            lines.append("| " + " | ".join(map(cell, (entry["condition"], status, detail, evidence))) + " |")
    questions = plan.get("open_questions", [])
    citations = {
        (source["line"], source["quote"])
        for item in [*plan["cases"], *questions, *coverage]
        for source in item.get("sources", [])
    }
    lines.extend((
        "", "## 根拠一覧", "",
        "| 参照元 | 行 | 設計書からの引用 |",
        "| --- | --- | --- |",
    ))
    for line, quote in sorted(citations):
        lines.append(f"| {cell(design_name)} | L{line} | {cell(quote)} |")
    if questions:
        lines.extend(("", "## 要確認", ""))
        for item in questions:
            evidence = "、".join(dict.fromkeys(f"L{source['line']}" for source in item.get("sources", [])))
            note = f"（{evidence}）" if evidence else ""
            lines.append(f"- {cell(item['question'] + note)}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path, help="参照した設計書Markdown")
    parser.add_argument("cases", type=Path, help="試験ケース一覧のJSON")
    parser.add_argument("output", type=Path, help="生成する試験書Markdown")
    parser.add_argument("--require-revision", action="store_true", help="対象の設計書のSHA-256を必須にする")
    args = parser.parse_args()
    try:
        if args.output.resolve() in {args.design.resolve(), args.cases.resolve()}:
            raise ValueError("出力先には入力ファイルと異なるパスを指定してください")
        plan = load_plan(args.design, args.cases, require_revision=args.require_revision)
        rendered = render_plan(args.design.name, plan)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".test-plan-", dir=args.output.parent) as folder:
            temp = Path(folder) / "test-plan.md"
            temp.write_text(rendered, encoding="utf-8", newline="\n")
            temp.replace(args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"試験書を生成しました。{args.output}")


if __name__ == "__main__":
    main()
