# AIDaR-BD AI Data Readiness Framework (L0–L4)

To ensure scientific datasets from Bangladesh are genuinely usable for statistical meta-analysis, machine learning, and AI-assisted discovery—without sacrificing scientific traceability—AIDaR-BD defines a **5-Level AI Data Readiness Rubric** paired with an automated 100-point scoring rubric implemented in `scripts/validate_and_score.py`.

---

## 1. Readiness Maturity Levels

| Level | Label | Operational Definition | Typical Usability |
| :---: | :--- | :--- | :--- |
| **L0** | **Unstructured / Siloed** | Raw PDFs, scanned lab notebooks, or unformatted spreadsheets with no schema or metadata. | Human reading only |
| **L1** | **Digitized / Tabular** | Extracted into CSV/JSON tables, but heterogeneous column names, mixed units, and unverified provenance. | Exploratory analysis after heavy cleaning |
| **L2** | **Schema-Normalized** | Conforms to a formal JSON Schema with standardized field types, controlled vocabularies, and normalized units; carries lightweight file-level provenance (`paper_id`, `file_path`, `page_number`). | Preliminary meta-analysis (unverified LLM first pass) |
| **L3** | **Provenance-Verified (AIDaR-BD Standard)** | Passes deterministic provenance verification (`verify_provenance.py`) with per-field verbatim quotes and PDF bounding boxes or spreadsheet cell coordinates, plus an open license and Dataset Card. | Publication-grade meta-analysis & trustworthy AI modeling |
| **L4** | **Benchmark & Discovery Ready** | Meets L3 plus multi-study harmonization, ontology/identifier alignment (DOI, PMCID, NCBI TaxID, Bangladesh division/district codes), explicit missingness/uncertainty bounds, and ML-ready splits/exports. | Foundation-model evaluation, forecasting benchmarks & policy pipelines |

---

## 2. Automated 100-Point Readiness Score

`scripts/validate_and_score.py` evaluates any curated JSON dataset against five weighted dimensions:

### Dimension 1: Schema Conformance (25 points)
- Every record validates against the target JSON Schema (required fields present, exact types, valid enums, valid numeric bounds such as `0 <= percentage <= 100`).
- Zero invalid or out-of-range records.

### Dimension 2: Deterministic Provenance & Grounding (30 points)
- **File-level grounding (10 pts):** 100% of records include `provenance.paper_id` and `provenance.file_path` pointing to an existing local source file (Zero-Mock check).
- **Per-field grounding (10 pts):** Non-null extracted fields are mapped in `provenance.fields.<col>.target_text`.
- **Coordinate verification (10 pts):** Per-field entries include verified normalized `[0, 1]` PDF bounding boxes (`box`) or verified spreadsheet `table_locator` cell coordinates (`cell_coordinates`), confirmed by a side-by-side `.verification_report.json` with zero unresolved rejections.

### Dimension 3: Completeness & Null Discipline (15 points)
- High fill rate across core schema fields (excluding legitimately optional fields like `confidence_interval_95` when unreported).
- Zero placeholder strings (`"N/A"`, `"TBD"`, `"unknown"`, `"mock"`) masquerading as structured values—missing values must be `null`.

### Dimension 4: Interoperability & Metadata Hygiene (15 points)
- Persistent paper identifiers (`doi` and/or `pmcid`) present on records (3 pts).
- Explicit open-access reuse metadata (`license` and `permissive_license`) on every record (3 pts).
- Standardized geographic granularity (Bangladesh administrative division/district) (3 pts) and temporal metadata (`study_period_start_year`, `study_period_end_year`) (3 pts).
- Authoritative taxonomic or ontology alignment (`ncbi_taxon_id` and/or `ontology_id` + `ontology_name`) verified via NCBI Taxonomy / EMBL-EBI OLS (3 pts).

### Dimension 5: Documentation & Open Reusability (15 points)
- Presence of a companion Dataset Card (`DATASET_CARD.md`) documenting scope, limitations, license provenance, and verification summary.
- Machine-readable JSON Schema file linked to the dataset.
- Clean tabular export (`.csv` / `.jsonl`) generated deterministically without losing provenance linkages.

---

## 3. Level Thresholds

- **L4 (Benchmark Ready):** Total score `>= 90`, Schema Conformance `= 25/25`, Provenance `>= 27/30`, and verified across `>= 2` independent source publications.
- **L3 (Provenance-Verified):** Total score `>= 80` and Provenance `>= 24/30` (requires deterministic verification).
- **L2 (Schema-Normalized):** Total score `>= 60` and Schema Conformance `>= 20/25` (includes large-run unverified first passes).
- **L1 (Digitized / Draft):** Total score `>= 35`.
- **L0 (Unstructured / Non-Compliant):** Total score `< 35` or any Zero-Mock violation (missing local source files).
