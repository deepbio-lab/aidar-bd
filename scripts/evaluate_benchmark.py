#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Programmatic 1-to-1 Precision, Recall, and F1 benchmark evaluator for AIDaR-BD.

Follows the evaluation methodology of Willmore et al. (2026), "Accurate Scientific
Dataset Curation with Gemini": purely programmatic exact/tolerance-matched 1-to-1
record scoring (no LLM auto-raters), supporting both:
  1. Agent vs. Held-Out Gold Benchmark (--gold + --pred)
  2. Human Inter-Curator Agreement (--rater1 + --rater2, e.g., SUSL R1 vs. R2 protocol)

Usage:
    # Agent vs. Gold evaluation
    uv run scripts/evaluate_benchmark.py \
        --gold gold_set.json \
        --pred curation_outputs/aidar_bd_pilot1_biomedical.json \
        --match-fields paper_id,pathogen_or_condition,target_feature,metric_type,metric_value,bangladesh_division \
        --rel-tol 0.02 --abs-tol 0.1 \
        --report-out benchmark_eval.json

    # Inter-curator agreement (Human R1 vs. R2)
    uv run scripts/evaluate_benchmark.py \
        --rater1 curator_a.json \
        --rater2 curator_b.json \
        --match-fields paper_id,pathogen_or_condition,target_feature,metric_type,metric_value
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


DEFAULT_MATCH_FIELDS = [
    "paper_id",
    "pathogen_or_condition",
    "target_feature",
    "metric_type",
    "metric_value",
    "bangladesh_division",
]


def load_records(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8", newline="") as fh:
            return [dict(row) for row in csv.DictReader(fh)]
    if suffix == ".jsonl":
        records: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("answer"), list):
        return data["answer"]
    raise ValueError(f"Unsupported file format in {path}")


def try_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return None if math.isnan(float(value)) else float(value)
    if isinstance(value, str):
        cleaned = value.strip().rstrip("%").replace(",", "")
        if not cleaned:
            return None
        try:
            num = float(cleaned)
            return None if math.isnan(num) else num
        except ValueError:
            return None
    return None


def norm_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = re.sub(r"[\u2010-\u2015]", "-", text)
    text = re.sub(r"\s+", " ", text)
    return text


def field_matches(a: Any, b: Any, *, rel_tol: float, abs_tol: float) -> bool:
    a_empty = a is None or (isinstance(a, str) and a.strip() == "")
    b_empty = b is None or (isinstance(b, str) and b.strip() == "")
    if a_empty and b_empty:
        return True
    if a_empty or b_empty:
        return False

    if isinstance(a, bool) or isinstance(b, bool):
        return norm_text(a) == norm_text(b)

    fa = try_float(a)
    fb = try_float(b)
    if fa is not None and fb is not None:
        return math.isclose(fa, fb, rel_tol=rel_tol, abs_tol=abs_tol)

    return norm_text(a) == norm_text(b)


def record_matches(
    gold_rec: dict[str, Any],
    pred_rec: dict[str, Any],
    fields: list[str],
    *,
    rel_tol: float,
    abs_tol: float,
) -> bool:
    return all(
        field_matches(gold_rec.get(f), pred_rec.get(f), rel_tol=rel_tol, abs_tol=abs_tol)
        for f in fields
    )


def max_bipartite_matching(
    gold: list[dict[str, Any]],
    pred: list[dict[str, Any]],
    fields: list[str],
    *,
    rel_tol: float,
    abs_tol: float,
) -> tuple[list[tuple[int, int]], list[int], list[int]]:
    """Exact maximum-cardinality 1-to-1 matching via Kuhn's augmenting-path algorithm."""
    adj: list[list[int]] = []
    for g_rec in gold:
        neighbors = [
            p_idx
            for p_idx, p_rec in enumerate(pred)
            if record_matches(g_rec, p_rec, fields, rel_tol=rel_tol, abs_tol=abs_tol)
        ]
        adj.append(neighbors)

    match_pred_to_gold: list[int] = [-1] * len(pred)

    def augment(g_idx: int, visited: list[bool]) -> bool:
        for p_idx in adj[g_idx]:
            if visited[p_idx]:
                continue
            visited[p_idx] = True
            if match_pred_to_gold[p_idx] == -1 or augment(match_pred_to_gold[p_idx], visited):
                match_pred_to_gold[p_idx] = g_idx
                return True
        return False

    for g_idx in range(len(gold)):
        augment(g_idx, [False] * len(pred))

    matched_pairs: list[tuple[int, int]] = []
    matched_gold: set[int] = set()
    matched_pred: set[int] = set()
    for p_idx, g_idx in enumerate(match_pred_to_gold):
        if g_idx != -1:
            matched_pairs.append((g_idx, p_idx))
            matched_gold.add(g_idx)
            matched_pred.add(p_idx)

    unmatched_gold = [i for i in range(len(gold)) if i not in matched_gold]
    unmatched_pred = [j for j in range(len(pred)) if j not in matched_pred]
    return matched_pairs, unmatched_gold, unmatched_pred


def compute_prf(tp: int, fp: int, fn: int) -> dict[str, float | int]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def summarize_record(rec: dict[str, Any], fields: list[str]) -> dict[str, Any]:
    out = {"record_id": rec.get("record_id")}
    for f in fields:
        out[f] = rec.get(f)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Programmatic 1-to-1 Precision/Recall/F1 evaluator for AIDaR-BD datasets."
    )
    parser.add_argument("--gold", type=Path, help="Ground-truth reference dataset (JSON/JSONL/CSV).")
    parser.add_argument("--pred", type=Path, help="Predicted / agent-curated dataset (JSON/JSONL/CSV).")
    parser.add_argument("--rater1", type=Path, help="Human Rater 1 dataset (for inter-curator agreement).")
    parser.add_argument("--rater2", type=Path, help="Human Rater 2 dataset (for inter-curator agreement).")
    parser.add_argument(
        "--match-fields",
        type=str,
        default=",".join(DEFAULT_MATCH_FIELDS),
        help="Comma-separated schema fields required for 1-to-1 exact/tolerance match.",
    )
    parser.add_argument(
        "--paper-id-field",
        type=str,
        default="paper_id",
        help="Field used to group per-paper breakdown.",
    )
    parser.add_argument("--rel-tol", type=float, default=0.02, help="Relative tolerance for numeric fields.")
    parser.add_argument("--abs-tol", type=float, default=0.1, help="Absolute tolerance for numeric fields.")
    parser.add_argument("--max-examples", type=int, default=15, help="Max FP/FN examples in JSON report.")
    parser.add_argument("--report-out", type=Path, default=None, help="Path to write JSON evaluation report.")
    args = parser.parse_args()

    if args.rater1 and args.rater2:
        mode = "inter_curator_agreement"
        ref_path, cand_path = args.rater1, args.rater2
    elif args.gold and args.pred:
        mode = "benchmark_evaluation"
        ref_path, cand_path = args.gold, args.pred
    else:
        raise SystemExit("Provide either (--gold and --pred) or (--rater1 and --rater2).")

    fields = [f.strip() for f in args.match_fields.split(",") if f.strip()]
    ref_records = load_records(ref_path)
    cand_records = load_records(cand_path)

    matched, unmatched_ref, unmatched_cand = max_bipartite_matching(
        ref_records, cand_records, fields, rel_tol=args.rel_tol, abs_tol=args.abs_tol
    )
    overall = compute_prf(len(matched), len(unmatched_cand), len(unmatched_ref))

    # Per-paper breakdown
    ref_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    cand_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in ref_records:
        ref_by_paper[str(r.get(args.paper_id_field) or "UNKNOWN")].append(r)
    for r in cand_records:
        cand_by_paper[str(r.get(args.paper_id_field) or "UNKNOWN")].append(r)

    per_paper: dict[str, Any] = {}
    all_papers = sorted(set(ref_by_paper.keys()) | set(cand_by_paper.keys()))
    for pid in all_papers:
        m_p, u_ref_p, u_cand_p = max_bipartite_matching(
            ref_by_paper[pid], cand_by_paper[pid], fields, rel_tol=args.rel_tol, abs_tol=args.abs_tol
        )
        per_paper[pid] = {
            "ref_count": len(ref_by_paper[pid]),
            "cand_count": len(cand_by_paper[pid]),
            **compute_prf(len(m_p), len(u_cand_p), len(u_ref_p)),
        }

    macro_f1 = (
        round(sum(v["f1"] for v in per_paper.values()) / len(per_paper), 4) if per_paper else 0.0
    )

    report = {
        "mode": mode,
        "reference_path": str(ref_path),
        "candidate_path": str(cand_path),
        "match_fields": fields,
        "tolerances": {"rel_tol": args.rel_tol, "abs_tol": args.abs_tol},
        "counts": {"reference_records": len(ref_records), "candidate_records": len(cand_records)},
        "overall": {**overall, "macro_paper_f1": macro_f1},
        "per_paper": per_paper,
        "discrepancies": {
            "false_positives_over_inclusion_sample": [
                summarize_record(cand_records[j], fields) for j in unmatched_cand[: args.max_examples]
            ],
            "false_negatives_missed_sample": [
                summarize_record(ref_records[i], fields) for i in unmatched_ref[: args.max_examples]
            ],
        },
    }

    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    label = "Inter-Curator Agreement (R1 vs. R2)" if mode == "inter_curator_agreement" else "Benchmark Evaluation (Agent vs. Gold)"
    print(
        f"AIDaR-BD {label}\n"
        f"  Match fields: {', '.join(fields)}\n"
        f"  Reference: {len(ref_records)} | Candidate: {len(cand_records)}\n"
        f"  TP={overall['tp']}  FP={overall['fp']}  FN={overall['fn']}\n"
        f"  Precision={overall['precision']:.4f}  Recall={overall['recall']:.4f}  "
        f"F1={overall['f1']:.4f}  (Macro Paper F1={macro_f1:.4f})"
    )
    for pid, stats in per_paper.items():
        print(
            f"    - {pid}: P={stats['precision']:.3f} R={stats['recall']:.3f} F1={stats['f1']:.3f} "
            f"(TP={stats['tp']}, FP={stats['fp']}, FN={stats['fn']})"
        )


if __name__ == "__main__":
    main()
