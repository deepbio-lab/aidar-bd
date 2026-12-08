#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "jsonschema>=4.23.0",
# ]
# ///
"""Validate an AIDaR-BD curated dataset and compute its L0-L4 AI Data Readiness Score.

Usage:
    uv run scripts/validate_and_score.py \
        --dataset curation_outputs/aidar_bd_pilot1_biomedical.json \
        --schema schemas/biomedical_surveillance_v1.schema.json \
        --verification-dir curation_outputs \
        --dataset-card pilots/track1_biomedical_amr_dengue/DATASET_CARD.md \
        --report-out pilots/track1_biomedical_amr_dengue/readiness_report.json \
        --export-csv pilots/track1_biomedical_amr_dengue/dataset.csv \
        --export-jsonl pilots/track1_biomedical_amr_dengue/dataset.jsonl
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

PLACEHOLDER_STRINGS = {"n/a", "na", "tbd", "unknown", "none", "null", "mock", "todo", "-"}
CORE_COMPLETENESS_FIELDS = [
    "paper_id",
    "doi",
    "study_domain",
    "pathogen_or_condition",
    "target_feature",
    "metric_type",
    "metric_value",
    "metric_unit",
    "specimen_or_source",
    "assay_or_method",
    "location_site",
    "bangladesh_division",
    "study_period_start_year",
]


def load_records(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("answer"), list):
        return data["answer"]
    raise ValueError(f"Unsupported dataset format in {path}")


def resolve_provenance_file(file_path: str, base_dir: Path) -> Path:
    p = Path(file_path)
    if p.is_absolute():
        return p
    return (base_dir / p).resolve()


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and score an AIDaR-BD dataset.")
    parser.add_argument("--dataset", required=True, type=Path, help="Path to merged dataset JSON.")
    parser.add_argument("--schema", required=True, type=Path, help="Path to JSON Schema.")
    parser.add_argument(
        "--verification-dir",
        type=Path,
        default=None,
        help="Directory containing *.verification_report.json files.",
    )
    parser.add_argument("--dataset-card", type=Path, default=None, help="Path to DATASET_CARD.md.")
    parser.add_argument("--report-out", type=Path, default=None, help="Where to save readiness_report.json.")
    parser.add_argument("--export-csv", type=Path, default=None, help="Optional CSV export path.")
    parser.add_argument("--export-jsonl", type=Path, default=None, help="Optional JSONL export path.")
    parser.add_argument("--repo-root", type=Path, default=Path("."), help="Repository root for resolving relative paths.")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    records = load_records(args.dataset)
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)

    total_records = len(records)
    if total_records == 0:
        raise SystemExit("Dataset contains 0 records; cannot score.")

    # 1. Schema Conformance (25 pts)
    schema_errors: list[dict[str, Any]] = []
    valid_records = 0
    for idx, rec in enumerate(records):
        errs = [f"{'/'.join(str(p) for p in e.path) or '<root>'}: {e.message}" for e in validator.iter_errors(rec)]
        # Additional domain check: percentage values <= 100
        if rec.get("metric_unit") == "%" and isinstance(rec.get("metric_value"), (int, float)):
            if rec["metric_value"] > 100.0:
                errs.append("metric_value: percentage exceeds 100")
        if errs:
            schema_errors.append({"record_index": idx, "record_id": rec.get("record_id"), "errors": errs})
        else:
            valid_records += 1

    schema_score = round(25.0 * (valid_records / total_records), 2)

    # 2. Deterministic Provenance & Grounding (30 pts)
    file_grounded = 0
    missing_files: list[str] = []
    total_non_null_fields = 0
    fields_with_quote = 0
    fields_with_coords = 0

    skip_provenance_keys = {"record_id", "paper_id", "provenance", "notes"}

    for rec in records:
        prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
        fp = prov.get("file_path")
        if isinstance(fp, str) and fp.strip():
            resolved = resolve_provenance_file(fp, repo_root)
            if resolved.exists():
                file_grounded += 1
            else:
                missing_files.append(fp)
        else:
            missing_files.append("<missing file_path>")

        prov_fields = prov.get("fields") if isinstance(prov.get("fields"), dict) else {}
        table_loc = prov.get("table_locator") if isinstance(prov.get("table_locator"), dict) else {}
        cell_coords = table_loc.get("cell_coordinates") if isinstance(table_loc.get("cell_coordinates"), dict) else {}
        rec_source_type = prov.get("source_type")

        for key, val in rec.items():
            if key in skip_provenance_keys or val is None:
                continue
            total_non_null_fields += 1
            f_entry = prov_fields.get(key)
            if isinstance(f_entry, dict) and f_entry.get("target_text"):
                fields_with_quote += 1
                f_source_type = f_entry.get("source_type") or rec_source_type
                if (
                    isinstance(f_entry.get("box"), dict)
                    or key in cell_coords
                    or (f_source_type in {"xml_text", "supplement_text"} and bool(f_entry.get("id")))
                ):
                    fields_with_coords += 1
            elif key in cell_coords:
                fields_with_quote += 1
                fields_with_coords += 1

    file_grounding_ratio = file_grounded / total_records
    quote_ratio = (fields_with_quote / total_non_null_fields) if total_non_null_fields else 0.0
    coord_ratio = (fields_with_coords / total_non_null_fields) if total_non_null_fields else 0.0

    # Check verification reports
    verification_reports = []
    total_rejected = 0
    total_ungrounded_in_reports = 0
    if args.verification_dir and args.verification_dir.exists():
        for rf in sorted(args.verification_dir.glob("*.verification_report.json")):
            rep = json.loads(rf.read_text(encoding="utf-8"))
            verification_reports.append(rf.name)
            total_rejected += int(rep.get("rejected_records", 0))
            total_ungrounded_in_reports += sum(
                int(v) for v in (rep.get("ungrounded_field_counts", {}) or {}).values()
            )

    file_pts = 10.0 * file_grounding_ratio
    quote_pts = 10.0 * quote_ratio
    coord_pts = 8.0 * coord_ratio + (2.0 if verification_reports and total_rejected == 0 else 0.0)
    provenance_score = round(file_pts + quote_pts + coord_pts, 2)

    # 3. Completeness & Null Discipline (15 pts)
    core_filled = 0
    core_total = total_records * len(CORE_COMPLETENESS_FIELDS)
    placeholder_hits: list[str] = []
    for rec in records:
        for f in CORE_COMPLETENESS_FIELDS:
            if rec.get(f) is not None and rec.get(f) != "":
                core_filled += 1
        for k, v in rec.items():
            if k == "provenance":
                continue
            if isinstance(v, str) and v.strip().lower() in PLACEHOLDER_STRINGS:
                placeholder_hits.append(f"{rec.get('record_id')}.{k}={v!r}")

    completeness_ratio = core_filled / core_total if core_total else 0.0
    null_discipline_pts = 5.0 if not placeholder_hits else max(0.0, 5.0 - len(placeholder_hits))
    completeness_score = round(10.0 * completeness_ratio + null_discipline_pts, 2)

    # 4. Interoperability & Metadata Hygiene (15 pts)
    has_doi_ratio = sum(1 for r in records if r.get("doi")) / total_records
    has_license_ratio = sum(1 for r in records if r.get("license")) / total_records
    has_div_ratio = sum(1 for r in records if r.get("bangladesh_division")) / total_records
    has_time_ratio = sum(1 for r in records if r.get("study_period_start_year")) / total_records
    has_onto_or_tax_ratio = (
        sum(1 for r in records if r.get("ncbi_taxon_id") is not None or r.get("ontology_id"))
        / total_records
    )
    interop_score = round(
        3.0 * has_doi_ratio
        + 3.0 * has_license_ratio
        + 3.0 * has_div_ratio
        + 3.0 * has_time_ratio
        + 3.0 * has_onto_or_tax_ratio,
        2,
    )

    # 5. Documentation & Open Reusability (15 pts)
    has_card = bool(args.dataset_card and args.dataset_card.exists())
    has_schema = args.schema.exists()

    # Optional exports
    exported_files: list[str] = []
    if args.export_csv:
        args.export_csv.parent.mkdir(parents=True, exist_ok=True)
        schema_cols = [k for k in schema.get("properties", {}).keys() if k != "provenance"]
        csv_cols = schema_cols + [
            "provenance_paper_id",
            "provenance_source_type",
            "provenance_page_number",
            "provenance_file_path",
        ]
        with args.export_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=csv_cols)
            writer.writeheader()
            for rec in records:
                prov = rec.get("provenance", {}) or {}
                row = {c: rec.get(c) for c in schema_cols}
                row["provenance_paper_id"] = prov.get("paper_id")
                row["provenance_source_type"] = prov.get("source_type")
                row["provenance_page_number"] = prov.get("page_number")
                row["provenance_file_path"] = prov.get("file_path")
                writer.writerow(row)
        exported_files.append(str(args.export_csv))

    if args.export_jsonl:
        args.export_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with args.export_jsonl.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        exported_files.append(str(args.export_jsonl))

    doc_score = (6.0 if has_card else 0.0) + (5.0 if has_schema else 0.0) + (4.0 if exported_files else 0.0)
    total_score = round(schema_score + provenance_score + completeness_score + interop_score + doc_score, 2)

    unique_papers = sorted({str(r.get("paper_id")) for r in records if r.get("paper_id")})
    domains = Counter(r.get("study_domain") for r in records)
    divisions = Counter(r.get("bangladesh_division") for r in records)

    # Maturity Level Determination
    if file_grounding_ratio < 1.0:
        level = "L0"
        level_label = "Non-Compliant (Zero-Mock file violation)"
    elif total_score >= 90 and schema_score == 25.0 and provenance_score >= 27.0 and len(unique_papers) >= 2:
        level = "L4"
        level_label = "Benchmark & Discovery Ready"
    elif total_score >= 80 and provenance_score >= 24.0:
        level = "L3"
        level_label = "Provenance-Verified (AIDaR-BD Standard)"
    elif total_score >= 60 and schema_score >= 20.0:
        level = "L2"
        level_label = "Schema-Normalized"
    elif total_score >= 35:
        level = "L1"
        level_label = "Digitized / Draft"
    else:
        level = "L0"
        level_label = "Unstructured / Non-Compliant"

    report = {
        "dataset_path": str(args.dataset),
        "schema_path": str(args.schema),
        "readiness_level": level,
        "readiness_label": level_label,
        "total_score": total_score,
        "max_score": 100.0,
        "dimension_scores": {
            "schema_conformance": {"score": schema_score, "max": 25.0},
            "deterministic_provenance": {"score": provenance_score, "max": 30.0},
            "completeness_and_null_discipline": {"score": completeness_score, "max": 15.0},
            "interoperability_and_metadata": {"score": interop_score, "max": 15.0},
            "documentation_and_reusability": {"score": doc_score, "max": 15.0},
        },
        "summary_metrics": {
            "total_records": total_records,
            "valid_schema_records": valid_records,
            "unique_papers": unique_papers,
            "paper_count": len(unique_papers),
            "domains": dict(domains),
            "bangladesh_divisions": dict(divisions),
            "file_grounding_rate": round(file_grounding_ratio, 4),
            "field_quote_grounding_rate": round(quote_ratio, 4),
            "field_coordinate_grounding_rate": round(coord_ratio, 4),
            "core_field_completeness_rate": round(completeness_ratio, 4),
            "verification_reports_checked": verification_reports,
            "verification_rejected_records": total_rejected,
            "verification_ungrounded_fields": total_ungrounded_in_reports,
            "placeholder_violations": placeholder_hits,
            "missing_source_files": sorted(set(missing_files)),
            "schema_errors": schema_errors,
            "exported_files": exported_files,
        },
    }

    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"AIDaR-BD Readiness Assessment: {level} ({level_label}) — {total_score}/100\n"
        f"  Schema Conformance:       {schema_score:5.2f} / 25.00 ({valid_records}/{total_records} valid)\n"
        f"  Deterministic Provenance: {provenance_score:5.2f} / 30.00 "
        f"(files={file_grounding_ratio:.0%}, quotes={quote_ratio:.0%}, boxes={coord_ratio:.0%})\n"
        f"  Completeness & Nulls:     {completeness_score:5.2f} / 15.00 ({completeness_ratio:.0%} core filled)\n"
        f"  Interoperability:         {interop_score:5.2f} / 15.00\n"
        f"  Documentation & Exports:  {doc_score:5.2f} / 15.00\n"
        f"  Papers ({len(unique_papers)}): {', '.join(unique_papers)}"
    )


if __name__ == "__main__":
    main()
