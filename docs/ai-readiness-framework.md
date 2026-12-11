# AIDaR-BD AI Data Readiness Framework (v2.0, L0–L4)

To prevent over-claiming "AI readiness" on unverified or non-reproducible tables, AIDaR-BD defines a strict **5-Level AI Data Readiness Rubric (v2.0)** enforced programmatically by `scripts/validate_and_score.py`.

---

## 1. Readiness Maturity Levels

| Level | Label | Operational Definition | Typical Usability |
| :---: | :--- | :--- | :--- |
| **L0** | **Unstructured / Non-Compliant** | Raw PDFs/spreadsheets, or any Zero-Mock violation (missing local source grounding). | Human reading only |
| **L1** | **Digitized / Draft** | Extracted into tables with partial structure, unverified provenance, and mixed formats. | Exploratory cleaning only |
| **L2** | **Schema-Normalized** | Validates against a formal JSON Schema with controlled vocabularies and lightweight file-level provenance (e.g., large-run unverified first pass). | Preliminary meta-analysis |
| **L3** | **Provenance-Verified (Tabular Ready)** | Passes deterministic provenance verification (`verify_provenance.py`) with per-field quotes and PDF bounding boxes / Excel cell coordinates / XML IDs, plus a Dataset Card. | Publication-grade meta-analysis & audit |
| **L4** | **AI/ML & Discovery Ready (Strict v2.0)** | Meets L3 **plus** 100% portable repo-relative provenance paths, multi-paper coverage (`>= 2` studies), verified leakage-free grouped splits (`train`/`val`/`test`, overlap = 0), deduplicated entity/locus view, typed Parquet exports, valid `checksums.sha256`, and reproducible preprocessing scripts. | Reproducible ML/BioFM training, benchmarking & discovery pipelines |

---

## 2. Automated 100-Point Scoring Rubric (v2.0)

1. **Schema Conformance (20 pts):** 100% Draft 2020-12 JSON Schema validation and domain bounds checks (`0 <= % <= 100`).
2. **Deterministic Provenance & Portability (30 pts):**
   - Local file grounding (Zero-Mock check): 8 pts
   - Per-field verbatim source quotes (`provenance.fields.*.target_text`): 10 pts
   - Verified PDF bounding boxes / Excel `cell_coordinates` / XML IDs + zero rejected records: 8 pts
   - **Portable repo-relative POSIX paths** (zero hardcoded `/Users/...` paths): 4 pts
3. **Completeness & Null Discipline (15 pts):** Core domain field coverage (10 pts) + zero placeholder strings (`"N/A"`, `"TBD"`, `"unknown"`) (5 pts).
4. **Interoperability & Metadata Hygiene (15 pts):** Persistent DOIs (3 pts), explicit `license`/`permissive_license` (3 pts), Bangladesh geography (3 pts), temporal or genomic assembly context (3 pts), and live-verified `NCBITaxon` / ontology IDs (`DOID`, `TO`) (3 pts).
5. **ML/AI Readiness, Reproducibility & Documentation (20 pts):**
   - `DATASET_CARD.md` + `discovered_sources.json` manifest: 4 pts
   - Machine-readable JSON Schema + exports: 4 pts
   - Typed `.parquet` artifacts (`observations`, `train`, `val`, `test`, `unique_loci`) + verified leakage-free splits (`qc_report.json` with `group_overlap_count == 0`): 6 pts
   - Validated `checksums.sha256` manifest + reproducible extraction script in repo: 6 pts

---

## 3. Strict L4 Promotion Gate

A dataset earns **L4** *only* if ALL of the following pass simultaneously:
- Total score `>= 90 / 100`
- Schema Conformance `= 20 / 20`
- Provenance & Portability `>= 27 / 30` with **100% portable paths**
- At least `2` independent open-access publications
- Typed Parquet exports present, **zero-leakage splits verified**, and **all SHA-256 checksums pass**
