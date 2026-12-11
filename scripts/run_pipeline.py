#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "jsonschema>=4.23.0",
# ]
# ///
"""Single-command reproducible pipeline runner for any AIDaR-BD track config.

Executes 6 fail-fast deterministic stages:
  1. Validate discovered_sources.json manifest against discovered_sources.schema.json
  2. Normalize provenance file_path entries to portable repo-relative POSIX paths
  3. Deterministically merge verified per-paper outputs + aggregate verification reports
  4. Build leakage-free grouped ML splits, deduplicated unique-locus view, Parquet/CSV/JSONL, and SHA-256 checksums
  5. Run strict v2.0 L0-L4 validation & readiness scoring
  6. Run cross-format integrity verification (JSON == CSV, exact 1-to-1 F1 = 1.0000)

Usage:
    uv run scripts/run_pipeline.py --config configs/track2_crop_g2p.json
    uv run scripts/run_pipeline.py --config configs/track1_biomedical.json --ci-mode
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator


def run_step(label: str, cmd: list[str], cwd: Path) -> None:
    print(f"\n=== [{label}] ===")
    print("+", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(cwd))
    if res.returncode != 0:
        raise SystemExit(f"Pipeline failed at stage [{label}] with exit code {res.returncode}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run end-to-end AIDaR-BD reproducible pipeline.")
    parser.add_argument("--config", required=True, type=Path, help="Path to track config JSON (e.g. configs/track2_crop_g2p.json).")
    parser.add_argument("--ci-mode", action="store_true", help="Pass --ci-mode to validate_and_score.py (for CI without gitignored downloads).")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    cfg = json.loads((repo_root / args.config).read_text(encoding="utf-8"))

    # Stage 1: Validate discovered_sources.json
    print(f"\n=== [Stage 1/6: Validate Discovery Manifest ({cfg['track_id']})] ===")
    ds_schema = json.loads((repo_root / cfg["discovered_sources_schema"]).read_text(encoding="utf-8"))
    ds_data = json.loads((repo_root / cfg["discovered_sources_file"]).read_text(encoding="utf-8"))
    errs = list(Draft202012Validator(ds_schema).iter_errors(ds_data))
    if errs:
        for e in errs:
            print(f"Manifest validation error: {e.message}", file=sys.stderr)
        raise SystemExit(1)
    print(f"Validated {cfg['discovered_sources_file']} ({len(ds_data.get('sources', []))} screened sources).")

    # Stage 2: Normalize provenance paths to repo-relative POSIX
    run_step(
        "Stage 2/6: Normalize Provenance Paths",
        [
            "uv", "run", "scripts/normalize_provenance_paths.py",
            "--input-dir", cfg["curation_outputs_dir"],
            "--paper-ids", cfg["paper_ids_file"],
            "--repo-root", ".",
        ],
        repo_root,
    )

    # Stage 3: Deterministic merge & verification summary aggregation
    run_step(
        "Stage 3/6: Merge Per-Paper Verified Outputs",
        [
            "uv", "run", "scripts/merge_curation_outputs.py",
            "--input-dir", cfg["curation_outputs_dir"],
            "--paper-ids", cfg["paper_ids_file"],
            "--output", cfg["merged_output"],
        ],
        repo_root,
    )

    # Stage 4: Leakage-free ML preprocessing, Parquet, CSV, JSONL, QC & SHA-256 checksums
    run_step(
        "Stage 4/6: Build Leakage-Free ML/Parquet Artifacts & Checksums",
        [
            "uv", "run", "scripts/prepare_ml_dataset.py",
            "--dataset", cfg["merged_output"],
            "--schema", cfg["schema_file"],
            "--output-dir", cfg["ml_ready_dir"],
            "--split-group-fields", ",".join(cfg["split_group_fields"]),
            "--dedup-key-fields", ",".join(cfg["dedup_key_fields"]),
            "--export-csv", cfg["export_csv"],
            "--export-jsonl", cfg["export_jsonl"],
            "--seed", str(cfg.get("seed", 42)),
        ],
        repo_root,
    )

    # Stage 5: Strict v2.0 L0-L4 validation & scoring
    val_cmd = [
        "uv", "run", "scripts/validate_and_score.py",
        "--dataset", cfg["merged_output"],
        "--schema", cfg["schema_file"],
        "--verification-dir", cfg["curation_outputs_dir"],
        "--dataset-card", cfg["dataset_card_file"],
        "--discovered-sources", cfg["discovered_sources_file"],
        "--ml-dir", cfg["ml_ready_dir"],
        "--extract-script", cfg["extract_script"],
        "--report-out", cfg["readiness_report"],
        "--repo-root", ".",
    ]
    if args.ci_mode:
        val_cmd.append("--ci-mode")
    run_step("Stage 5/6: Validate Schema, Provenance & Score L0-L4 (v2.0)", val_cmd, repo_root)

    # Stage 6: Cross-format integrity verification (JSON == CSV, F1 = 1.0)
    run_step(
        "Stage 6/6: Cross-Format Integrity Verification (JSON vs. CSV)",
        [
            "uv", "run", "scripts/evaluate_benchmark.py",
            "--gold", cfg["merged_output"],
            "--pred", cfg["export_csv"],
            "--match-fields", ",".join(cfg["benchmark_match_fields"]),
        ],
        repo_root,
    )

    print(f"\nPIPELINE COMPLETE: {cfg['track_id']} passed all 6 deterministic stages.")


if __name__ == "__main__":
    main()
