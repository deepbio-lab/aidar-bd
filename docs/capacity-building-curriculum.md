# AIDaR-BD Capacity-Building Curriculum

**Target Audience:** Undergraduate/graduate researchers, medical & public health fellows, lab managers, and university faculty in Bangladesh  
**Format:** 4-Module Hands-On Workshop (2 full days or 4 × 3-hour weekly lab sessions)  
**Outcome:** Each participant cohort produces, verifies, and publishes at least one **L3 Provenance-Verified Mini-Dataset** with a peer-reviewed Dataset Card.

---

## Module 1: Foundations of AI Data Readiness & FAIR Science (3 Hours)

**Learning Objectives**
- Diagnose why most published scientific tables fail in ML pipelines (mixed units, implicit denominators, missing geography/time metadata, unstandardized pathogen/gene names).
- Apply the **AIDaR-BD L0–L4 AI Data Readiness Rubric** to real Bangladeshi biomedical publications.
- Understand open-access licensing (CC BY, CC0), ethical aggregation, and the **Zero-Mock Scientific Integrity** principle.

**Hands-On Lab**
- Audit 2 open-access Bangladeshi dengue or AMR papers and score their existing tables on the L0–L4 rubric.
- Identify normalization ambiguities (e.g., `n/N (%)`, CLSI vs. EUCAST breakpoints, Dhaka city vs. Dhaka division).

---

## Module 2: Schema Engineering & Semantic Standardization (3 Hours)

**Learning Objectives**
- Design strict JSON Schemas separating normalized analytical fields from verbatim source provenance.
- Map biomedical entities to standard ontologies and controlled vocabularies (NCBI Taxonomy, WHO priority pathogens, ISO dates, standardized Bangladesh administrative divisions).
- Distinguish truly missing values (`null`) from zero measurements (`0`).

**Hands-On Lab**
- Extend `schemas/biomedical_surveillance_v1.schema.json` to support a new local subdomain (e.g., maternal health biomarkers, enteric pathogens, or genomic lineage surveillance).
- Draft a domain-specific `curation_instructions.md` using `templates/curation_instructions_template.md`.

---

## Module 3: Agentic Curation & Deterministic Provenance Verification (3 Hours)

**Learning Objectives**
- Run end-to-end literature search (`literature-search-europepmc` / `literature-search-openalex`), retrieval, and PDF/table decomposition (`paper-processing`).
- Execute dual verbatim + normalized extraction with `dataset-curator`.
- Debug verification failures (`verify_provenance.py` and `.verification_report.json`) and scale to 10+ papers via bounded subagent batches.

**Hands-On Lab**
- Retrieve 2–3 open-access Bangladesh biomedical papers, decompose them into `paper_manifest.json` + page text/images, extract structured surveillance records, and pass `verify_provenance.py` with 100% grounded cells.

---

## Module 4: Interactive Audit, Readiness Scoring & Open Publication (3 Hours)

**Learning Objectives**
- Perform human-in-the-loop quality control using the **Curated Dataset Viewer** (inspecting clickable PDF bounding boxes and source quotes).
- Run `scripts/merge_curation_outputs.py` and `scripts/validate_and_score.py` to generate automated readiness reports, CSV, and JSONL exports.
- Author a transparent **AIDaR-BD Dataset Card** suitable for Zenodo, GitHub, or institutional repositories.

**Capstone Deliverable**
- A pull request to the AIDaR-BD repository containing:
  1. Verified JSON dataset (`>= L3` readiness score)
  2. Automated `readiness_report.json` + CSV/JSONL exports
  3. Completed `DATASET_CARD.md` with full open-access citations and licenses
  4. Peer-review sign-off from one domain reviewer
