"""Compare the same public PDFs before and after image-region table recovery."""
import argparse
import json
from pathlib import Path

from audit_public import audit, score


def manifest(output):
    return json.loads((output / "reference.conversion.json").read_text(encoding="utf-8"))


def compare_pdf(source, before, after, spec):
    original = audit(source, before, spec["tables"], spec["checks"])
    revised = audit(source, after, spec["tables"], spec["checks"])
    if original["source_sha256"] != spec["sha256"]:
        raise ValueError(f"Reference edition changed: {source}")
    if not all(run["source_unchanged"] and run["page_images_ok"] for run in (original, revised)):
        raise ValueError(f"Original or page image preservation failed: {source}")
    old_md = score.base.page_bodies((before / "reference.md").read_text(encoding="utf-8"))
    new_md = score.base.page_bodies((after / "reference.md").read_text(encoding="utf-8"))
    old_manifest, new_manifest = manifest(before), manifest(after)
    prior_repairs = old_manifest["refinements"]["changes"]
    repairs = [item for item in new_manifest["refinements"]["changes"]
               if item["kind"] == "picture_table_recovered" and item not in prior_repairs]
    repair_pages = {item["page"] for item in repairs}
    # Remove only the recovery block before comparing the original text and image links.
    appendix = "\n\n**画像領域の罫線から復元した表（OCRを含む場合あり・原本と照合）**\n\n"
    changed_body = []
    for number, body in new_md.items():
        if number in repair_pages:
            i = body.rindex(appendix)
            image_index = body.index("\n\n![原資料 ", i)
            body = body[:i] + body[image_index:]
        if old_md[number] != body:
            changed_body.append(number)
    old_assets = {item["path"]: item["sha256"] for item in old_manifest["assets"]}
    new_assets = {item["path"]: item["sha256"] for item in new_manifest["assets"]}
    pages = []
    for left, right in zip(original["selected_pages"], revised["selected_pages"], strict=True):
        missed_before = set(left["missed_check_indices"])
        missed_after = set(right["missed_check_indices"])
        pages.append({"page": left["page"], "expected_tables": left["expected_tables"],
                      "tables_before": left["markdown_tables"], "tables_after": right["markdown_tables"],
                      "checks": left["associations_tested"], "matched_before": left["associations_matched"],
                      "matched_after": right["associations_matched"], "lost_checks": sorted(missed_after-missed_before)})
    return {"source_sha256": original["source_sha256"], "page_count": original["page_count"],
            "seconds_before": original["elapsed_seconds"], "seconds_after": revised["elapsed_seconds"],
            "baseline_body_changed_pages": changed_body, "baseline_assets_identical": old_assets == new_assets,
            "recovered": repairs, "selected_pages": pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cases", type=Path, default=Path(__file__).with_name("public-variety-cases.json"))
    args = parser.parse_args()
    specs = json.loads(args.cases.read_text(encoding="utf-8"))
    results = {name: compare_pdf(args.sources / f"{name}.pdf", args.before / name, args.after / name, spec)
               for name, spec in specs.items()}
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, result in results.items():
        pages = result["selected_pages"]
        counts = [(p["page"], p["tables_before"], p["tables_after"]) for p in pages]
        matched = (sum(p["matched_before"] for p in pages), sum(p["matched_after"] for p in pages),
                   sum(p["checks"] for p in pages))
        print(name, result["page_count"], "tables (page, before, after)", counts, "checks (before, after, total)",
              matched, "new grids", len(result["recovered"]), "preserved assets", result["baseline_assets_identical"],
              "changed original body", result["baseline_body_changed_pages"])


if __name__ == "__main__":
    main()
