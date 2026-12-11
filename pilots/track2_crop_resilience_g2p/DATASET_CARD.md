# AIDaR-BD Dataset Card: Track 2 — Bangladesh Crop Resilience Genotype-to-Phenotype & BioFM Evaluation Suite (`BD-CropResilience-G2P`)

## 1. Summary

- **Dataset ID:** `aidar-bd-track2-crop-g2p-v2`
- **Track:** Track 2 — Climate-Resilient Crops & Agriculture (DeepBio BioFM Evaluation Wave 2)
- **Version:** `v2.0`
- **Release Date:** `2026-12-11`
- **AIDaR-BD Readiness Level:** **L4 — AI/ML & Discovery Ready (Strict v2.0)** (`100.0 / 100` automated score via `scripts/validate_and_score.py`)
- **Primary Schema:** `schemas/crop_g2p_v1.schema.json`
- **Curated Corpus:** **992** provenance-verified QTL and GWAS records (**678** unique loci) across **10** CC BY 4.0 open-access Bangladesh crop studies spanning **all 12 rice chromosomes** (*Oryza sativa*) and **14 wheat chromosomes** (*Triticum aestivum*) across 5 stress/trait domains (`salinity`, `submergence`/flooded, `drought`/AWD, `wheat_blast`, `biotic_other`/spot blotch, and `agronomic_baseline`).
- **BioFM Evaluation Suite (`biofm_eval/`):**
  - **DNA Locus Benchmark (`dna_locus_benchmark.parquet`):** **890** real 1,024 bp reference DNA windows from Ensembl Plants (`IRGSP-1.0` & `IWGSC RefSeq v1.0`): **445** LD-collapsed (≥10 kb) positive loci paired 1:1 with chromosome-matched, GC-matched background controls (≥250 kb away, `|ΔGC| = 0.0128`) under **strict chromosome-held-out** `train`/`val`/`test` splits.
  - **Protein Stress-Gene Benchmark (`protein_eval_benchmark.parquet`):** **444** real canonical crop proteins from Ensembl Plants (**222** curated stress-associated `OsXXg...` genes paired 1:1 with **222** chromosome-matched background proteins ≥250 kb from associated loci).

## 2. Foundation Model Evaluation Tasks & Zero-GPU Baselines

Designed for benchmarking DNA and Protein Foundation Models (**AgroNT, PlantCAD/PlantCAD2, Evo 2, Nucleotide Transformer v2, ESM-2, ProtTrans, SaProt**) on Bangladesh climate-resilience genomics:

| Eval Task | Split Protocol | Zero-GPU Reference Baseline | Test Metric |
| :--- | :--- | :--- | :--- |
| **Task 1A — GC-Shortcut Sanity Check** | Unseen chromosomes (`n=102`) | GC-only Logistic Regression | `AUROC = 0.5473` *(confirms GC-matched controls prevent base-composition shortcuts)* |
| **Task 1B — DNA Locus Classification** | Unseen chromosomes (`Chr11/12`, `5B/6D`, `n=102`) | DNA 4–5mer TF-IDF + L2 LogReg | `AUROC = 0.6090`, `AUPRC = 0.6660` |
| **Task 1C — Cross-Species Transfer (`Rice → Wheat`)** | Zero-shot across species (`n=124`) | DNA 4–5mer TF-IDF + L2 LogReg | `AUROC = 0.7466`, `AUPRC = 0.7593` |
| **Task 2 — Quantitative `-log10(p)` Ranking** | Unseen chromosomes (`n=28`) | DNA 4–5mer TF-IDF + Ridge | `Spearman ρ = 0.0411` *(bag-of-k-mers fails; key BioFM challenge)* |
| **Task 3 — Protein Stress-Gene Classification** | Unseen chromosomes (`n=28`) | Protein AA 1–2mer TF-IDF + L2 LogReg | `AUROC = 0.3418`, `AUPRC = 0.4343` *(baseline for ESM-2/ProtTrans/SaProt)* |

> **Strict Assembly Purity:** Only records matching live Ensembl Plants assemblies (`IRGSP-1.0` for rice, `IWGSC RefSeq v1.0` for wheat) enter DNA coordinate window extraction. Cross-assembly studies (`PMC13258015` IWGSC RefSeq v2.1; `PMC9569796` Indica `CM020682.1`), cM-only QTLs (`PMC6692794`), and unplaced `UN` markers are explicitly logged in `biofm_eval/eval_manifest.json` and excluded from DNA windows to prevent coordinate-shift artifacts.

## 3. Source Corpus & Open-Access Licensing (10 CC BY 4.0 Studies)

> Discovered via **OpenAlex** (https://developers.openalex.org/), retrieved via **`paper-finder`** (PMC S3 + OpenAlex), and grounded to reference sequences via **Ensembl Plants REST API** (https://useast.ensembl.org/index.html, https://github.com/Ensembl/ensembl-rest/wiki). Restrictive non-derivative papers (e.g., `PMC11182691`, CC BY-NC-ND) were explicitly excluded in `discovered_sources.json`.

| Paper ID | DOI | Crop / Stress | Population / Bangladesh Context | Year | License | Verified Records |
| :--- | :--- | :--- | :--- | :---: | :--- | :---: |
| `PMC6692794` | `10.1186/s12284-019-0319-5` | Rice / `salinity` | Capsule × BRRI dhan29 (Coastal BD) | 2019 | CC BY 4.0 | 27 |
| `PMC9569374` | `10.1038/s41598-022-21737-9` | Rice / `salinity` | Horkuch × IR29 (Coastal BD; DU & BRRI) | 2022 | CC BY 4.0 | 14 |
| `PMC7532450` | `10.1038/s41598-020-72735-8` | Wheat / `wheat_blast` | CIMMYT nurseries (Jashore, BD) | 2020 | CC BY 4.0 | 296 |
| `PMC8570475` | `10.1371/journal.pone.0259456` | Rice / `salinity` | 176 Bangladesh rice landraces (DU, Dhaka; `OsXXg` genes) | 2021 | CC BY 4.0 | 313 |
| `PMC6646650` | `10.1186/s12284-019-0307-9` | Rice / `submergence` & `drought` (CF/AWD) | BAAP (Mymensingh, BD; grain/shoot arsenic) | 2019 | CC BY 4.0 | 74 |
| `PMC7841440` | `10.3389/fgene.2020.613217` | Wheat / `biotic_other` (Spot blotch) | 139 South Asia lines (BARI Jamalpur, BD & India; `TraesCS` genes) | 2021 | CC BY 4.0 | 44 |
| `PMC13258015` | `10.1371/journal.pone.0349201` | Wheat / `wheat_blast` | 432 Bangladesh common wheat genotypes (Jashore, BD) | 2026 | CC BY 4.0 | 45 |
| `PMC9569796` | `10.3390/ijms231911376` | Rice / `salinity` (reproductive) | Hasawi × BRRI dhan28 (BD mega-variety) | 2022 | CC BY 4.0 | 40 |
| `PMC7644878` | `10.3389/fpls.2020.576479` | Rice / `salinity` (hydroponic & soil) | Bengal & Assam Aus Panel (300 cultivars) | 2020 | CC BY 4.0 | 94 |
| `PMC6129953` | `10.3389/fpls.2018.01223` | Rice / `agronomic_baseline` (yield & flowering) | BAAP (Mymensingh & Madhupur, BD; AWD/CF) | 2018 | CC BY 4.0 | 45 |

## 4. Verification & Reproduction

- **Deterministic Provenance Verification (`verify_provenance.py`):** `992 / 992` verified (`0` rejected), `100%` portable relative paths.
- **Leakage-Free ML Splits (`ml_ready/`):** 99 `(chromosome, paper_id)` groups (`overlap = 0`): `train=694`, `val=149`, `test=149`.
- **Reproduce End-to-End:**
  ```bash
  uv run scripts/run_pipeline.py --config configs/track2_crop_g2p.json
  uv run scripts/build_biofm_eval.py
  uv run scripts/eval_biofm_baseline.py
  ```
