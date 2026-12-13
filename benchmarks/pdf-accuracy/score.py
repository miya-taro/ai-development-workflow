"""Score known-truth fixtures separately from native-layer coverage proxies."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import html
import importlib.util
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt
from PIL import Image


ROOT = Path(__file__).resolve().parents[2]


def normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", html.unescape(text)))


def contains_exact_field(actual, expected):
    expected = normalize(expected)
    actual = unicodedata.normalize("NFKC", html.unescape(actual))
    prefix = r"(?<![\d.,:+-])" if expected[:1].isdigit() else ""
    suffix = r"(?![\d.,:])" if expected[-1:].isdigit() else ""
    expression = re.escape(expected[:1])
    for previous, current in zip(expected, expected[1:]):
        # Preserve numeric token boundaries while tolerating wrapped Japanese.
        if not (previous in "0123456789.,:" and current in "0123456789.,:"):
            expression += r"\s*"
        expression += re.escape(current)
    return re.search(prefix + expression + suffix, actual) is not None


def plain_text(markdown):
    output = []

    def visit(token):
        if token.type == "image":
            return
        if token.type in {"text", "code_inline", "code_block", "fence"}:
            output.append(token.content)
        else:
            for child in token.children or []:
                visit(child)

    for token in MarkdownIt("commonmark").enable("table").parse(markdown):
        visit(token)
    return "\n".join(output)


def page_bodies(markdown):
    matches = list(re.finditer(r"^## 原資料 (\d+)ページ\s*$", markdown, re.M))
    return {int(m.group(1)): markdown[m.end():matches[i+1].start() if i+1 < len(matches) else len(markdown)]
            for i, m in enumerate(matches)}


def table_rows(markdown):
    rows = []
    for line in markdown.splitlines():
        if line.startswith("|") and not re.fullmatch(r"[|\s:-]+", line):
            rows.append([normalize(cell) for cell in line.strip().strip("|").split("|")])
    return rows


def number_tokens(text):
    return Counter(re.findall(r"\d+(?:[.,]\d+)*", unicodedata.normalize("NFKC", html.unescape(text))))


def column_headings_follow_columns(text, markers):
    left = [text.find(normalize(m)) for m in markers if m.startswith("L")]
    right = [text.find(normalize(m)) for m in markers if m.startswith("R")]
    if not left or not right or min(left + right) < 0:
        return False
    return 0 <= text.find("入力条件") < left[0] <= left[-1] < text.find("エラー処理") < right[0]


def distance(left, right):
    # Exact Levenshtein distance, with equal edges removed first.
    start = 0
    while start < min(len(left), len(right)) and left[start] == right[start]:
        start += 1
    left, right = left[start:], right[start:]
    end = 0
    while end < min(len(left), len(right)) and left[-1-end] == right[-1-end]:
        end += 1
    if end:
        left, right = left[:-end], right[:-end]
    if len(left) > len(right):
        left, right = right, left
    previous = list(range(len(left) + 1))
    for j, b in enumerate(right, 1):
        current = [j]
        for i, a in enumerate(left, 1):
            current.append(min(current[-1]+1, previous[i]+1, previous[i-1]+(a != b)))
        previous = current
    return previous[-1]


def bundle_checks(output):
    markdown = (output / "reference.md").read_text(encoding="utf-8")
    manifest = json.loads((output / "reference.conversion.json").read_text(encoding="utf-8"))
    spec = importlib.util.spec_from_file_location("convert_pdf", ROOT / "scripts/convert_pdf.py")
    converter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(converter)
    images = converter.validate_image_links(markdown, output, output / "reference_assets")
    for path in images:
        with Image.open(path) as image:
            image.verify()
    bodies = page_bodies(markdown)
    checks = {"page_sections": len(bodies), "page_count": manifest["page_count"],
              "all_page_sections_present": sorted(bodies) == list(range(1, manifest["page_count"]+1)),
              "valid_image_references": len(images),
              "page_images": sum(p.parent.name == "pages" for p in images),
              "figure_image_references": sum(p.parent.name == "pictures" for p in images),
              "detected_pictures": manifest["detected_pictures"],
              "detected_tables": manifest["detected_tables"],
              "all_asset_hashes_match": all(hashlib.sha256((output / item["path"]).read_bytes()).hexdigest()
                                             == item["sha256"] for item in manifest["assets"]),
              "page_warnings": [p for p in manifest["pages"] if p["warnings"]]}
    return markdown, bodies, checks


def write_rows(output, name, rows):
    with (output / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def synthetic(truth_path, output):
    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    _, bodies, structural = bundle_checks(output)
    manifest = json.loads((output / "reference.conversion.json").read_text(encoding="utf-8"))
    if truth["source_sha256"] != manifest["source"]["sha256"]:
        raise ValueError("Fixture truth does not belong to the converted source PDF")
    per_page = []
    all_failures = []
    categories = defaultdict(lambda: Counter())
    for expected in truth["pages"]:
        number = expected["page"]
        body = bodies.get(number, "")
        actual_plain = plain_text(body)
        actual = normalize(actual_plain)
        reference = normalize("\n".join(expected["expected_lines"]))
        error_count = distance(reference, actual)
        failed_fields = [value for value in expected["critical_fields"] if not contains_exact_field(actual_plain, value)]
        rows = table_rows(body)
        cells_total = cells_correct = matched_rows = 0
        failed_rows = []
        for row in expected["table_rows"]:
            values = [normalize(v) for v in row["cells"]]
            found = next((candidate for candidate in rows if normalize(row["key"]) in candidate), [])
            correct = sum(a == b for a, b in zip(values, found))
            cells_correct += correct
            cells_total += len(values)
            matched_rows += int(found == values)
            if found != values:
                failed_rows.append({"key": row["key"], "expected": values, "actual": found})
        markers = expected["order_markers"]
        positions = [actual.find(normalize(marker)) for marker in markers]
        order_ok = int(bool(markers) and all(p >= 0 for p in positions) and positions == sorted(positions))
        heading_cases = int(expected["category"] == "two_columns")
        heading_ok = int(heading_cases and column_headings_follow_columns(actual, markers))
        row = {"page": number, "category": expected["category"], "expected_characters": len(reference),
               "edit_errors": error_count, "cer": round(error_count/max(1, len(reference)), 5),
               "critical_total": len(expected["critical_fields"]),
               "critical_correct": len(expected["critical_fields"])-len(failed_fields),
               "table_cells_total": cells_total, "table_cells_correct": cells_correct,
               "table_rows_total": len(expected["table_rows"]), "table_rows_exact": matched_rows,
               "order_cases": int(bool(markers)), "order_correct": order_ok,
               "column_heading_cases": heading_cases, "column_headings_correct": heading_ok}
        per_page.append(row)
        categories[expected["category"]].update({k: v for k, v in row.items()
                                                if k not in {"page", "category", "cer"}})
        if failed_fields or failed_rows or (markers and not order_ok) or row["cer"] > 0.01:
            all_failures.append({"page": number, "category": expected["category"], "cer": row["cer"],
                                 "missing_critical_fields": failed_fields, "table_errors": failed_rows,
                                 "reading_order_ok": bool(order_ok) if markers else None})
    summaries = []
    for category, counts in categories.items():
        summaries.append({"category": category, "pages": sum(p["category"] == category for p in per_page),
                          "character_error_rate": round(counts["edit_errors"]/max(1, counts["expected_characters"]), 5),
                          "critical_correct": counts["critical_correct"], "critical_total": counts["critical_total"],
                          "table_cells_correct": counts["table_cells_correct"], "table_cells_total": counts["table_cells_total"],
                          "table_rows_exact": counts["table_rows_exact"], "table_rows_total": counts["table_rows_total"],
                          "reading_order_correct": counts["order_correct"], "reading_order_total": counts["order_cases"],
                          "column_headings_correct": counts["column_headings_correct"],
                          "column_heading_cases": counts["column_heading_cases"]})
    gates = {"structure": structural["all_page_sections_present"] and structural["page_images"] == truth["page_count"]
                          and structural["all_asset_hashes_match"],
             "critical_fields_each_condition": all(c["critical_correct"] == c["critical_total"] for c in summaries),
             "table_cells_each_condition": all(c["table_cells_correct"]/c["table_cells_total"] >= 0.99
                                                for c in summaries if c["table_cells_total"]),
             "column_order_and_headings": all(c["reading_order_correct"] == c["reading_order_total"]
                                               and c["column_headings_correct"] == c["column_heading_cases"] for c in summaries),
             "page_text_cer_each_condition": all(c["character_error_rate"] <= 0.01 for c in summaries)}
    report = {"kind": "known_truth", "scope": f"{truth['page_count']} synthetic pages; not an estimate for all real PDFs",
              "quality_pass": all(gates.values()), "quality_gates": gates,
              "criteria": truth["criteria"], "structural_checks": structural,
              "categories": summaries, "failures": all_failures,
              "normalization": truth["normalization"],
              "cer_note": "Exact character edit distance on page text in expected reading order; table header repetition and reordering also count as errors."}
    (output / "accuracy.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    write_rows(output, "pages.csv", per_page)
    print(json.dumps({"structure": structural, "categories": summaries}, ensure_ascii=False, indent=2))


PUBLIC_FACTS = {
    29: ["92項目", "数ヶ月以内に再開", "一週間以内に再開", "3日以内に再開"],
    30: ["24時間以上", "24時間未満", "2時間未満", "60分未満", "10分未満", "60秒未満"],
    40: ["6時間以内に復旧", "12時間以内に復旧"],
    61: ["92項目", "238項目", "16項目"],
    62: ["60分目標", "レベル1"],
    65: ["1ヶ月前", "半年に1回"],
    66: ["99.999%", "99.99%", "99.00%", "2時間以内", "12時間以内", "1営業日以内", "10年以上", "7年", "3年"],
}
PUBLIC_ROWS = {
    30: [("サービス切替時間", ["24時間以上", "24時間未満", "2時間未満", "60分未満", "10分未満", "60秒未満"])],
    65: [("時刻同期", ["外部標準時間サーバ"]), ("計画停止", ["1ヶ月前"]), ("定期保守頻度", ["半年に1回"])],
    66: [("RTO", ["2時間以内", "12時間以内", "1営業日以内"]),
         ("稼働率", ["99.999%", "99.99%", "99.00%"]), ("ライフサイクル期間", ["10年以上", "7年", "3年"])],
}


def public(baseline_path, output):
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    _, bodies, structural = bundle_checks(output)
    manifest = json.loads((output / "reference.conversion.json").read_text(encoding="utf-8"))
    if baseline["sha256"] != manifest["source"]["sha256"]:
        raise ValueError("Native-layer baseline does not belong to the converted source PDF")
    page_rows = []
    for page in baseline["pages"]:
        source = normalize(page["text"])
        actual = normalize(plain_text(bodies.get(page["page"], "")))
        # This deliberately ignores order. It is a loss-detection proxy, NOT OCR accuracy.
        expected_chars = Counter(c for c in source if c.isalnum())
        actual_chars = Counter(c for c in actual if c.isalnum())
        # Preserve token boundaries: removing whitespace first concatenates
        # page numbers, years and adjacent table cells into invented numbers.
        expected_numbers = number_tokens(page["text"])
        actual_numbers = number_tokens(plain_text(bodies.get(page["page"], "")))
        page_rows.append({"page": page["page"], "source_characters": expected_chars.total(),
                          "recovered_characters": (expected_chars & actual_chars).total(),
                          "native_character_multiset_recall": round((expected_chars & actual_chars).total()/max(1, expected_chars.total()), 5),
                          "source_number_tokens": expected_numbers.total(),
                          "recovered_number_tokens": (expected_numbers & actual_numbers).total()})
    facts = []
    for number, values in PUBLIC_FACTS.items():
        actual = plain_text(bodies[number])
        original = normalize(baseline["pages"][number-1]["text"])
        for value in values:
            assert normalize(value) in original, (number, value, "not in source baseline")
            facts.append({"page": number, "expected": value, "found": contains_exact_field(actual, value)})
    associations = []
    for number, expected_rows in PUBLIC_ROWS.items():
        rows = table_rows(bodies[number])
        for key, values in expected_rows:
            candidates = ["".join(row) for row in rows if normalize(key) in "".join(row)]
            matched = any(all(normalize(value) in row for value in values)
                          and [row.find(normalize(value)) for value in values] == sorted(row.find(normalize(value)) for value in values)
                          for row in candidates)
            associations.append({"page": number, "key": key, "values": values, "same_row_and_order": matched})
    chars = sum(p["source_characters"] for p in page_rows)
    recovered = sum(p["recovered_characters"] for p in page_rows)
    numbers = sum(p["source_number_tokens"] for p in page_rows)
    recovered_numbers = sum(p["recovered_number_tokens"] for p in page_rows)
    report = {"kind": "public_native_layer_proxy", "source_url": baseline["url"],
              "full_document_quality_pass": None,
              "all_spot_checks_passed": all(p["found"] for p in facts) and all(p["same_row_and_order"] for p in associations),
              "source_sha256": baseline["sha256"], "structural_checks": structural,
              "native_character_multiset_recall": round(recovered/max(1, chars), 5),
              "native_number_token_recall": round(recovered_numbers/max(1, numbers), 5),
              "source_characters": chars, "recovered_characters": recovered,
              "source_number_tokens": numbers, "recovered_number_tokens": recovered_numbers,
              "spot_facts_correct": sum(p["found"] for p in facts), "spot_facts_total": len(facts),
              "spot_facts": facts, "table_associations": associations,
              "limitations": ["Native PDF text layer is not independent ground truth for image text.",
                              "Character multiset recall ignores reading order and can hide substitutions or duplicates.",
                              "Spot checks do not establish full-document semantic correctness."]}
    (output / "accuracy.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    write_rows(output, "pages.csv", page_rows)
    print(json.dumps({k: v for k, v in report.items() if k not in {"spot_facts", "table_associations", "limitations"}}, ensure_ascii=False, indent=2))
    print("Missing spot facts:", [p for p in facts if not p["found"]])
    print("Table associations:", json.dumps(associations, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("synthetic", "public"))
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    (synthetic if args.kind == "synthetic" else public)(args.baseline, args.output)
