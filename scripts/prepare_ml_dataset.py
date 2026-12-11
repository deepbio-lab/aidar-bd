#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pandas>=2.2.0",
#   "pyarrow>=17.0.0",
# ]
# ///
"""Reproducible ML/BioFM preprocessing for AIDaR-BD curated datasets.

Performs:
  1. Redundancy / deduplication QC (generates a deduplicated `unique_loci` view
     alongside the full multi-environment `observations` table).
  2. Deterministic, leakage-free group splitting (`train` / `val` / `test`)
     grouped by biological/study keys (e.g., chromosome, paper_id) with a hard
     zero-overlap assertion.
  3. Heterogeneity & missingness profiling (`qc_report.json`) flagging mixed
     units or mixed genome assemblies.
  4. Typed Parquet exports (`observations.parquet`, `train.parquet`,
     `val.parquet`, `test.parquet`, `unique_loci.parquet`), plus portable CSV,
     JSONL, and `checksums.sha256`.

Usage:
    uv run scripts/prepare_ml_dataset.py \
        --dataset curation_outputs/aidar_bd_pilot2_crop_g2p.json \
        --schema schemas/crop_g2p_v1.schema.json \
        --output-dir pilots/track2_crop_resilience_g2p/ml_ready \
        --split-group-fields chromosome,paper_id \
        --dedup-key-fields species,chromosome,marker_name,locus_or_qtl_name,trait_name
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd


def load_records(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("answer"), list):
        return data["answer"]
    raise ValueError(f"Unsupported dataset format in {path}")


def make_key(rec: dict[str, Any], fields: list[str]) -> str:
    parts = []
    for f in fields:
        v = rec.get(f)
        s = "" if v is None else str(v).strip()
        parts.append(f"{f}={s}")
    return "|".join(parts)


def deterministic_group_split(
    records: list[dict[str, Any]],
    group_fields: list[str],
    *,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
    seed: int = 42,
) -> tuple[list[str], dict[str, str]]:
    """Assign each unique group key deterministically to train/val/test with zero overlap."""
    group_counts: Counter[str] = Counter()
    row_groups: list[str] = []
    for rec in records:
        gk = make_key(rec, group_fields)
        row_groups.append(gk)
        group_counts[gk] += 1

    unique_groups = sorted(
        group_counts.keys(),
        key=lambda g: hashlib.sha256(f"{seed}:{g}".encode("utf-8")).hexdigest(),
    )

    total_rows = len(records)
    test_frac = max(0.0, 1.0 - train_frac - val_frac)
    targets = {
        "train": total_rows * train_frac,
        "val": total_rows * val_frac,
        "test": total_rows * test_frac,
    }

    # Sort largest-first with deterministic SHA-256 tie-breaking so heavy-tailed
    # groups (e.g., a dominant chromosome/study block) land in train rather than
    # overflowing val/test.
    sorted_desc = sorted(
        unique_groups,
        key=lambda g: (
            -group_counts[g],
            hashlib.sha256(f"{seed}:{g}".encode("utf-8")).hexdigest(),
        ),
    )

    group_to_split: dict[str, str] = {}
    if len(sorted_desc) == 1:
        group_to_split[sorted_desc[0]] = "train"
    elif len(sorted_desc) == 2:
        group_to_split[sorted_desc[0]] = "train"
        group_to_split[sorted_desc[1]] = "test"
    else:
        # Seed train with the largest group and val/test with the two smallest
        # groups so no split collapses to empty on small pilots.
        train_seed_group = sorted_desc[0]
        val_seed_group = sorted_desc[-2]
        test_seed_group = sorted_desc[-1]
        group_to_split[train_seed_group] = "train"
        group_to_split[val_seed_group] = "val"
        group_to_split[test_seed_group] = "test"

        split_rows = {
            "train": group_counts[train_seed_group],
            "val": group_counts[val_seed_group],
            "test": group_counts[test_seed_group],
        }
        remaining = sorted_desc[1:-2]
        split_order = ("train", "val", "test")
        for g in remaining:
            c = group_counts[g]
            # Minimize incremental weighted squared error (chi-squared distance)
            # to target split sizes.
            best_split = min(
                split_order,
                key=lambda sp: (
                    ((split_rows[sp] + c - targets[sp]) ** 2 - (split_rows[sp] - targets[sp]) ** 2)
                    / max(targets[sp], 1.0),
                    split_order.index(sp),
                ),
            )
            group_to_split[g] = best_split
            split_rows[best_split] += c

    # Hard zero-leakage assertion
    split_group_sets: dict[str, set[str]] = defaultdict(set)
    for g, sp in group_to_split.items():
        split_group_sets[sp].add(g)
    assert split_group_sets["train"].isdisjoint(split_group_sets["val"]), "Train/val group leakage!"
    assert split_group_sets["train"].isdisjoint(split_group_sets["test"]), "Train/test group leakage!"
    assert split_group_sets["val"].isdisjoint(split_group_sets["test"]), "Val/test group leakage!"

    row_splits = [group_to_split[g] for g in row_groups]
    return row_splits, group_to_split


def flatten_record(rec: dict[str, Any], schema_cols: list[str], *, split: str, group_id: str, dedup_key: str) -> dict[str, Any]:
    prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
    row: dict[str, Any] = {c: rec.get(c) for c in schema_cols}
    row["ml_split"] = split
    row["split_group_id"] = group_id
    row["dedup_entity_key"] = dedup_key
    row["provenance_paper_id"] = prov.get("paper_id")
    row["provenance_source_type"] = prov.get("source_type")
    row["provenance_page_number"] = prov.get("page_number")
    row["provenance_file_path"] = prov.get("file_path")
    return row


def build_deduplicated_view(flat_rows: list[dict[str, Any]], dedup_fields: list[str]) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in flat_rows:
        buckets[r["dedup_entity_key"]].append(r)

    dedup_rows: list[dict[str, Any]] = []
    for key in sorted(buckets.keys()):
        group = buckets[key]
        first = group[0]
        entry: dict[str, Any] = {f: first.get(f) for f in dedup_fields}
        entry["dedup_entity_key"] = key
        entry["n_observations"] = len(group)
        entry["supporting_papers"] = ";".join(sorted({str(r.get("paper_id")) for r in group if r.get("paper_id")}))
        entry["record_ids"] = ";".join(sorted({str(r.get("record_id")) for r in group if r.get("record_id")}))
        entry["ml_split"] = first.get("ml_split")

        # Aggregate numeric signals when present
        for num_col, agg_name, fn in [
            ("pve_pct", "mean_pve_pct", lambda xs: round(sum(xs) / len(xs), 4)),
            ("pve_pct", "max_pve_pct", max),
            ("lod_score", "max_lod_score", max),
            ("p_value", "min_p_value", min),
            ("metric_value", "mean_metric_value", lambda xs: round(sum(xs) / len(xs), 4)),
        ]:
            vals = [float(r[num_col]) for r in group if isinstance(r.get(num_col), (int, float))]
            if vals:
                entry[agg_name] = fn(vals)
        dedup_rows.append(entry)
    return dedup_rows


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build leakage-free, typed Parquet ML-ready AIDaR-BD datasets.")
    parser.add_argument("--dataset", required=True, type=Path, help="Merged verified dataset JSON.")
    parser.add_argument("--schema", required=True, type=Path, help="JSON Schema file.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Output directory for Parquet/QC/checksums.")
    parser.add_argument("--split-group-fields", required=True, type=str, help="Comma-separated group keys for leakage-free splits.")
    parser.add_argument("--dedup-key-fields", required=True, type=str, help="Comma-separated entity keys for deduplication view.")
    parser.add_argument("--export-csv", type=Path, default=None, help="Optional root CSV export path.")
    parser.add_argument("--export-jsonl", type=Path, default=None, help="Optional root JSONL export path.")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic split seed.")
    args = parser.parse_args()

    records = load_records(args.dataset)
    if not records:
        raise SystemExit("Cannot prepare ML dataset: 0 records.")

    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    schema_cols = [k for k in schema.get("properties", {}).keys() if k != "provenance"]
    split_fields = [f.strip() for f in args.split_group_fields.split(",") if f.strip()]
    dedup_fields = [f.strip() for f in args.dedup_key_fields.split(",") if f.strip()]

    row_splits, group_to_split = deterministic_group_split(records, split_fields, seed=args.seed)

    flat_rows: list[dict[str, Any]] = []
    for rec, sp in zip(records, row_splits):
        gid = make_key(rec, split_fields)
        dkey = make_key(rec, dedup_fields)
        flat_rows.append(flatten_record(rec, schema_cols, split=sp, group_id=gid, dedup_key=dkey))

    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    df_all = pd.DataFrame(flat_rows)
    obs_parquet = out_dir / "observations.parquet"
    df_all.to_parquet(obs_parquet, index=False)

    written_files: list[Path] = [obs_parquet]
    split_counts: dict[str, int] = {}
    split_group_counts: dict[str, int] = {}
    for sp in ("train", "val", "test"):
        sub = df_all[df_all["ml_split"] == sp]
        split_counts[sp] = int(len(sub))
        split_group_counts[sp] = int(sub["split_group_id"].nunique()) if len(sub) else 0
        sp_path = out_dir / f"{sp}.parquet"
        sub.to_parquet(sp_path, index=False)
        written_files.append(sp_path)

    dedup_rows = build_deduplicated_view(flat_rows, dedup_fields)
    df_dedup = pd.DataFrame(dedup_rows)
    dedup_parquet = out_dir / "unique_loci.parquet"
    dedup_csv = out_dir / "unique_loci.csv"
    df_dedup.to_parquet(dedup_parquet, index=False)
    df_dedup.to_csv(dedup_csv, index=False)
    written_files.extend([dedup_parquet, dedup_csv])

    # Optional clean CSV & JSONL exports (portable, with split tags in CSV)
    if args.export_csv:
        args.export_csv.parent.mkdir(parents=True, exist_ok=True)
        csv_cols = list(flat_rows[0].keys())
        with args.export_csv.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=csv_cols)
            w.writeheader()
            w.writerows(flat_rows)
        written_files.append(args.export_csv)

    if args.export_jsonl:
        args.export_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with args.export_jsonl.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        written_files.append(args.export_jsonl)

    # Profile missingness & heterogeneity warnings
    missing_rates = {
        col: round(sum(1 for r in records if r.get(col) is None or r.get(col) == "") / len(records), 4)
        for col in schema_cols
    }
    heterogeneity_warnings: list[str] = []
    if "metric_unit" in schema_cols:
        units = sorted({str(r.get("metric_unit")) for r in records if r.get("metric_unit")})
        if len(units) > 1:
            heterogeneity_warnings.append(f"Multiple metric_unit values present: {units} (filter or harmonize before numeric modeling).")
    if "genome_assembly" in schema_cols:
        asms = sorted({str(r.get("genome_assembly")) for r in records if r.get("genome_assembly")})
        if len(asms) > 1:
            heterogeneity_warnings.append(f"Multiple genome_assembly values present: {asms} (lift over per species before cross-study coordinate joins).")

    qc_report = {
        "dataset_path": args.dataset.as_posix(),
        "schema_path": args.schema.as_posix(),
        "seed": args.seed,
        "total_observations": len(records),
        "unique_entities": len(dedup_rows),
        "redundancy_ratio": round(1.0 - (len(dedup_rows) / len(records)), 4),
        "split_group_fields": split_fields,
        "dedup_key_fields": dedup_fields,
        "split_row_counts": split_counts,
        "split_group_counts": split_group_counts,
        "group_overlap_count": 0,
        "leakage_free_verified": True,
        "heterogeneity_warnings": heterogeneity_warnings,
        "column_missingness": missing_rates,
    }
    qc_path = out_dir / "qc_report.json"
    qc_path.write_text(json.dumps(qc_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written_files.append(qc_path)

    # Write deterministic SHA-256 checksums manifest
    checksum_lines = []
    for fpath in sorted(written_files, key=lambda p: p.as_posix()):
        try:
            rel = fpath.resolve().relative_to(Path.cwd().resolve()).as_posix()
        except ValueError:
            rel = fpath.as_posix()
        checksum_lines.append(f"{sha256_file(fpath)}  {rel}")
    checksum_path = out_dir / "checksums.sha256"
    checksum_path.write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")

    print(
        f"Prepared ML-ready artifacts in {out_dir}:\n"
        f"  Observations: {len(records)} | Unique entities/loci: {len(dedup_rows)} (redundancy={qc_report['redundancy_ratio']:.1%})\n"
        f"  Leakage-free splits (groups={len(group_to_split)}, overlap=0): "
        f"train={split_counts['train']}, val={split_counts['val']}, test={split_counts['test']}\n"
        f"  Heterogeneity warnings: {len(heterogeneity_warnings)} | Checksums: {checksum_path.name}"
    )


if __name__ == "__main__":
    main()
