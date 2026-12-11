# AIDaR-BD: AI Data Readiness for Scientific Discovery in Bangladesh

**AIDaR-BD** is an open-science initiative, standards framework, and agentic curation pipeline designed to transform unstructured scientific literature and experimental outputs from Bangladesh into **AI-ready, schema-validated, provenance-verified datasets**—while building local data-curation capacity across Bangladeshi universities, medical colleges, and research laboratories.

Built on the **DeepMind Science skills** ecosystem (`dataset-curator`, `paper-processing`, `paper-finder`, `literature-search-europepmc`, `literature-search-openalex`, and `curated-dataset-viewer`), AIDaR-BD enforces **Zero-Mock Scientific Integrity** and **cell-level deterministic provenance** so every extracted number links back to its exact verbatim evidence in a downloaded open-access publication.

---

## Repository Architecture

```text
aidar-bd/
├── docs/
│   ├── program-charter.md               # Vision, 4 strategic pillars, 12-month roadmap & governance
│   ├── ai-readiness-framework.md        # 5-level AIDaR-BD AI Data Readiness Rubric (L0–L4) & 100-pt scoring
│   ├── curation-sop.md                  # End-to-end researcher SOP using DeepMind Science skills
│   └── capacity-building-curriculum.md  # 4-module hands-on workshop curriculum for BD universities & labs
├── schemas/
│   ├── biomedical_surveillance_v1.schema.json  # Track 1 v1.1 schema (AMR, dengue, genomics + license/taxon/DOID)
│   ├── crop_g2p_v1.schema.json                 # Track 2 BioFM schema (Bangladesh crop QTL/GWAS + genome bridge + TO)
│   ├── discovered_sources.schema.json          # Multi-cohort Boolean search & screening manifest schema
│   └── provenance.schema.json                  # Sidecar-compatible provenance schema
├── templates/
│   ├── curation_instructions_template.md       # Shared guidelines (anti-over-inclusion + forward-fill rules)
│   └── dataset_card_template.md                # FAIR + provenance Dataset Card template
├── configs/
│   ├── track1_biomedical.json                  # Declarative pipeline config for Track 1
│   └── track2_crop_g2p.json                    # Declarative pipeline config for Track 2
├── scripts/
│   ├── run_pipeline.py                         # Single-command 6-stage reproducible pipeline orchestrator
│   ├── normalize_provenance_paths.py           # Enforces portable repo-relative POSIX provenance paths
│   ├── merge_curation_outputs.py               # Deterministic per-paper merger + duplicate record_id check
│   ├── prepare_ml_dataset.py                   # Deduplication QC, leakage-free group splits, Parquet & SHA-256
│   ├── validate_and_score.py                   # Strict v2.0 JSON Schema + L0–L4 readiness scorer
│   ├── evaluate_benchmark.py                   # Programmatic 1-to-1 Precision/Recall/F1 & Human R1 vs. R2 evaluator
│   ├── build_biofm_eval.py                     # Ensembl Plants DNA (1,024 bp + GC-matched neg) & Protein BioFM eval builder
│   └── eval_biofm_baseline.py                  # Zero-GPU BioFM baseline harness (GC check, k-mer, Rice->Wheat, protein)
├── tests/
│   └── test_pipeline.py                        # Automated pytest suite (schemas, portability, zero-leakage, BioFM eval, F1)
├── .github/workflows/ci.yml                    # Automated CI running both pipelines, BioFM baseline & pytest on every PR
├── pilots/
│   ├── track1_biomedical_amr_dengue/           # Pilot 1: 60 verified AMR & arbovirus records (L4, 100/100)
│   └── track2_crop_resilience_g2p/             # Track 2: 992 verified crop G2P records across 10 papers + BioFM eval suite (L4, 100/100)
├── curation_outputs/
│   ├── aidar_bd_pilot1_biomedical.json         # Merged Pilot 1 verified dataset (60/60)
│   ├── aidar_bd_pilot2_crop_g2p.json           # Merged Track 2 verified dataset (992/992 across 10 CC BY papers)
│   └── <PMCID>.json                            # Per-paper verified outputs + .verification_report.json
├── paper_ids.txt                               # Pilot 1 PMCID list
└── paper_ids_track2.txt                        # Pilot 2 PMCID list
```

---

## Track 1 Pilot Summary (Public Health & Biomedical)

Pilot 1 curates **60 quantitative surveillance records** across **3 CC BY 4.0 open-access publications** from Bangladesh (retrieved via Europe PMC), spanning antimicrobial resistance (community-acquired UTI uropathogens and 20-year pediatric shigellosis trends in urban Dhaka and rural Matlab) and 2023 Dhaka dengue/Zika concurrent transmission & genomics:

| Metric | Pilot 1 Result |
| :--- | :--- |
| **AIDaR-BD Readiness Level** | **L4 — Benchmark & Discovery Ready** (`100.0 / 100`) |
| **Source Publications** | 3 open-access papers (`PMC9477272`, `PMC9678309`, `PMC11813092`) |
| **Verified / Rejected Records** | `60 / 60` verified (`0` rejected by `verify_provenance.py`) |
| **Schema Conformance** | `60 / 60` valid against `biomedical_surveillance_v1.schema.json` |
| **Geographic Scope** | Dhaka & Chattogram Divisions (urban Dhaka & rural Matlab, 2001–2023) |

See [pilots/track1_biomedical_amr_dengue/DATASET_CARD.md](pilots/track1_biomedical_amr_dengue/DATASET_CARD.md) for full citations, open-access licenses, and audit details.

---

## Track 2 Summary (`BD-CropResilience-G2P` & BioFM Evaluation Suite)

Track 2 curates **992 quantitative crop genotype-to-phenotype records** (**678** unique loci) across **10 CC BY 4.0 open-access Bangladesh studies** (rice salinity, flooded/AWD arsenic, yield/flowering, wheat blast, and wheat spot blotch), grounded into a **DNA + Protein Foundation Model Evaluation Suite** (`pilots/track2_crop_resilience_g2p/biofm_eval/`) via Ensembl Plants (`IRGSP-1.0` & `IWGSC RefSeq v1.0`):

| Metric | Track 2 Result |
| :--- | :--- |
| **AIDaR-BD Readiness Level** | **L4 — AI/ML & Discovery Ready (Strict v2.0)** (`100.0 / 100`) |
| **Source Publications** | **10** CC BY 4.0 papers (`PMC6692794`, `PMC9569374`, `PMC7532450`, `PMC8570475`, `PMC6646650`, `PMC7841440`, `PMC13258015`, `PMC9569796`, `PMC7644878`, `PMC6129953`) |
| **Verified / Rejected Records** | `992 / 992` verified (`0` rejected across PDF tables & Excel supplements; `678` unique loci) |
| **Leakage-Free ML Splits** | `train=694`, `val=149`, `test=149` across `99` `(chromosome, paper_id)` groups (`overlap=0`) |
| **BioFM DNA Eval Benchmark** | **890** real 1,024 bp reference sequences (`445` LD-collapsed loci / `445` chromosome- & GC-matched ≥250 kb controls, `|ΔGC|=0.0128`, strict unseen-chromosome test split) |
| **BioFM Protein Eval Benchmark** | **444** real canonical crop proteins (`222` curated stress genes / `222` chromosome-matched background genes) |
| **Zero-GPU Baseline Floors** | DNA unseen-chr `AUROC=0.6090` (vs. GC-only `0.5473`), Rice→Wheat zero-shot `AUROC=0.7466`, `-log10(p)` `Spearman ρ=0.0411`, Protein unseen-chr `AUROC=0.3418` |

See [pilots/track2_crop_resilience_g2p/DATASET_CARD.md](pilots/track2_crop_resilience_g2p/DATASET_CARD.md) for full citations, assembly-purity policy, and BioFM benchmarking protocol.

---

## Quickstart (One-Command Reproducible Pipeline, BioFM Eval & Tests)

Requires [`uv`](https://docs.astral.sh/uv/) (Python >= 3.10).

```bash
# Run the full 6-stage reproducible curation & ML-readiness pipelines
uv run scripts/run_pipeline.py --config configs/track1_biomedical.json
uv run scripts/run_pipeline.py --config configs/track2_crop_g2p.json

# Run the zero-GPU BioFM baseline evaluation harness on chromosome-held-out test splits
uv run scripts/eval_biofm_baseline.py

# Run the automated regression, zero-leakage & BioFM eval integrity test suite
uv run --with pytest --with pandas --with pyarrow --with jsonschema pytest -v tests/test_pipeline.py
```

---

## Contributing & Scaling

Researchers, students, and lab groups in Bangladesh can contribute new datasets or domain schemas (e.g., agriculture, water/climate, biodiversity) by following [docs/curation-sop.md](docs/curation-sop.md) and submitting a pull request using `.github/PULL_REQUEST_TEMPLATE.md`.
