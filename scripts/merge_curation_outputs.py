#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Deterministically merge per-paper curated JSON files while preserving `provenance`.

Usage:
    uv run scripts/merge_curation_outputs.py \
        --input-dir curation_outputs \
        --output curation_outputs/aidar_bd_pilot1_biomedical.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def load_records(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("answer"), list):
        return data["answer"]
    raise ValueError(f"Unsupported JSON structure in {path}: expected list or {{'answer': [...]}}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge per-paper verified curation outputs.")
    parser.add_argument("--input-dir", required=True, type=Path, help="Directory with per-paper .json files.")
    parser.add_argument("--output", required=True, type=Path, help="Merged output JSON file path.")
    parser.add_argument(
        "--paper-ids",
        type=Path,
        default=None,
        help="Optional newline-delimited paper_ids.txt file to restrict which per-paper JSON files are merged.",
    )
    parser.add_argument(
        "--summary-out",
        type=Path,
        default=None,
        help="Optional path for aggregated verification summary JSON.",
    )
    args = parser.parse_args()

    input_dir = args.input_dir.resolve()
    output_path = args.output.resolve()
    summary_path = (
        args.summary_out.resolve()
        if args.summary_out is not None
        else output_path.with_suffix(".verification_summary.json")
    )

    allowed_ids: set[str] | None = None
    if args.paper_ids is not None:
        allowed_ids = {
            line.strip()
            for line in args.paper_ids.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }

    merged: list[dict[str, Any]] = []
    source_files: list[str] = []
    per_paper_counts: dict[str, int] = {}

    seen_ids: set[str] = set()
    for json_file in sorted(input_dir.glob("*.json")):
        name = json_file.name
        if (
            json_file.resolve() == output_path
            or json_file.resolve() == summary_path
            or name.endswith(".raw.json")
            or name.endswith(".verification_report.json")
            or name.endswith(".verification_summary.json")
            or name.startswith("aidar_bd_")
        ):
            continue
        if allowed_ids is not None and json_file.stem not in allowed_ids:
            continue

        records = load_records(json_file)
        # Copy records unchanged — never strip or rebuild without `provenance`
        for rec in records:
            if not isinstance(rec, dict) or "provenance" not in rec:
                raise ValueError(f"Record missing mandatory 'provenance' in {json_file}")
            rid = rec.get("record_id")
            if rid is not None:
                if rid in seen_ids:
                    raise ValueError(f"Duplicate record_id {rid!r} detected in {json_file}")
                seen_ids.add(rid)
            merged.append(rec)

        source_files.append(name)
        per_paper_counts[json_file.stem] = len(records)

    # Aggregate verification reports
    total_verified = 0
    total_rejected = 0
    ungrounded_totals: Counter[str] = Counter()
    paper_reports: dict[str, Any] = {}

    for report_file in sorted(input_dir.glob("*.verification_report.json")):
        paper_key = report_file.name.replace(".json.verification_report.json", "")
        if allowed_ids is not None and paper_key not in allowed_ids:
            continue
        rep = json.loads(report_file.read_text(encoding="utf-8"))
        verified_n = int(rep.get("verified_records", 0))
        rejected_n = int(rep.get("rejected_records", 0))
        ungrounded = rep.get("ungrounded_field_counts", {}) or {}
        total_verified += verified_n
        total_rejected += rejected_n
        for field_name, count in ungrounded.items():
            ungrounded_totals[field_name] += int(count)
        paper_reports[paper_key] = {
            "verified_records": verified_n,
            "rejected_records": rejected_n,
            "ungrounded_field_counts": ungrounded,
            "failure_count": len(rep.get("failures", []) or []),
        }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    try:
        rel_out = output_path.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        rel_out = args.output.as_posix()

    summary = {
        "merged_output": rel_out,
        "source_files": source_files,
        "total_records": len(merged),
        "per_paper_record_counts": per_paper_counts,
        "verification_reports_found": len(paper_reports),
        "total_verified_records": total_verified,
        "total_rejected_records": total_rejected,
        "ungrounded_field_counts": dict(ungrounded_totals),
        "per_paper_verification": paper_reports,
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"Merged {len(merged)} records from {len(source_files)} files -> {output_path}\n"
        f"Verification summary ({len(paper_reports)} reports): "
        f"verified={total_verified}, rejected={total_rejected}, "
        f"ungrounded_fields={sum(ungrounded_totals.values())}"
    )


if __name__ == "__main__":
    main()
