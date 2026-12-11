#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pandas>=2.2.0",
#   "pyarrow>=17.0.0",
#   "requests>=2.31.0",
# ]
# ///
"""Build the AIDaR-BD Track 2 Foundation Model Evaluation Suite (DNA + Protein).

Queries live Ensembl Plants REST API (oryza_sativa IRGSP-1.0 and triticum_aestivum IWGSC)
to ground curated Track 2 G2P loci into:
  1. `dna_locus_benchmark.parquet` — 1,024 bp reference DNA windows centered on
     non-overlapping (>=10 kb) trait-associated loci paired 1:1 with chromosome-matched,
     GC-matched negative background controls (>=250 kb from any known locus), split by
     strict chromosome-held-out train/val/test partitions (zero spatial/LD leakage).
  2. `protein_eval_benchmark.parquet` — real canonical protein sequences for curated
     stress-associated genes (RAP-DB OsXXg... and IWGSC TraesCS...) paired with
     chromosome-matched background proteins from non-associated regions.
  3. `eval_manifest.json` & `checksums.sha256` — full audit log of assembly filtering,
     chromosome splits, sequence counts, and integrity hashes.

Strict assembly purity: Only records whose curated genome_assembly matches the live
Ensembl Plants reference assembly (IRGSP-1.0 for rice; IWGSC RefSeq v1.0 for wheat)
are included in genomic coordinate sequence extraction.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import requests

ENSEMBL_REST = "https://rest.ensembl.org"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "AIDaR-BD-BioFM-Eval/2.0", "Accept": "application/json"})

RICE_IRGSP_ASSEMBLIES = {"IRGSP-1.0", "IRGSP (Nipponbare)", "Nipponbare (Phytozome v9)"}
WHEAT_V1_ASSEMBLIES = {"IWGSC RefSeq v1.0 (Chinese Spring)", "IWGSC RefSeq v1.0"}

# Strict chromosome-held-out splits (zero chromosome overlap between train/val/test)
RICE_CHR_SPLIT = {
    "1": "train", "2": "train", "3": "train", "4": "train",
    "5": "train", "6": "train", "7": "train", "8": "train",
    "9": "val", "10": "val",
    "11": "test", "12": "test",
}
WHEAT_CHR_SPLIT = {
    "1A": "train", "1B": "train", "2A": "train", "2B": "train", "3B": "train", "7B": "train",
    "1D": "val", "4A": "val", "2D": "val",
    "5B": "test", "6D": "test",
}


def ensembl_get(path: str, retries: int = 4) -> Any:
    url = f"{ENSEMBL_REST}{path}"
    for attempt in range(retries):
        resp = SESSION.get(url, timeout=30)
        if resp.status_code == 429:
            wait = float(resp.headers.get("Retry-After", "1.5"))
            time.sleep(wait)
            continue
        if resp.status_code == 200:
            return resp.json()
        if attempt + 1 < retries and resp.status_code >= 500:
            time.sleep(1.5 * (attempt + 1))
            continue
        return None
    return None


def ensembl_post(path: str, payload: dict[str, Any], retries: int = 4) -> Any:
    url = f"{ENSEMBL_REST}{path}"
    for attempt in range(retries):
        resp = SESSION.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=45,
        )
        if resp.status_code == 429:
            wait = float(resp.headers.get("Retry-After", "1.5"))
            time.sleep(wait)
            continue
        if resp.status_code == 200:
            return resp.json()
        if attempt + 1 < retries and resp.status_code >= 500:
            time.sleep(1.5 * (attempt + 1))
            continue
        return None
    return None


def normalize_chrom(species: str, chrom: str | None) -> str | None:
    if not chrom:
        return None
    c = str(chrom).strip()
    if species == "Oryza sativa":
        c = c.replace("Chr", "").replace("chr", "").strip()
        return c if c in RICE_CHR_SPLIT else None
    if species == "Triticum aestivum":
        c = c.replace("Chr", "").replace("chr", "").strip().upper()
        return c if len(c) == 2 and c[0].isdigit() and c[1] in "ABD" else None
    return None


def gc_fraction(seq: str) -> float:
    s = seq.upper()
    valid = [ch for ch in s if ch in "ACGT"]
    if not valid:
        return 0.0
    gc = sum(1 for ch in valid if ch in "GC")
    return round(gc / len(valid), 4)


def n_fraction(seq: str) -> float:
    if not seq:
        return 1.0
    return sum(1 for ch in seq.upper() if ch not in "ACGT") / len(seq)


def fetch_chr_lengths(ensembl_species: str) -> dict[str, int]:
    info = ensembl_get(f"/info/assembly/{ensembl_species}")
    if not info:
        raise RuntimeError(f"Failed to fetch assembly info for {ensembl_species}")
    lengths: dict[str, int] = {}
    for region in info.get("top_level_region", []):
        if region.get("coord_system") == "chromosome":
            lengths[str(region["name"])] = int(region["length"])
    return lengths


def batch_fetch_dna(ensembl_species: str, regions: list[str], batch_size: int = 40) -> dict[str, str]:
    """Batch-fetch DNA sequences keyed by 'chrom:start..end:1'."""
    out: dict[str, str] = {}
    for i in range(0, len(regions), batch_size):
        batch = regions[i : i + batch_size]
        res = ensembl_post(f"/sequence/region/{ensembl_species}", {"regions": batch})
        if isinstance(res, list):
            for item in res:
                q = item.get("query") or ""
                seq = item.get("seq") or ""
                if q and seq:
                    out[q] = seq
                    if item.get("id"):
                        out[item["id"]] = seq
        time.sleep(0.15)
    return out


def batch_fetch_proteins(gene_ids: list[str], batch_size: int = 40) -> dict[str, str]:
    """Fetch canonical protein sequences (longest translation per gene) from Ensembl Plants."""
    out: dict[str, str] = {}
    for i in range(0, len(gene_ids), batch_size):
        batch = gene_ids[i : i + batch_size]
        res = ensembl_post("/sequence/id?type=protein&multiple_sequences=1", {"ids": batch})
        if isinstance(res, list):
            by_query: dict[str, list[str]] = defaultdict(list)
            for item in res:
                q = item.get("query")
                seq = (item.get("seq") or "").strip().rstrip("*")
                if q and seq and len(seq) >= 30:
                    by_query[q].append(seq)
            for q, seqs in by_query.items():
                # Pick canonical (longest) protein translation
                out[q] = max(seqs, key=len)
        else:
            # Fallback single-ID lookup for any batch that had an unknown ID
            for gid in batch:
                item = ensembl_get(f"/sequence/id/{gid}?type=protein")
                if isinstance(item, dict) and item.get("seq"):
                    seq = item["seq"].strip().rstrip("*")
                    if len(seq) >= 30:
                        out[gid] = seq
                time.sleep(0.08)
        time.sleep(0.15)
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Track 2 BioFM DNA + Protein evaluation benchmarks.")
    parser.add_argument("--dataset", type=Path, default=Path("curation_outputs/aidar_bd_pilot2_crop_g2p.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("pilots/track2_crop_resilience_g2p/biofm_eval"))
    parser.add_argument("--window-bp", type=int, default=1024, help="DNA window size centered on locus.")
    parser.add_argument("--ld-collapse-bp", type=int, default=10000, help="Collapse SNPs within this bp window to avoid LD leakage.")
    parser.add_argument("--neg-min-dist-bp", type=int, default=250000, help="Minimum bp distance from any positive locus for negative controls.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    records = json.loads(args.dataset.read_text(encoding="utf-8"))
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 1. Strict assembly-pure locus aggregation (10 kb LD-collapsed bins)
    # ------------------------------------------------------------------
    excluded_assembly_counts: Counter[str] = Counter()
    bins: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)

    for rec in records:
        sp = rec["species"]
        asm = rec.get("genome_assembly") or ""
        pos_mb = rec.get("physical_pos_mb")
        if pos_mb is None:
            excluded_assembly_counts["missing_physical_pos_mb"] += 1
            continue
        if sp == "Oryza sativa" and asm in RICE_IRGSP_ASSEMBLIES:
            ens_sp = "oryza_sativa"
            std_asm = "IRGSP-1.0"
        elif sp == "Triticum aestivum" and asm in WHEAT_V1_ASSEMBLIES:
            ens_sp = "triticum_aestivum"
            std_asm = "IWGSC_RefSeq_v1.0"
        else:
            excluded_assembly_counts[f"{sp} | {asm}"] += 1
            continue

        ch = normalize_chrom(sp, rec.get("chromosome"))
        if not ch:
            excluded_assembly_counts[f"unmapped_chrom:{sp}:{rec.get('chromosome')}"] += 1
            continue

        pos_bp = int(round(float(pos_mb) * 1_000_000))
        bin_id = pos_bp // args.ld_collapse_bp
        bins[(ens_sp, ch, bin_id)].append({**rec, "_pos_bp": pos_bp, "_std_asm": std_asm, "_chrom_norm": ch})

    print(f"Assembly-pure LD-collapsed positive bins: {len(bins)} (excluded non-matching assembly/missing-pos records: {dict(excluded_assembly_counts)})")

    # Fetch real chromosome lengths from Ensembl Plants
    chr_lengths = {
        "oryza_sativa": fetch_chr_lengths("oryza_sativa"),
        "triticum_aestivum": fetch_chr_lengths("triticum_aestivum"),
    }

    half = args.window_bp // 2
    pos_entries: list[dict[str, Any]] = []
    pos_coords_by_sp_chr: dict[tuple[str, str], list[int]] = defaultdict(list)

    for (ens_sp, ch, _bin_id), grp in sorted(bins.items()):
        max_len = chr_lengths[ens_sp].get(ch)
        if not max_len:
            continue
        # Pick representative locus: smallest p-value if available, else median position
        with_p = [g for g in grp if g.get("p_value") is not None and g["p_value"] > 0]
        rep = min(with_p, key=lambda g: g["p_value"]) if with_p else sorted(grp, key=lambda g: g["_pos_bp"])[len(grp) // 2]
        pos_bp = rep["_pos_bp"]
        start = max(1, pos_bp - half + 1)
        end = min(max_len, start + args.window_bp - 1)
        if end - start + 1 != args.window_bp:
            continue

        pvals = [float(g["p_value"]) for g in grp if g.get("p_value") is not None and float(g["p_value"]) > 0]
        min_p = min(pvals) if pvals else None
        neg_log10_p = round(-math.log10(min_p), 4) if min_p is not None else None
        pves = [float(g["pve_pct"]) for g in grp if g.get("pve_pct") is not None]
        max_pve = max(pves) if pves else None
        genes = sorted({str(g["gene_id"]) for g in grp if g.get("gene_id")})
        stresses = sorted({str(g["stress_category"]) for g in grp if g.get("stress_category")})
        traits = sorted({str(g["trait_name"]) for g in grp if g.get("trait_name")})
        papers = sorted({str(g["paper_id"]) for g in grp if g.get("paper_id")})

        split_map = RICE_CHR_SPLIT if ens_sp == "oryza_sativa" else WHEAT_CHR_SPLIT
        eval_split = split_map.get(ch, "train")

        region_key = f"{ch}:{start}..{end}:1"
        pos_coords_by_sp_chr[(ens_sp, ch)].append(pos_bp)
        pos_entries.append({
            "locus_id": f"{'OS' if ens_sp == 'oryza_sativa' else 'TA'}_{ch}_{pos_bp}",
            "ensembl_species": ens_sp,
            "species": rep["species"],
            "assembly": rep["_std_asm"],
            "chromosome": ch,
            "pos_bp": pos_bp,
            "window_start": start,
            "window_end": end,
            "region_key": region_key,
            "label": 1,
            "control_type": "curated_trait_locus",
            "stress_categories": ";".join(stresses),
            "primary_stress": stresses[0],
            "trait_names": ";".join(traits[:5]),
            "min_p_value": min_p,
            "neg_log10_p": neg_log10_p,
            "max_pve_pct": max_pve,
            "curated_gene_ids": ";".join(genes) if genes else None,
            "n_supporting_observations": len(grp),
            "source_papers": ";".join(papers),
            "eval_split": eval_split,
        })

    # ------------------------------------------------------------------
    # 2. Fetch real 1,024 bp reference DNA windows for all positive loci
    # ------------------------------------------------------------------
    pos_seqs: dict[tuple[str, str], str] = {}
    for ens_sp in ("oryza_sativa", "triticum_aestivum"):
        sp_regions = [e["region_key"] for e in pos_entries if e["ensembl_species"] == ens_sp]
        if not sp_regions:
            continue
        print(f"Fetching {len(sp_regions)} positive {args.window_bp} bp DNA windows from Ensembl Plants ({ens_sp})...")
        fetched = batch_fetch_dna(ens_sp, sp_regions)
        for rk, seq in fetched.items():
            pos_seqs[(ens_sp, rk)] = seq

    valid_positives: list[dict[str, Any]] = []
    for e in pos_entries:
        seq = pos_seqs.get((e["ensembl_species"], e["region_key"]))
        if not seq or len(seq) != args.window_bp or n_fraction(seq) > 0.05:
            continue
        e["dna_sequence"] = seq.upper()
        e["gc_content"] = gc_fraction(seq)
        valid_positives.append(e)

    print(f"Valid positive DNA windows (N <= 5%): {len(valid_positives)} / {len(pos_entries)}")

    # ------------------------------------------------------------------
    # 3. Sample chromosome-matched, GC-matched negative controls (>=250 kb away)
    # ------------------------------------------------------------------
    cand_regions_by_sp: dict[str, list[tuple[int, str, int, int, int]]] = defaultdict(list)
    n_candidates_per_pos = 5

    for pos_idx, e in enumerate(valid_positives):
        ens_sp = e["ensembl_species"]
        ch = e["chromosome"]
        max_len = chr_lengths[ens_sp][ch]
        known = pos_coords_by_sp_chr[(ens_sp, ch)]
        margin = max(50_000, half + 1000)
        picked = 0
        tries = 0
        while picked < n_candidates_per_pos and tries < 200:
            tries += 1
            cand_bp = rng.randint(margin, max_len - margin)
            if all(abs(cand_bp - kp) >= args.neg_min_dist_bp for kp in known):
                st = cand_bp - half + 1
                en = st + args.window_bp - 1
                rk = f"{ch}:{st}..{en}:1"
                cand_regions_by_sp[ens_sp].append((pos_idx, rk, cand_bp, st, en))
                picked += 1

    neg_cand_seqs: dict[tuple[str, str], str] = {}
    for ens_sp, cands in cand_regions_by_sp.items():
        unique_rks = sorted({c[1] for c in cands})
        print(f"Fetching {len(unique_rks)} candidate negative background windows from Ensembl Plants ({ens_sp})...")
        fetched = batch_fetch_dna(ens_sp, unique_rks)
        for rk, seq in fetched.items():
            neg_cand_seqs[(ens_sp, rk)] = seq

    cands_by_pos_idx: dict[int, list[tuple[str, int, int, int]]] = defaultdict(list)
    for ens_sp, cands in cand_regions_by_sp.items():
        for pos_idx, rk, cand_bp, st, en in cands:
            cands_by_pos_idx[pos_idx].append((rk, cand_bp, st, en))

    neg_entries: list[dict[str, Any]] = []
    used_neg_rks: set[tuple[str, str]] = set()
    for pos_idx, e in enumerate(valid_positives):
        ens_sp = e["ensembl_species"]
        target_gc = e["gc_content"]
        best = None
        best_gc_diff = 999.0
        for rk, cand_bp, st, en in cands_by_pos_idx.get(pos_idx, []):
            if (ens_sp, rk) in used_neg_rks:
                continue
            seq = neg_cand_seqs.get((ens_sp, rk))
            if not seq or len(seq) != args.window_bp or n_fraction(seq) > 0.05:
                continue
            gc = gc_fraction(seq)
            diff = abs(gc - target_gc)
            if diff < best_gc_diff:
                best_gc_diff = diff
                best = (rk, cand_bp, st, en, seq.upper(), gc)
        if best is None:
            continue
        rk, cand_bp, st, en, seq, gc = best
        used_neg_rks.add((ens_sp, rk))
        neg_entries.append({
            "locus_id": f"NEG_{'OS' if ens_sp == 'oryza_sativa' else 'TA'}_{e['chromosome']}_{cand_bp}",
            "ensembl_species": ens_sp,
            "species": e["species"],
            "assembly": e["assembly"],
            "chromosome": e["chromosome"],
            "pos_bp": cand_bp,
            "window_start": st,
            "window_end": en,
            "region_key": rk,
            "label": 0,
            "control_type": f"gc_matched_bg_ge{args.neg_min_dist_bp // 1000}kb",
            "stress_categories": "background_control",
            "primary_stress": "background_control",
            "trait_names": "non_associated_background",
            "min_p_value": None,
            "neg_log10_p": None,
            "max_pve_pct": None,
            "curated_gene_ids": None,
            "n_supporting_observations": 0,
            "source_papers": f"matched_to:{e['locus_id']}",
            "eval_split": e["eval_split"],
            "dna_sequence": seq,
            "gc_content": gc,
        })

    dna_rows = valid_positives + neg_entries
    df_dna = pd.DataFrame(dna_rows)
    # Hard leakage assertion: zero chromosome overlap within each species across train/val/test
    for sp in df_dna["species"].unique():
        sub = df_dna[df_dna["species"] == sp]
        c_tr = set(sub[sub["eval_split"] == "train"]["chromosome"])
        c_va = set(sub[sub["eval_split"] == "val"]["chromosome"])
        c_te = set(sub[sub["eval_split"] == "test"]["chromosome"])
        assert c_tr.isdisjoint(c_va) and c_tr.isdisjoint(c_te) and c_va.isdisjoint(c_te), f"Chromosome leakage in {sp}!"

    dna_parquet = out_dir / "dna_locus_benchmark.parquet"
    df_dna.to_parquet(dna_parquet, index=False)

    # ------------------------------------------------------------------
    # 4. Build Protein BioFM Benchmark (curated stress genes + matched bg)
    # ------------------------------------------------------------------
    curated_gene_meta: dict[str, dict[str, Any]] = {}
    for rec in records:
        gid = rec.get("gene_id")
        if not gid:
            continue
        sp = rec["species"]
        ch = normalize_chrom(sp, rec.get("chromosome"))
        if not ch:
            continue
        ens_sp = "oryza_sativa" if sp == "Oryza sativa" else "triticum_aestivum"
        split_map = RICE_CHR_SPLIT if ens_sp == "oryza_sativa" else WHEAT_CHR_SPLIT
        if gid not in curated_gene_meta:
            curated_gene_meta[gid] = {
                "gene_id": gid,
                "gene_symbol": rec.get("gene_symbol"),
                "species": sp,
                "ensembl_species": ens_sp,
                "chromosome": ch,
                "eval_split": split_map.get(ch, "train"),
                "stresses": set(),
                "traits": set(),
                "papers": set(),
                "min_p": rec.get("p_value"),
            }
        curated_gene_meta[gid]["stresses"].add(rec["stress_category"])
        curated_gene_meta[gid]["traits"].add(rec["trait_name"])
        curated_gene_meta[gid]["papers"].add(rec["paper_id"])
        if rec.get("p_value") is not None:
            prev = curated_gene_meta[gid]["min_p"]
            curated_gene_meta[gid]["min_p"] = min(prev, rec["p_value"]) if prev is not None else rec["p_value"]

    print(f"Fetching canonical protein sequences for {len(curated_gene_meta)} unique curated genes from Ensembl Plants...")
    pos_prot_seqs = batch_fetch_proteins(sorted(curated_gene_meta.keys()))

    prot_pos_rows: list[dict[str, Any]] = []
    pos_gene_ids_set = set(curated_gene_meta.keys())
    pos_prot_by_sp_chr: Counter[tuple[str, str]] = Counter()
    for gid, meta in sorted(curated_gene_meta.items()):
        seq = pos_prot_seqs.get(gid)
        if not seq:
            continue
        pos_prot_by_sp_chr[(meta["ensembl_species"], meta["chromosome"])] += 1
        prot_pos_rows.append({
            "protein_record_id": f"PROT_POS_{gid}",
            "gene_id": gid,
            "gene_symbol": meta["gene_symbol"],
            "species": meta["species"],
            "chromosome": meta["chromosome"],
            "label": 1,
            "control_type": "curated_stress_gene",
            "stress_categories": ";".join(sorted(meta["stresses"])),
            "trait_names": ";".join(sorted(meta["traits"])[:5]),
            "min_p_value": meta["min_p"],
            "source_papers": ";".join(sorted(meta["papers"])),
            "eval_split": meta["eval_split"],
            "protein_sequence": seq,
            "protein_length_aa": len(seq),
        })

    # Sample chromosome-matched background protein-coding genes from non-associated regions
    bg_gene_candidates: dict[str, tuple[str, str, str]] = {}  # gid -> (ens_sp, sp_name, chrom)
    for (ens_sp, ch), needed in sorted(pos_prot_by_sp_chr.items()):
        sp_name = "Oryza sativa" if ens_sp == "oryza_sativa" else "Triticum aestivum"
        max_len = chr_lengths[ens_sp].get(ch, 0)
        known = pos_coords_by_sp_chr.get((ens_sp, ch), [])
        found_on_chr: list[str] = []
        tries = 0
        while len(found_on_chr) < needed * 2 and tries < 18:
            tries += 1
            win_start = rng.randint(200_000, max(300_000, max_len - 600_000))
            win_end = min(max_len, win_start + 400_000)
            if any(win_start - args.neg_min_dist_bp <= kp <= win_end + args.neg_min_dist_bp for kp in known):
                continue
            ov = ensembl_get(f"/overlap/region/{ens_sp}/{ch}:{win_start}..{win_end}?feature=gene")
            if isinstance(ov, list):
                for g in ov:
                    gid = g.get("id")
                    if g.get("biotype") == "protein_coding" and gid and gid not in pos_gene_ids_set and gid not in bg_gene_candidates:
                        bg_gene_candidates[gid] = (ens_sp, sp_name, ch)
                        found_on_chr.append(gid)
                        if len(found_on_chr) >= needed * 2:
                            break
            time.sleep(0.12)

    print(f"Fetching canonical protein sequences for {len(bg_gene_candidates)} background genes from Ensembl Plants...")
    bg_prot_seqs = batch_fetch_proteins(sorted(bg_gene_candidates.keys()))

    prot_neg_rows: list[dict[str, Any]] = []
    bg_taken_per_chr: Counter[tuple[str, str]] = Counter()
    for gid, (ens_sp, sp_name, ch) in sorted(bg_gene_candidates.items()):
        if bg_taken_per_chr[(ens_sp, ch)] >= pos_prot_by_sp_chr[(ens_sp, ch)]:
            continue
        seq = bg_prot_seqs.get(gid)
        if not seq:
            continue
        bg_taken_per_chr[(ens_sp, ch)] += 1
        split_map = RICE_CHR_SPLIT if ens_sp == "oryza_sativa" else WHEAT_CHR_SPLIT
        prot_neg_rows.append({
            "protein_record_id": f"PROT_BG_{gid}",
            "gene_id": gid,
            "gene_symbol": None,
            "species": sp_name,
            "chromosome": ch,
            "label": 0,
            "control_type": f"chr_matched_bg_gene_ge{args.neg_min_dist_bp // 1000}kb",
            "stress_categories": "background_control",
            "trait_names": "non_associated_background_protein",
            "min_p_value": None,
            "source_papers": "ensembl_plants_background",
            "eval_split": split_map.get(ch, "train"),
            "protein_sequence": seq,
            "protein_length_aa": len(seq),
        })

    prot_rows = prot_pos_rows + prot_neg_rows
    df_prot = pd.DataFrame(prot_rows)
    prot_parquet = out_dir / "protein_eval_benchmark.parquet"
    df_prot.to_parquet(prot_parquet, index=False)

    # ------------------------------------------------------------------
    # 5. Emit eval_manifest.json and checksums.sha256
    # ------------------------------------------------------------------
    mean_pos_gc = round(float(df_dna[df_dna["label"] == 1]["gc_content"].mean()), 4)
    mean_neg_gc = round(float(df_dna[df_dna["label"] == 0]["gc_content"].mean()), 4)

    manifest = {
        "benchmark_name": "BD-CropResilience-BioFM-Eval v1.0",
        "source_dataset": args.dataset.as_posix(),
        "seed": args.seed,
        "window_bp": args.window_bp,
        "ld_collapse_bp": args.ld_collapse_bp,
        "negative_min_distance_bp": args.neg_min_dist_bp,
        "assembly_purity_policy": "Strict exact assembly match (IRGSP-1.0 for Oryza sativa; IWGSC RefSeq v1.0 for Triticum aestivum). Cross-assembly records are excluded from DNA coordinate windows.",
        "excluded_non_matching_assembly_records": dict(excluded_assembly_counts),
        "chromosome_split_protocol": {
            "oryza_sativa": RICE_CHR_SPLIT,
            "triticum_aestivum": WHEAT_CHR_SPLIT,
            "chromosome_leakage_verified": True,
        },
        "dna_benchmark": {
            "file": dna_parquet.as_posix(),
            "total_sequences": int(len(df_dna)),
            "positive_loci": int((df_dna["label"] == 1).sum()),
            "negative_controls": int((df_dna["label"] == 0).sum()),
            "mean_positive_gc": mean_pos_gc,
            "mean_negative_gc": mean_neg_gc,
            "gc_delta_abs": round(abs(mean_pos_gc - mean_neg_gc), 4),
            "by_species": df_dna.groupby(["species", "label"]).size().unstack(fill_value=0).to_dict(orient="index"),
            "by_split": df_dna.groupby(["eval_split", "label"]).size().unstack(fill_value=0).to_dict(orient="index"),
            "with_quantitative_pvalue": int(df_dna["neg_log10_p"].notna().sum()),
        },
        "protein_benchmark": {
            "file": prot_parquet.as_posix(),
            "total_proteins": int(len(df_prot)),
            "positive_stress_genes": int((df_prot["label"] == 1).sum()),
            "negative_background_genes": int((df_prot["label"] == 0).sum()),
            "by_species": df_prot.groupby(["species", "label"]).size().unstack(fill_value=0).to_dict(orient="index") if len(df_prot) else {},
            "by_split": df_prot.groupby(["eval_split", "label"]).size().unstack(fill_value=0).to_dict(orient="index") if len(df_prot) else {},
        },
        "target_foundation_models": [
            "AgroNT (InstaDeep plant DNA LM)",
            "PlantCAD / PlantCAD2 (plant genomic FM)",
            "Evo 2 / Nucleotide Transformer v2 (general genomic FMs)",
            "ESM-2 / ProtTrans / SaProt (protein FMs on protein_eval_benchmark.parquet)",
        ],
    }

    manifest_path = out_dir / "eval_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    checksum_files = [dna_parquet, prot_parquet, manifest_path]
    lines = []
    for fp in sorted(checksum_files, key=lambda p: p.as_posix()):
        rel = fp.resolve().relative_to(Path.cwd().resolve()).as_posix()
        lines.append(f"{sha256_file(fp)}  {rel}")
    (out_dir / "checksums.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        f"\nBuilt BioFM Evaluation Suite in {out_dir}:\n"
        f"  DNA benchmark:     {len(df_dna)} sequences ({len(valid_positives)} pos / {len(neg_entries)} GC-matched neg, "
        f"GC pos={mean_pos_gc:.3f} vs neg={mean_neg_gc:.3f}, |ΔGC|={abs(mean_pos_gc - mean_neg_gc):.4f})\n"
        f"  Protein benchmark: {len(df_prot)} proteins ({len(prot_pos_rows)} curated stress genes / {len(prot_neg_rows)} chr-matched bg)\n"
        f"  Manifest:          {manifest_path}"
    )


if __name__ == "__main__":
    main()
