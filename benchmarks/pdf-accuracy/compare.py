"""Compare preserved before/after outputs on the same PDF and known truth."""

import argparse
import csv
import importlib.util
import json
from pathlib import Path

from PIL import Image, ImageChops


SPEC = importlib.util.spec_from_file_location("accuracy_score", Path(__file__).with_name("score.py"))
score = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(score)


def compare(truth_path, before, after):
    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    reports = [json.loads((directory / "reference.conversion.json").read_text(encoding="utf-8"))
               for directory in (before, after)]
    assert all(r["source"]["sha256"] == truth["source_sha256"] for r in reports)
    bodies = [score.page_bodies((directory / "reference.md").read_text(encoding="utf-8"))
              for directory in (before, after)]
    gained_fields, lost_fields, gained_cells, lost_cells = [], [], [], []
    changed_page_images = []
    for page in truth["pages"]:
        number = page["page"]
        old, new = [score.plain_text(pages[number]) for pages in bodies]
        for expected in page["critical_fields"]:
            old_ok, new_ok = [score.contains_exact_field(body, expected) for body in (old, new)]
            item = {"page": number, "expected": expected}
            if old_ok and not new_ok:
                lost_fields.append(item)
            if new_ok and not old_ok:
                gained_fields.append(item)
        old_rows, new_rows = [score.table_rows(pages[number]) for pages in bodies]
        for row in page["table_rows"]:
            values = [score.normalize(v) for v in row["cells"]]
            previous = next((r for r in old_rows if score.normalize(row["key"]) in r), [])
            current = next((r for r in new_rows if score.normalize(row["key"]) in r), [])
            for column, expected in enumerate(values):
                old_ok = column < len(previous) and previous[column] == expected
                new_ok = column < len(current) and current[column] == expected
                item = {"page": number, "row": row["key"], "column": column, "expected": expected}
                if old_ok and not new_ok:
                    lost_cells.append(item)
                if new_ok and not old_ok:
                    gained_cells.append(item)
        paths = [directory / report["pages"][number-1]["page_image"]
                 for directory, report in zip((before, after), reports)]
        with Image.open(paths[0]) as a, Image.open(paths[1]) as b:
            if a.size != b.size or ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox():
                changed_page_images.append(number)
    page_metrics = []
    for directory in (before, after):
        with (directory / "pages.csv").open(encoding="utf-8-sig") as stream:
            page_metrics.append({int(row["page"]): row for row in csv.DictReader(stream)})
    worsened_text = [{"page": n, "before_edit_errors": int(page_metrics[0][n]["edit_errors"]),
                      "after_edit_errors": int(page_metrics[1][n]["edit_errors"])}
                     for n in page_metrics[0] if int(page_metrics[1][n]["edit_errors"]) > int(page_metrics[0][n]["edit_errors"])]
    report = {"source_sha256": truth["source_sha256"], "pages": len(truth["pages"]),
              "gained_fields": gained_fields, "lost_previously_correct_fields": lost_fields,
              "gained_cells": gained_cells, "lost_previously_correct_cells": lost_cells,
              "changed_original_page_images": changed_page_images, "worsened_page_text": worsened_text,
              "no_measured_regressions": not any((lost_fields, lost_cells, changed_page_images, worsened_text)),
              "scope": "Fixed known-truth pages; not proof of zero regression on arbitrary PDFs"}
    (after / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("truth", type=Path)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    compare(args.truth, args.before, args.after)
