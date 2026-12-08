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
│   ├── discovered_sources.schema.json          # Multi-cohort Boolean search & screening manifest schema
│   └── provenance.schema.json                  # Sidecar-compatible provenance schema
├── templates/
│   ├── curation_instructions_template.md       # Shared guidelines (anti-over-inclusion + forward-fill rules)
│   └── dataset_card_template.md                # FAIR + provenance Dataset Card template
├── scripts/
│   ├── merge_curation_outputs.py        # Deterministic per-paper merger (preserves `provenance` & audits)
│   ├── validate_and_score.py            # JSON Schema validator, L0–L4 readiness scorer & CSV/JSONL exporter
│   └── evaluate_benchmark.py            # Programmatic 1-to-1 Precision/Recall/F1 & Human R1 vs. R2 evaluator
├── pilots/
│   └── track1_biomedical_amr_dengue/
│       ├── DATASET_CARD.md              # Full dataset card, source licenses & verification audit
│       ├── curation_instructions.md     # Pilot 1 curation specification
│       ├── discovered_sources.json      # Multi-cohort Europe PMC search & inclusion/exclusion manifest
│       ├── readiness_report.json        # Automated 100-point readiness assessment
│       ├── dataset.csv                  # ML-ready tabular export
│       └── dataset.jsonl                # Line-delimited JSON export with full provenance
├── curation_outputs/
│   ├── aidar_bd_pilot1_biomedical.json  # Merged 60-record verified Pilot 1 dataset
│   ├── PMC9477272.json                  # Verified per-paper output (25/25)
│   ├── PMC9678309.json                  # Verified per-paper output (30/30)
│   └── PMC11813092.json                 # Verified per-paper output (5/5)
└── paper_ids.txt                        # Pilot 1 PMCID list for Curated Dataset Viewer tracking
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

## Quickstart (Reproduce Validation & Scoring)

Requires [`uv`](https://docs.astral.sh/uv/) (Python >= 3.10).

```bash
# 1. Merge verified per-paper outputs while preserving `provenance`
uv run scripts/merge_curation_outputs.py \
  --input-dir curation_outputs \
  --output curation_outputs/aidar_bd_pilot1_biomedical.json

# 2. Validate JSON Schema, compute AIDaR-BD L0–L4 readiness score, and export CSV/JSONL
uv run scripts/validate_and_score.py \
  --dataset curation_outputs/aidar_bd_pilot1_biomedical.json \
  --schema schemas/biomedical_surveillance_v1.schema.json \
  --verification-dir curation_outputs \
  --dataset-card pilots/track1_biomedical_amr_dengue/DATASET_CARD.md \
  --report-out pilots/track1_biomedical_amr_dengue/readiness_report.json \
  --export-csv pilots/track1_biomedical_amr_dengue/dataset.csv \
  --export-jsonl pilots/track1_biomedical_amr_dengue/dataset.jsonl

# 3. Evaluate agentic curation or human inter-curator agreement (programmatic 1-to-1 F1)
uv run scripts/evaluate_benchmark.py \
  --gold curation_outputs/aidar_bd_pilot1_biomedical.json \
  --pred pilots/track1_biomedical_amr_dengue/dataset.csv
```

---

## Contributing & Scaling

Researchers, students, and lab groups in Bangladesh can contribute new datasets or domain schemas (e.g., agriculture, water/climate, biodiversity) by following [docs/curation-sop.md](docs/curation-sop.md) and submitting a pull request using `.github/PULL_REQUEST_TEMPLATE.md`.
