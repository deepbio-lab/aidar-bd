"""Automated regression and integrity test suite for the AIDaR-BD pipeline."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pandas as pd
import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[1]


def load_script_module(rel_path: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, REPO_ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_all_json_schemas_are_valid_draft_2020_12() -> None:
    schema_files = sorted((REPO_ROOT / "schemas").glob("*.json"))
    assert len(schema_files) >= 4
    for sf in schema_files:
        schema = json.loads(sf.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize(
    "config_rel",
    ["configs/track1_biomedical.json", "configs/track2_crop_g2p.json"],
)
def test_track_artifacts_pass_strict_v2_l4_and_zero_leakage(config_rel: str) -> None:
    cfg = json.loads((REPO_ROOT / config_rel).read_text(encoding="utf-8"))

    # 1. Discovery manifest validates
    ds_schema = json.loads((REPO_ROOT / cfg["discovered_sources_schema"]).read_text(encoding="utf-8"))
    ds_data = json.loads((REPO_ROOT / cfg["discovered_sources_file"]).read_text(encoding="utf-8"))
    assert list(Draft202012Validator(ds_schema).iter_errors(ds_data)) == []

    # 2. Merged dataset has portable relative provenance paths (no /Users/ or absolute paths)
    merged_path = REPO_ROOT / cfg["merged_output"]
    records = json.loads(merged_path.read_text(encoding="utf-8"))
    assert len(records) > 0
    for rec in records:
        prov = rec["provenance"]
        assert not str(prov["file_path"]).startswith("/"), f"Non-portable path: {prov['file_path']}"
        for f_entry in (prov.get("fields") or {}).values():
            if isinstance(f_entry, dict) and f_entry.get("file_path"):
                assert not str(f_entry["file_path"]).startswith("/"), f"Non-portable field path: {f_entry['file_path']}"

    # 3. Parquet splits exist and have zero group leakage
    ml_dir = REPO_ROOT / cfg["ml_ready_dir"]
    df_train = pd.read_parquet(ml_dir / "train.parquet")
    df_val = pd.read_parquet(ml_dir / "val.parquet")
    df_test = pd.read_parquet(ml_dir / "test.parquet")
    df_obs = pd.read_parquet(ml_dir / "observations.parquet")
    assert len(df_train) + len(df_val) + len(df_test) == len(df_obs) == len(records)
    assert len(df_train) >= len(df_val) > 0
    assert len(df_train) >= len(df_test) > 0

    g_train = set(df_train["split_group_id"]) if len(df_train) else set()
    g_val = set(df_val["split_group_id"]) if len(df_val) else set()
    g_test = set(df_test["split_group_id"]) if len(df_test) else set()
    assert g_train.isdisjoint(g_val)
    assert g_train.isdisjoint(g_test)
    assert g_val.isdisjoint(g_test)

    # 4. Readiness report achieves strict v2.0 L4
    rep = json.loads((REPO_ROOT / cfg["readiness_report"]).read_text(encoding="utf-8"))
    assert rep["rubric_version"] == "2.0"
    assert rep["readiness_level"] == "L4"
    assert rep["total_score"] >= 95.0
    assert rep["summary_metrics"]["verification_rejected_records"] == 0
    assert rep["summary_metrics"]["portable_path_rate"] == 1.0
    assert rep["summary_metrics"]["leakage_free_splits_verified"] is True
    assert rep["summary_metrics"]["checksums_verified"] is True


def test_heavy_tailed_group_split_keeps_train_largest() -> None:
    prep = load_script_module("scripts/prepare_ml_dataset.py", "prepare_ml_dataset")
    records = (
        [{"chr": "2A", "paper": "P1"} for _ in range(270)]
        + [{"chr": f"{i}B", "paper": "P2"} for i in range(1, 16) for _ in range(4)]
        + [{"chr": "7D", "paper": "P3"} for _ in range(7)]
    )
    row_splits, _ = prep.deterministic_group_split(records, ["chr", "paper"], seed=42)
    counts = {sp: row_splits.count(sp) for sp in ("train", "val", "test")}
    assert counts["train"] >= 270
    assert counts["val"] >= 20
    assert counts["test"] >= 20
    assert sum(counts.values()) == len(records)


def test_evaluate_benchmark_exact_tolerance_and_discrepancies() -> None:
    ev = load_script_module("scripts/evaluate_benchmark.py", "evaluate_benchmark")

    gold = [
        {"record_id": "G1", "paper_id": "P1", "trait": "Salinity", "val": 20.0, "marker": None},
        {"record_id": "G2", "paper_id": "P1", "trait": "Height", "val": 11.4, "marker": "RM1"},
        {"record_id": "G3", "paper_id": "P2", "trait": "Blast", "val": 35.0, "marker": "2A_1"},
    ]
    pred = [
        # Exact match with None <-> "" equivalence and within tolerance (20.05 vs 20.0)
        {"record_id": "C1", "paper_id": "P1", "trait": "salinity", "val": "20.05", "marker": ""},
        # Exact match
        {"record_id": "C2", "paper_id": "P1", "trait": "Height", "val": 11.4, "marker": "RM1"},
        # False positive (over-inclusion)
        {"record_id": "C3", "paper_id": "P2", "trait": "Unvetted", "val": 5.0, "marker": "X1"},
    ]
    matched, u_gold, u_pred = ev.max_bipartite_matching(
        gold, pred, ["paper_id", "trait", "val", "marker"], rel_tol=0.02, abs_tol=0.1
    )
    stats = ev.compute_prf(len(matched), len(u_pred), len(u_gold))
    assert stats["tp"] == 2
    assert stats["fp"] == 1
    assert stats["fn"] == 1
    assert stats["precision"] == pytest.approx(2 / 3, abs=1e-4)
    assert stats["recall"] == pytest.approx(2 / 3, abs=1e-4)
    assert stats["f1"] == pytest.approx(2 / 3, abs=1e-4)


def test_merge_rejects_duplicate_record_ids(tmp_path: Path) -> None:
    in_dir = tmp_path / "curation"
    in_dir.mkdir()
    dup = [{"record_id": "DUP-1", "paper_id": "P1", "provenance": {"paper_id": "P1", "file_path": "data/a.pdf"}}]
    (in_dir / "P1.json").write_text(json.dumps(dup), encoding="utf-8")
    (in_dir / "P2.json").write_text(json.dumps(dup), encoding="utf-8")

    res = subprocess.run(
        [
            "uv", "run", str(REPO_ROOT / "scripts/merge_curation_outputs.py"),
            "--input-dir", str(in_dir),
            "--output", str(in_dir / "merged.json"),
        ],
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert "Duplicate record_id" in (res.stderr + res.stdout)


def test_biofm_eval_suite_integrity_and_zero_chromosome_leakage() -> None:
    import hashlib

    eval_dir = REPO_ROOT / "pilots/track2_crop_resilience_g2p/biofm_eval"
    df_dna = pd.read_parquet(eval_dir / "dna_locus_benchmark.parquet")
    df_prot = pd.read_parquet(eval_dir / "protein_eval_benchmark.parquet")
    manifest = json.loads((eval_dir / "eval_manifest.json").read_text(encoding="utf-8"))
    baseline = json.loads((eval_dir / "baseline_results.json").read_text(encoding="utf-8"))

    # 1. DNA benchmark balance, exact window length, GC matching, and zero chromosome leakage
    assert len(df_dna) >= 800
    assert int((df_dna["label"] == 1).sum()) == int((df_dna["label"] == 0).sum())
    assert (df_dna["dna_sequence"].str.len() == manifest["window_bp"]).all()
    assert manifest["dna_benchmark"]["gc_delta_abs"] <= 0.03
    assert manifest["chromosome_split_protocol"]["chromosome_leakage_verified"] is True

    for sp in df_dna["species"].unique():
        sub = df_dna[df_dna["species"] == sp]
        c_tr = set(sub[sub["eval_split"] == "train"]["chromosome"])
        c_va = set(sub[sub["eval_split"] == "val"]["chromosome"])
        c_te = set(sub[sub["eval_split"] == "test"]["chromosome"])
        assert c_tr.isdisjoint(c_va) and c_tr.isdisjoint(c_te) and c_va.isdisjoint(c_te)

        # Verify negative controls are >= 250 kb from every positive locus on the same chromosome
        for ch in sub["chromosome"].unique():
            ch_sub = sub[sub["chromosome"] == ch]
            pos_bps = ch_sub[ch_sub["label"] == 1]["pos_bp"].tolist()
            neg_bps = ch_sub[ch_sub["label"] == 0]["pos_bp"].tolist()
            for nb in neg_bps:
                assert all(abs(nb - pb) >= 250_000 for pb in pos_bps)

    # 2. Protein benchmark balance, valid lengths, zero gene & chromosome leakage
    assert len(df_prot) >= 400
    assert int((df_prot["label"] == 1).sum()) == int((df_prot["label"] == 0).sum())
    assert (df_prot["protein_length_aa"] >= 30).all()
    pos_g = set(df_prot[df_prot["label"] == 1]["gene_id"])
    neg_g = set(df_prot[df_prot["label"] == 0]["gene_id"])
    assert pos_g.isdisjoint(neg_g)
    p_tr = set(df_prot[df_prot["eval_split"] == "train"]["chromosome"])
    p_va = set(df_prot[df_prot["eval_split"] == "val"]["chromosome"])
    p_te = set(df_prot[df_prot["eval_split"] == "test"]["chromosome"])
    assert p_tr.isdisjoint(p_va) and p_tr.isdisjoint(p_te) and p_va.isdisjoint(p_te)

    # 3. Baseline results and SHA-256 checksums verify
    assert "task1b_dna_locus_classification" in baseline["tasks"]
    assert "task3_protein_stress_gene_classification" in baseline["tasks"]
    csum_lines = [l.strip() for l in (eval_dir / "checksums.sha256").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(csum_lines) >= 4
    for line in csum_lines:
        expected_hash, rel_path = line.split("  ", 1)
        actual_hash = hashlib.sha256((REPO_ROOT / rel_path).read_bytes()).hexdigest()
        assert actual_hash == expected_hash, f"Checksum mismatch for {rel_path}"
