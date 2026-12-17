"""Measure table counts and ordered cell associations on selected PDF pages."""
import argparse
import hashlib
import html
import json
import re
import unicodedata
from pathlib import Path

from markdown_it import MarkdownIt

import score

MINUS_SIGNS = str.maketrans({"−": "-", "–": "-"})


def canonical(value):
    return score.base.normalize(value).translate(MINUS_SIGNS).casefold()


def contains(cell, expected):
    expected = canonical(expected)
    if re.fullmatch(r"[+-]?\d[\d.,]*%?", expected):
        # Several values of the same kind in one cell can be a collapsed column
        # or multiple source rows. A companion share percentage is allowed.
        cell = unicodedata.normalize("NFKC", html.unescape(cell)).translate(MINUS_SIGNS)
        cell = re.sub(r"(?<=\d)[ \t]*([,.])[ \t]*(?=\d)", r"\1", cell)
        tokens = re.findall(r"[+-]?\d+(?:[.,]\d+)*%?", cell)
        comparable = [token for token in tokens if token.endswith("%") == expected.endswith("%")]
        return comparable == [expected]
    return expected in canonical(cell)


def ordered_cells(row, expected):
    remaining = iter(row)
    return all(any(contains(cell, value) for cell in remaining) for value in expected)


def picture_count(body):
    tokens = MarkdownIt().parse(body)
    return sum(token.type == "image" and "/pictures/" in (token.attrGet("src") or "")
               for parent in tokens for token in parent.children or [])


def audit(source, output, selection, checks):
    _, bodies, structural = score.base.bundle_checks(output)
    measurement = json.loads((output / "measurement.json").read_text(encoding="utf-8"))
    manifest = json.loads((output / "reference.conversion.json").read_text(encoding="utf-8"))
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if manifest["source"]["sha256"] != digest or measurement["source_sha256"] != digest:
        raise ValueError("The conversion output does not match this PDF")
    pages = []
    for page, expected in sorted(selection.items(), key=lambda item: int(item[0])):
        body = bodies[int(page)]
        tables = score.tables(body, normalize_cells=False)
        requirements = checks.get(page, [])
        matches = [any(ordered_cells(row, check) for table in tables for row in table)
                   for check in requirements]
        pages.append({"page": int(page), "expected_tables": expected, "markdown_tables": len(tables),
                      "picture_references": picture_count(body),
                      "associations_matched": sum(matches), "associations_tested": len(matches),
                      "missed_check_indices": [index for index, matched in enumerate(matches, 1) if not matched]})
    return {"source_sha256": digest, "page_count": manifest["page_count"], "versions": manifest["versions"],
            "elapsed_seconds": measurement["elapsed_seconds"],
            "peak_process_tree_rss_mib": measurement["peak_process_tree_rss_mib"],
            "source_unchanged": measurement["source_unchanged"],
            "page_images_ok": structural["all_page_sections_present"] and structural["all_asset_hashes_match"]
            and structural["page_images"] == manifest["page_count"], "selected_pages": pages}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("specification", type=Path, help="JSON with 'tables' and 'checks' keyed by PDF page")
    parser.add_argument("--case", help="Read a named specification from the JSON")
    args = parser.parse_args()
    specification = json.loads(args.specification.read_text(encoding="utf-8"))
    if args.case:
        specification = specification[args.case]
    result = audit(args.source, args.output, specification["tables"], specification.get("checks", {}))
    if specification.get("sha256", result["source_sha256"]) != result["source_sha256"]:
        parser.error("This PDF differs from the reference edition")
    print(json.dumps(result, ensure_ascii=False, indent=2))
