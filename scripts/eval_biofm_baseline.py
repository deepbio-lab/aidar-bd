#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy>=1.26.0",
#   "pandas>=2.2.0",
#   "pyarrow>=17.0.0",
#   "scikit-learn>=1.5.0",
#   "scipy>=1.13.0",
# ]
# ///
"""Zero-GPU reproducible baseline evaluator for BD-CropResilience-BioFM-Eval.

Establishes deterministic non-deep-learning reference baselines (GC-only sanity check,
DNA k-mer TF-IDF + LogisticRegression/Ridge, cross-species Rice -> Wheat transfer,
and protein k-mer composition) on the strict chromosome-held-out test splits so
DNA/Protein Foundation Models (AgroNT, PlantCAD, Evo 2, Nucleotide Transformer,
ESM-2) can be benchmarked directly against an apples-to-apples floor.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score


def eval_binary(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, Any]:
    y_pred = (y_prob >= 0.5).astype(int)
    return {
        "n_eval": int(len(y_true)),
        "n_pos": int((y_true == 1).sum()),
        "n_neg": int((y_true == 0).sum()),
        "auroc": round(float(roc_auc_score(y_true, y_prob)), 4) if len(np.unique(y_true)) == 2 else None,
        "auprc": round(float(average_precision_score(y_true, y_prob)), 4) if len(np.unique(y_true)) == 2 else None,
        "f1_at_0.5": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run zero-GPU baseline evaluation on BD-CropResilience-BioFM-Eval.")
    parser.add_argument("--eval-dir", type=Path, default=Path("pilots/track2_crop_resilience_g2p/biofm_eval"))
    args = parser.parse_args()

    eval_dir = args.eval_dir
    df_dna = pd.read_parquet(eval_dir / "dna_locus_benchmark.parquet")
    df_prot = pd.read_parquet(eval_dir / "protein_eval_benchmark.parquet")

    results: dict[str, Any] = {
        "benchmark": "BD-CropResilience-BioFM-Eval v1.0",
        "split_protocol": "strict_chromosome_held_out",
        "tasks": {},
    }

    # --- Task 1A: GC-only shortcut sanity check ---
    tr_dna = df_dna[df_dna["eval_split"] == "train"]
    va_dna = df_dna[df_dna["eval_split"] == "val"]
    te_dna = df_dna[df_dna["eval_split"] == "test"]
    trval_dna = pd.concat([tr_dna, va_dna], ignore_index=True)

    clf_gc = LogisticRegression(random_state=42)
    clf_gc.fit(trval_dna[["gc_content"]].values, trval_dna["label"].values)
    prob_gc = clf_gc.predict_proba(te_dna[["gc_content"]].values)[:, 1]
    results["tasks"]["task1a_gc_shortcut_sanity_check"] = {
        "description": "GC-content-only classifier on chromosome-held-out test split (expected ~0.50 AUROC confirming GC-matched controls remove base-composition shortcuts).",
        "model": "GC-only LogisticRegression",
        **eval_binary(te_dna["label"].values, prob_gc),
    }

    # --- Task 1B: DNA Locus Classification (k=4,5 TF-IDF + L2 LogReg) ---
    vec_dna = TfidfVectorizer(analyzer="char", ngram_range=(4, 5), lowercase=False, max_features=20000)
    X_tr = vec_dna.fit_transform(trval_dna["dna_sequence"])
    X_te = vec_dna.transform(te_dna["dna_sequence"])
    clf_dna = LogisticRegression(max_iter=1000, random_state=42)
    clf_dna.fit(X_tr, trval_dna["label"].values)
    prob_dna = clf_dna.predict_proba(X_te)[:, 1]
    results["tasks"]["task1b_dna_locus_classification"] = {
        "description": "Binary classification of trait-associated 1,024 bp loci vs. GC-matched >=250 kb background controls on unseen chromosomes.",
        "model": "DNA k-mer (k=4,5) TF-IDF + L2 LogisticRegression",
        "n_train_val": int(len(trval_dna)),
        **eval_binary(te_dna["label"].values, prob_dna),
    }

    # --- Task 1C: Cross-Species Zero-Shot Transfer (Train Rice -> Test Wheat) ---
    rice_df = df_dna[df_dna["species"] == "Oryza sativa"]
    wheat_df = df_dna[df_dna["species"] == "Triticum aestivum"]
    if len(rice_df) > 10 and len(wheat_df) > 10:
        vec_xs = TfidfVectorizer(analyzer="char", ngram_range=(4, 5), lowercase=False, max_features=20000)
        X_rice = vec_xs.fit_transform(rice_df["dna_sequence"])
        X_wheat = vec_xs.transform(wheat_df["dna_sequence"])
        clf_xs = LogisticRegression(max_iter=1000, random_state=42)
        clf_xs.fit(X_rice, rice_df["label"].values)
        prob_wheat = clf_xs.predict_proba(X_wheat)[:, 1]
        results["tasks"]["task1c_cross_species_rice_to_wheat"] = {
            "description": "Zero-shot cross-species transfer: trained exclusively on Oryza sativa, evaluated on Triticum aestivum.",
            "model": "DNA k-mer (k=4,5) TF-IDF + L2 LogisticRegression",
            "n_train_rice": int(len(rice_df)),
            **eval_binary(wheat_df["label"].values, prob_wheat),
        }

    # --- Task 2: Quantitative Association Strength (-log10(p) Ranking) ---
    pos_p = df_dna[(df_dna["label"] == 1) & (df_dna["neg_log10_p"].notna())].copy()
    tr_p = pos_p[pos_p["eval_split"].isin(["train", "val"])]
    te_p = pos_p[pos_p["eval_split"] == "test"]
    if len(tr_p) >= 10 and len(te_p) >= 5:
        vec_p = TfidfVectorizer(analyzer="char", ngram_range=(4, 5), lowercase=False, max_features=15000)
        X_tr_p = vec_p.fit_transform(tr_p["dna_sequence"])
        X_te_p = vec_p.transform(te_p["dna_sequence"])
        reg = Ridge(alpha=5.0, random_state=42)
        reg.fit(X_tr_p, tr_p["neg_log10_p"].values)
        preds_p = reg.predict(X_te_p)
        rho, pval = spearmanr(te_p["neg_log10_p"].values, preds_p)
        results["tasks"]["task2_quantitative_neg_log10_p_ranking"] = {
            "description": "Sequence-to-association-strength ranking (-log10(p-value)) on unseen test chromosomes.",
            "model": "DNA k-mer (k=4,5) TF-IDF + Ridge",
            "n_train_val": int(len(tr_p)),
            "n_test": int(len(te_p)),
            "spearman_rho": round(float(rho), 4) if not np.isnan(rho) else None,
            "spearman_pvalue": round(float(pval), 4) if not np.isnan(pval) else None,
        }

    # --- Task 3: Protein Stress-Gene Classification (ESM-2 / ProtTrans Baseline) ---
    if len(df_prot) >= 20:
        tr_pr = df_prot[df_prot["eval_split"].isin(["train", "val"])]
        te_pr = df_prot[df_prot["eval_split"] == "test"]
        if len(te_pr) >= 4 and len(te_pr["label"].unique()) == 2:
            vec_pr = TfidfVectorizer(analyzer="char", ngram_range=(1, 2), lowercase=False, max_features=5000)
            X_tr_pr = vec_pr.fit_transform(tr_pr["protein_sequence"])
            X_te_pr = vec_pr.transform(te_pr["protein_sequence"])
            clf_pr = LogisticRegression(max_iter=1000, random_state=42)
            clf_pr.fit(X_tr_pr, tr_pr["label"].values)
            prob_pr = clf_pr.predict_proba(X_te_pr)[:, 1]
            results["tasks"]["task3_protein_stress_gene_classification"] = {
                "description": "Binary classification of curated stress-associated crop proteins vs. chromosome-matched background proteins on unseen chromosomes (baseline for ESM-2/ProtTrans/SaProt).",
                "model": "Protein AA 1-2mer TF-IDF + L2 LogisticRegression",
                "n_train_val": int(len(tr_pr)),
                **eval_binary(te_pr["label"].values, prob_pr),
            }

    out_path = eval_dir / "baseline_results.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Refresh checksums.sha256 to cover baseline_results.json as well
    checksum_files = sorted(
        [p for p in eval_dir.iterdir() if p.is_file() and p.name != "checksums.sha256"],
        key=lambda p: p.as_posix(),
    )
    lines = []
    for fp in checksum_files:
        rel = fp.resolve().relative_to(Path.cwd().resolve()).as_posix()
        lines.append(f"{sha256_file(fp)}  {rel}")
    (eval_dir / "checksums.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("BD-CropResilience-BioFM-Eval Zero-GPU Baseline Results:")
    for tname, tinfo in results["tasks"].items():
        metric_str = (
            f"AUROC={tinfo.get('auroc')} AUPRC={tinfo.get('auprc')} (n={tinfo.get('n_eval')})"
            if "auroc" in tinfo
            else f"Spearman rho={tinfo.get('spearman_rho')} (n={tinfo.get('n_test')})"
        )
        print(f"  - {tname}: {metric_str}")
    print(f"Saved -> {out_path}")


if __name__ == "__main__":
    main()
