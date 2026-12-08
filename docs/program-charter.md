# AIDaR-BD Program Charter

**Full Name:** AI Data Readiness for Scientific Discovery in Bangladesh (AIDaR-BD)  
**Target Community:** Researchers, university faculty, graduate/undergraduate students, clinicians, and open-science labs across Bangladesh  
**Initial Domain Track:** Public Health & Biomedical Sciences (Infectious Disease, Antimicrobial Resistance, Genomics & Epidemiology)

---

## 1. Mission & Rationale

Scientific teams across Bangladesh generate vital empirical evidence in public health, antimicrobial resistance (AMR), vector-borne diseases (such as dengue), maternal and child health, genomics, agriculture, and climate resilience. Yet most of this knowledge remains trapped in unstructured PDFs, heterogeneous supplementary spreadsheets, and non-standardized lab tables—making it inaccessible to modern machine learning, foundation models, meta-analyses, and national decision-support systems.

**AIDaR-BD** transforms fragmented scientific outputs into **AI-ready, schema-validated, provenance-verified datasets** while building local capacity in reproducible scientific data curation across Bangladeshi universities and research laboratories.

---

## 2. Core Principles

1. **Zero-Mock Scientific Integrity:** Every extracted measurement must trace directly to a verified local source document (open-access paper PDF, XML, or supplementary table). Missing data is explicitly represented as `null`—never inferred or synthesized.
2. **Cell-Level Deterministic Provenance:** Adopting the `dataset-curator` verification architecture, every record links its normalized values to verbatim source text, page coordinates (`box`), or spreadsheet cell locators (`sheet_name`, `row_index`, `cell_coordinates`).
3. **Dual Verbatim + Normalized Representation:** Top-level fields adhere strictly to machine-readable schemas, units, and controlled vocabularies, while `provenance.fields` preserves the authors' exact verbatim text for peer review and auditability.
4. **FAIR & Locally Contextualized:** Datasets follow Findable, Accessible, Interoperable, and Reusable (FAIR) standards while explicitly encoding Bangladesh-specific administrative geography (division, district, urban/rural setting), local pathogen surveillance context, and ethical/open-license compliance.
5. **Open Capacity Building:** Every schema, SOP, scoring script, and training module is open-source so any university department or student research group can run reproducible curation sprints.

---

## 3. Four Strategic Pillars

| Pillar | Focus | Core Outputs |
| :--- | :--- | :--- |
| **Pillar 1: Standards & Schemas** | Define domain-specific JSON Schemas, controlled vocabularies, and the 5-level AIDaR-BD AI Data Readiness Rubric (L0–L4). | `schemas/`, `docs/ai-readiness-framework.md` |
| **Pillar 2: Agentic Curation Pipeline** | Operationalize DeepMind Science skills (`literature-search-*`, `paper-finder`, `paper-processing`, `dataset-curator`, `curated-dataset-viewer`) with deterministic provenance auditing. | `docs/curation-sop.md`, `scripts/`, `templates/` |
| **Pillar 3: Flagship Open Datasets** | Curate, audit, and publish community-maintained benchmark datasets starting with Track 1 (Public Health & Biomedical Surveillance in Bangladesh). | `pilots/`, `curation_outputs/` |
| **Pillar 4: University & Lab Capacity Building** | Train faculty, clinicians, and student fellows through hands-on workshops, curation datathons, and reproducible dataset-card publishing. | `docs/capacity-building-curriculum.md` |

---

## 4. Phased 12-Month Roadmap

### Phase 1 (Months 1–3): Foundation & Track 1 Pilot
- Finalize the AIDaR-BD Charter, AI Data Readiness Rubric (L0–L4), and Researcher Curation SOP.
- Release `biomedical_surveillance_v1.schema.json` for infectious disease & AMR literature extraction.
- Complete **Pilot 1** (provenance-verified biomedical dataset from open-access Bangladesh studies) and validate end-to-end QA tooling (`validate_and_score.py`, `merge_curation_outputs.py`).

### Phase 2 (Months 4–6): University Curation Sprints & Scaling
- Launch open-call curation fellowships and 2-day hands-on workshops for Bangladeshi university departments and biomedical research groups.
- Scale Track 1 using parallel subagent curation batches (10–100+ open-access papers across dengue epidemiology, ESBL/carbapenemase AMR surveillance, and pathogen genomics).
- Establish peer-review checkpoints where domain experts inspect verified bounding-box citations in the Curated Dataset Viewer before dataset release.

### Phase 3 (Months 7–9): Multi-Domain Expansion
- Convene working groups to author v1 schemas for additional national priority domains:
  - **Track 2:** Agriculture & Food Security (rice genomics, salinity/submergence tolerance, soil & yield trials)
  - **Track 3:** Climate, Water & Environment (groundwater arsenic/heavy metals, hydrology, air quality)
  - **Track 4:** Biodiversity & Natural Products (medicinal plants, phytochemistry, bioactivity)

### Phase 4 (Months 10–12): Open Benchmark Registry & Sustainability
- Publish versioned, DOI-minted AI-ready datasets (Zenodo / Hugging Face / institutional repositories) with standardized Dataset Cards.
- Host the inaugural **AIDaR-BD Scientific Discovery Datathon**, inviting ML and domain researchers to build forecasting, surveillance, and modeling benchmarks on verified L3/L4 datasets.

---

## 5. Open Governance & Contribution Model

AIDaR-BD operates as an open, community-governed research initiative:

- **Steering Committee:** Representatives from biomedical science, computer science/AI, and open-science communities who oversee ethics, licensing compliance, and domain prioritization.
- **Schema Maintainers:** Domain experts responsible for reviewing schema PRs, controlled vocabularies (e.g., NCBI Taxonomy, DOID/ARO/Crop Ontology, WHO pathogen lists, Bangladesh administrative divisions), and unit normalization rules.
- **Curation Fellows & Reviewers:** Student and researcher contributors who run extraction sprints, verify provenance reports (`rejected_records`, `ungrounded_field_counts`), build held-out human gold benchmarks, and sign off on Dataset Cards.
- **Data Ethics & Privacy Guardrail:** All literature-derived datasets must extract **aggregated, published, de-identified findings** from open-access sources with verified licenses (e.g., CC BY, CC0). No patient-identifiable data (PII) is permitted in AIDaR-BD repositories.

---

## 6. Evidence-Based Benchmarking, Cost Economics & Literature-First Discovery

AIDaR-BD's operational methodology is grounded in Google DeepMind's empirical evaluation of agentic curation (*Accurate Scientific Dataset Curation with Gemini*, Willmore et al., Dec 2026):

1. **Programmatic Gold-Standard Benchmarking (SUSL Protocol):**
   - Rather than relying on LLM auto-raters, each AIDaR-BD domain track establishes a **held-out gold benchmark** of 5–10 open-access Bangladesh papers independently double-curated by two domain fellows.
   - Both **Human R1 vs. R2 inter-curator agreement** and **Agent vs. Gold** accuracy are evaluated strictly via programmatic 1-to-1 exact/tolerance-matched **Precision, Recall, and F1** using `scripts/evaluate_benchmark.py`.
   - Discrepancy audits distinguish missed facts (recall gaps) from over-inclusion (precision gaps), turning weeks of manual curation into rapid expert review.

2. **Cost-Tiered Scaling for University Lab Budgets:**
   - **Small interactive pilots (`<= 10` papers, `<= 100` pages):** Run with `dataset-curator` and automatic per-field deterministic verification (`verify_provenance.py`) to harden schemas and prompts.
   - **Large multi-paper sprints (`10–200+` papers):** Use **Gemini 4 Neon** (~ \$0.22–\$0.38/paper, 0.61–0.63 multi-paper F1 across 12 scientific benchmarks) as the cost-effective default (~ \$25–\$40 per 100 papers), reserving **Gemini 4 Carbon** (~ \$1.05–\$1.19/paper, 0.65–0.68 F1) for dense, supplement-heavy reference runs.

3. **Literature-First Scientific Discovery Capstones:**
   - Curated AIDaR-BD datasets are designed to feed directly into downstream computational discovery inside Antigravity (e.g., spatiotemporal AMR trend and hotspot modeling across Bangladesh divisions, genomic resistance determinant mapping, or cross-species candidate gene prioritization for climate-resilient Bangladeshi crops).

