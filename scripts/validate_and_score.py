#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "jsonschema>=4.23.0",
# ]
# ///
"""Validate an AIDaR-BD curated dataset and compute its strict v2.0 L0-L4 AI Data Readiness Score.

Dimensions (100 points total):
  1. Schema Conformance (20 pts)
  2. Deterministic Provenance & Portability (30 pts)
  3. Completeness & Null Discipline (15 pts)
  4. Interoperability & Metadata Hygiene (15 pts)
  5. ML/AI Readiness, Reproducibility & Documentation (20 pts)

L4 Gate requires: total >= 90, Schema = 20/20, Provenance >= 27/30 (100% portable paths),
>= 2 source papers, leakage-free splits verified (qc_report.json), typed Parquet, and valid checksums.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

PLACEHOLDER_STRINGS = {"n/a", "na", "tbd", "unknown", "none", "null", "mock", "todo", "-"}

CORE_COMPLETENESS_BY_SCHEMA = {
    "biomedical": [
        "paper_id",
        "doi",
        "license",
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
    ],
    "crop_g2p": [
        "paper_id",
        "doi",
        "license",
        "species",
        "common_name",
        "ncbi_taxon_id",
        "germplasm_or_population",
        "stress_category",
        "association_type",
        "trait_name",
        "genome_assembly",
        "chromosome",
        "location_site",
    ],
}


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


def is_portable_relative_path(file_path: Any) -> bool:
    if not isinstance(file_path, str) or not file_path.strip():
        return False
    if file_path.startswith("/") or file_path.startswith("~") or ":\\" in file_path:
        return False
    if ".." in Path(file_path).parts:
        return False
    return True


def verify_checksums(checksum_file: Path, repo_root: Path) -> tuple[bool, int, list[str]]:
    if not checksum_file.exists():
        return (False, 0, ["checksums.sha256 missing"])
    checked = 0
    errors: list[str] = []
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            errors.append(f"Malformed checksum line: {line}")
            continue
        expected_hash, rel_path = parts[0].strip(), parts[1].strip()
        target = (repo_root / rel_path).resolve()
        if not target.exists():
            errors.append(f"Missing checksummed file: {rel_path}")
            continue
        h = hashlib.sha256()
        with target.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        if h.hexdigest() != expected_hash:
            errors.append(f"Checksum mismatch: {rel_path}")
        checked += 1
    return (checked > 0 and not errors, checked, errors)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and score an AIDaR-BD dataset (v2.0).")
    parser.add_argument("--dataset", required=True, type=Path, help="Path to merged dataset JSON.")
    parser.add_argument("--schema", required=True, type=Path, help="Path to JSON Schema.")
    parser.add_argument("--verification-dir", type=Path, default=None, help="Directory containing *.verification_report.json files.")
    parser.add_argument("--dataset-card", type=Path, default=None, help="Path to DATASET_CARD.md.")
    parser.add_argument("--discovered-sources", type=Path, default=None, help="Path to discovered_sources.json.")
    parser.add_argument("--ml-dir", type=Path, default=None, help="Directory with ML-ready Parquet, qc_report.json, and checksums.sha256.")
    parser.add_argument("--extract-script", type=Path, default=None, help="Path to reproducible extraction script inside repo.")
    parser.add_argument("--report-out", type=Path, default=None, help="Where to save readiness_report.json.")
    parser.add_argument("--export-csv", type=Path, default=None, help="Optional CSV export path.")
    parser.add_argument("--export-jsonl", type=Path, default=None, help="Optional JSONL export path.")
    parser.add_argument("--repo-root", type=Path, default=Path("."), help="Repository root for resolving relative paths.")
    parser.add_argument(
        "--ci-mode",
        action="store_true",
        help="In CI without gitignored data/downloads/, verify file grounding via verification_report.json instead of local PDF/XML existence.",
    )
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    records = load_records(args.dataset)
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)

    total_records = len(records)
    if total_records == 0:
        raise SystemExit("Dataset contains 0 records; cannot score.")

    # 1. Schema Conformance (20 pts)
    schema_errors: list[dict[str, Any]] = []
    valid_records = 0
    for idx, rec in enumerate(records):
        errs = [f"{'/'.join(str(p) for p in e.path) or '<root>'}: {e.message}" for e in validator.iter_errors(rec)]
        if rec.get("metric_unit") == "%" and isinstance(rec.get("metric_value"), (int, float)):
            if rec["metric_value"] > 100.0:
                errs.append("metric_value: percentage exceeds 100")
        if errs:
            schema_errors.append({"record_index": idx, "record_id": rec.get("record_id"), "errors": errs})
        else:
            valid_records += 1

    schema_score = round(20.0 * (valid_records / total_records), 2)

    # 2. Deterministic Provenance & Portability (30 pts)
    unique_papers_set = {str(r.get("paper_id")) for r in records if r.get("paper_id")}
    verification_reports: list[str] = []
    verified_papers_in_reports: set[str] = set()
    total_rejected = 0
    total_ungrounded_in_reports = 0
    if args.verification_dir and args.verification_dir.exists():
        for rf in sorted(args.verification_dir.glob("*.verification_report.json")):
            paper_key = rf.name.replace(".json.verification_report.json", "")
            if unique_papers_set and paper_key not in unique_papers_set:
                continue
            rep = json.loads(rf.read_text(encoding="utf-8"))
            verification_reports.append(rf.name)
            if int(rep.get("verified_records", 0)) > 0 and int(rep.get("rejected_records", 0)) == 0:
                verified_papers_in_reports.add(paper_key)
            total_rejected += int(rep.get("rejected_records", 0))
            total_ungrounded_in_reports += sum(
                int(v) for v in (rep.get("ungrounded_field_counts", {}) or {}).values()
            )

    file_grounded = 0
    portable_path_records = 0
    non_portable_paths: list[str] = []
    missing_files: list[str] = []
    total_non_null_fields = 0
    fields_with_quote = 0
    fields_with_coords = 0
    skip_provenance_keys = {"record_id", "paper_id", "provenance", "notes"}

    for rec in records:
        prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
        fp = prov.get("file_path")
        pid = str(rec.get("paper_id") or "")

        # Portability check (top-level + cross-file fields)
        rec_portable = is_portable_relative_path(fp)
        if not rec_portable and isinstance(fp, str):
            non_portable_paths.append(fp)

        prov_fields = prov.get("fields") if isinstance(prov.get("fields"), dict) else {}
        for f_entry in prov_fields.values():
            if isinstance(f_entry, dict) and isinstance(f_entry.get("file_path"), str):
                if not is_portable_relative_path(f_entry["file_path"]):
                    rec_portable = False
                    non_portable_paths.append(f_entry["file_path"])
        if rec_portable:
            portable_path_records += 1

        # Local file existence (or CI report-backed check)
        if isinstance(fp, str) and fp.strip():
            resolved = resolve_provenance_file(fp, repo_root)
            if resolved.exists():
                file_grounded += 1
            elif args.ci_mode and pid in verified_papers_in_reports:
                file_grounded += 1
            else:
                missing_files.append(fp)
        else:
            missing_files.append("<missing file_path>")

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
                f_table_loc = f_entry.get("table_locator") if isinstance(f_entry.get("table_locator"), dict) else {}
                if (
                    isinstance(f_entry.get("box"), dict)
                    or key in cell_coords
                    or bool(f_table_loc.get("cell_coordinates"))
                    or (f_source_type == "supplement_table" and bool(f_table_loc or table_loc))
                    or (f_source_type in {"xml_text", "supplement_text"} and bool(f_entry.get("id")))
                ):
                    fields_with_coords += 1
            elif key in cell_coords:
                fields_with_quote += 1
                fields_with_coords += 1

    file_grounding_ratio = file_grounded / total_records
    portable_ratio = portable_path_records / total_records
    quote_ratio = (fields_with_quote / total_non_null_fields) if total_non_null_fields else 0.0
    coord_ratio = (fields_with_coords / total_non_null_fields) if total_non_null_fields else 0.0

    file_pts = 8.0 * file_grounding_ratio
    quote_pts = 10.0 * quote_ratio
    coord_pts = 6.0 * coord_ratio + (2.0 if verification_reports and total_rejected == 0 else 0.0)
    portable_pts = 4.0 * portable_ratio
    provenance_score = round(file_pts + quote_pts + coord_pts + portable_pts, 2)

    # 3. Completeness & Null Discipline (15 pts)
    schema_props = set(schema.get("properties", {}).keys())
    if "species" in schema_props and "association_type" in schema_props:
        core_fields = CORE_COMPLETENESS_BY_SCHEMA["crop_g2p"]
    else:
        core_fields = [f for f in CORE_COMPLETENESS_BY_SCHEMA["biomedical"] if f in schema_props]

    core_filled = 0
    core_total = total_records * len(core_fields)
    placeholder_hits: list[str] = []
    for rec in records:
        for f in core_fields:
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
    has_geo_ratio = sum(1 for r in records if r.get("bangladesh_division") or r.get("location_site")) / total_records
    has_context_or_time_ratio = (
        sum(
            1
            for r in records
            if r.get("study_period_start_year") is not None
            or r.get("genome_assembly")
            or r.get("chromosome")
        )
        / total_records
    )
    has_onto_or_tax_ratio = (
        sum(
            1
            for r in records
            if r.get("ncbi_taxon_id") is not None
            or r.get("ontology_id")
            or r.get("crop_ontology_id")
        )
        / total_records
    )
    interop_score = round(
        3.0 * has_doi_ratio
        + 3.0 * has_license_ratio
        + 3.0 * has_geo_ratio
        + 3.0 * has_context_or_time_ratio
        + 3.0 * has_onto_or_tax_ratio,
        2,
    )

    # 5. ML/AI Readiness, Reproducibility & Documentation (20 pts)
    has_card = bool(args.dataset_card and args.dataset_card.exists())
    has_manifest = bool(args.discovered_sources and args.discovered_sources.exists())
    has_schema = args.schema.exists()
    has_extract_script = bool(args.extract_script and args.extract_script.exists())

    # Optional CSV/JSONL exports (if requested directly via validate_and_score)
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
        exported_files.append(args.export_csv.as_posix())

    if args.export_jsonl:
        args.export_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with args.export_jsonl.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        exported_files.append(args.export_jsonl.as_posix())

    # Check ML-ready directory (Parquet, leakage-free QC report, checksums)
    ml_parquet_ok = False
    leakage_free_ok = False
    checksums_ok = False
    checksum_count = 0
    checksum_errors: list[str] = []
    if args.ml_dir and args.ml_dir.exists():
        ml_parquet_ok = all(
            (args.ml_dir / fname).exists()
            for fname in ("observations.parquet", "train.parquet", "val.parquet", "test.parquet", "unique_loci.parquet")
        )
        qc_file = args.ml_dir / "qc_report.json"
        if qc_file.exists():
            qc = json.loads(qc_file.read_text(encoding="utf-8"))
            leakage_free_ok = bool(qc.get("leakage_free_verified")) and int(qc.get("group_overlap_count", 1)) == 0
        checksums_ok, checksum_count, checksum_errors = verify_checksums(args.ml_dir / "checksums.sha256", repo_root)

    doc_pts = (2.0 if has_card else 0.0) + (2.0 if has_manifest else 0.0)
    schema_export_pts = (2.0 if has_schema else 0.0) + (2.0 if (exported_files or ml_parquet_ok) else 0.0)
    ml_ready_pts = (3.0 if ml_parquet_ok else 0.0) + (3.0 if leakage_free_ok else 0.0)
    repro_pts = (3.0 if checksums_ok else 0.0) + (3.0 if has_extract_script else 0.0)
    ml_repro_doc_score = round(doc_pts + schema_export_pts + ml_ready_pts + repro_pts, 2)

    total_score = round(schema_score + provenance_score + completeness_score + interop_score + ml_repro_doc_score, 2)
    unique_papers = sorted(unique_papers_set)

    # Strict v2.0 Maturity Level Determination
    if file_grounding_ratio < 1.0:
        level = "L0"
        level_label = "Non-Compliant (Zero-Mock file violation)"
    elif (
        total_score >= 90
        and schema_score == 20.0
        and provenance_score >= 27.0
        and portable_ratio == 1.0
        and len(unique_papers) >= 2
        and ml_parquet_ok
        and leakage_free_ok
        and checksums_ok
    ):
        level = "L4"
        level_label = "AI/ML & Discovery Ready (Strict v2.0)"
    elif total_score >= 75 and provenance_score >= 22.0:
        level = "L3"
        level_label = "Provenance-Verified (Tabular Ready)"
    elif total_score >= 55 and schema_score >= 16.0:
        level = "L2"
        level_label = "Schema-Normalized"
    elif total_score >= 30:
        level = "L1"
        level_label = "Digitized / Draft"
    else:
        level = "L0"
        level_label = "Unstructured / Non-Compliant"

    report = {
        "rubric_version": "2.0",
        "dataset_path": args.dataset.as_posix(),
        "schema_path": args.schema.as_posix(),
        "readiness_level": level,
        "readiness_label": level_label,
        "total_score": total_score,
        "max_score": 100.0,
        "dimension_scores": {
            "schema_conformance": {"score": schema_score, "max": 20.0},
            "deterministic_provenance_and_portability": {"score": provenance_score, "max": 30.0},
            "completeness_and_null_discipline": {"score": completeness_score, "max": 15.0},
            "interoperability_and_metadata": {"score": interop_score, "max": 15.0},
            "ml_readiness_reproducibility_and_docs": {"score": ml_repro_doc_score, "max": 20.0},
        },
        "summary_metrics": {
            "total_records": total_records,
            "valid_schema_records": valid_records,
            "unique_papers": unique_papers,
            "paper_count": len(unique_papers),
            "file_grounding_rate": round(file_grounding_ratio, 4),
            "portable_path_rate": round(portable_ratio, 4),
            "field_quote_grounding_rate": round(quote_ratio, 4),
            "field_coordinate_grounding_rate": round(coord_ratio, 4),
            "core_field_completeness_rate": round(completeness_ratio, 4),
            "verification_reports_checked": verification_reports,
            "verification_rejected_records": total_rejected,
            "verification_ungrounded_fields": total_ungrounded_in_reports,
            "ml_parquet_ready": ml_parquet_ok,
            "leakage_free_splits_verified": leakage_free_ok,
            "checksums_verified": checksums_ok,
            "checksums_file_count": checksum_count,
            "checksum_errors": checksum_errors,
            "reproducible_extractor_present": has_extract_script,
            "discovered_sources_present": has_manifest,
            "dataset_card_present": has_card,
            "placeholder_violations": placeholder_hits,
            "non_portable_paths": sorted(set(non_portable_paths))[:10],
            "missing_source_files": sorted(set(missing_files))[:10],
            "schema_errors": schema_errors[:10],
        },
    }

    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"AIDaR-BD Readiness Assessment (v2.0): {level} ({level_label}) — {total_score}/100\n"
        f"  Schema Conformance:             {schema_score:5.2f} / 20.00 ({valid_records}/{total_records} valid)\n"
        f"  Provenance & Portability:       {provenance_score:5.2f} / 30.00 "
        f"(files={file_grounding_ratio:.0%}, quotes={quote_ratio:.0%}, coords={coord_ratio:.0%}, portable={portable_ratio:.0%})\n"
        f"  Completeness & Nulls:           {completeness_score:5.2f} / 15.00 ({completeness_ratio:.0%} core filled)\n"
        f"  Interoperability & Metadata:    {interop_score:5.2f} / 15.00\n"
        f"  ML Readiness, Repro & Docs:     {ml_repro_doc_score:5.2f} / 20.00 "
        f"(parquet={ml_parquet_ok}, splits={leakage_free_ok}, sha256={checksums_ok}, extractor={has_extract_script})\n"
        f"  Papers ({len(unique_papers)}): {', '.join(unique_papers)}"
    )


if __name__ == "__main__":
    main()
