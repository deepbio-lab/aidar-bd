# AIDaR-BD Researcher Curation SOP (v1.1)

This Standard Operating Procedure (SOP) guides researchers, faculty, and student fellows through creating an **L3/L4 AI-ready scientific dataset** using the DeepMind Science skills ecosystem (`literature-search-europepmc`, `literature-search-openalex`, `paper-finder`, `paper-processing`, `dataset-curator`, `embl-ebi-ols`, and `curated-dataset-viewer`) together with AIDaR-BD's validation and benchmarking toolkit. Aligned with Willmore et al. (2026), *Accurate Scientific Dataset Curation with Gemini*.

---

## Workflow Overview

```
1. Scope & Schema  ──▶  2. Multi-Cohort Search  ──▶  3. Retrieve & Decompose
       │                      (discovered_sources.json)          │
       │                                                         ▼
6. Viewer, Benchmark ◀── 5. Merge, Score & Export ◀── 4. Extract, Standardize & Verify
   & Discovery Loop         (L0–L4 + F1 eval)            (Zero-Noise + Forward-Fill)
```

---

## Step 1: Define Scope, Schema & Anti-Noise Guardrails

1. Select a well-scoped scientific question relevant to Bangladesh (e.g., *antimicrobial resistance prevalence in clinical isolates across Bangladeshi hospitals* or *dengue/arbovirus serotype and co-infection surveillance*).
2. Reuse `schemas/biomedical_surveillance_v1.schema.json` (v1.1) or author a domain schema containing:
   - **Publication & reuse compliance:** `paper_id`, `doi`, `license`, `permissive_license`.
   - **Taxonomic & ontology standardization:** canonical name, `ncbi_taxon_id`, `ontology_id`, `ontology_name`.
   - **Target measurements:** `metric_type`, `metric_value`, `metric_unit`, `n_positive`, `sample_size`.
   - **Local study context:** `specimen_or_source`, `population_group`, `assay_or_method`, `location_site`, `bangladesh_division`, `study_period_start_year`, `study_period_end_year`.
   - **Mandatory `provenance` object:** aligned with `schemas/provenance.schema.json`.
3. Copy `templates/curation_instructions_template.md` into `pilots/<pilot_name>/curation_instructions.md` and specify **author-vetted inclusion and exclusion rules** to prevent over-inclusion (e.g., ban secondary citations from Introductions/Discussions, generic section headers, and non-empirical summary tables).

---

## Step 2: Multi-Cohort Open-Access Literature Search (`discovered_sources.json`)

1. Partition discovery into **3–4 structured Boolean cohorts** (e.g., Cohort A: clinical AMR, Cohort B: pediatric/enteric surveillance, Cohort C: molecular/genomic surveillance, Cohort D: outbreak/arbovirus cohorts) across:
   - **Europe PMC** (`literature-search-europepmc`, no API key required, `OPEN_ACCESS:y` enforced automatically).
   - **OpenAlex / PubMed** (`literature-search-openalex` with a free `OPENALEX_API_KEY` configured in Antigravity's plugin **Accounts** tab for maximum PDF + supplement coverage).
2. Deduplicate candidate articles by `DOI / PMCID / PMID` and write a screening manifest conforming to `schemas/discovered_sources.schema.json` (`pilots/<pilot_name>/discovered_sources.json`), documenting each paper's open-access license and `include` / `exclude` rationale.
3. Write included paper IDs (one per line) to `./paper_ids.txt` in the workspace root so the **Curated Dataset Viewer** tracks live pipeline progress.

---

## Step 3: Retrieve Local Files & Decompose

**Zero-Mock Rule:** Never extract from abstracts alone or from model memory. Every record must be grounded in a physical file under `data/downloads/<paper_id>/`.

1. **Download full-text PDFs/XMLs and supplementary tables (`.xlsx`, `.csv`, `.docx`):**
   - Via `paper-finder` (`get_papers.py`, recommended with `OPENALEX_API_KEY` for PDFs + supplements), or
   - Via `literature-search-europepmc` (`europepmc_api.py get_fulltext <PMCID> --format xml --output data/downloads/<PMCID>/main.xml`).
2. **Decompose synchronously via `paper-processing`:**
   ```bash
   uv run <PAPER_PROCESSING_SKILL_DIR>/scripts/process_paper.py \
     --paper_dir data/downloads/<paper_id> \
     --output_dir data/downloads/<paper_id>/processed
   ```
   - Inspect `paper_manifest.json` first to inventory all PDF tables, cropped figures, XML text, and every supplementary spreadsheet tab.
   - Read `<pdf_basename>.txt` / `<name>.parsed.txt` and PNGs directly; never open raw `.pdf` files with text-reading tools.

---

## Step 4: Dual Verbatim + Normalized Extraction, Ontology Mapping & Verification

### Scaling & Cost-Tiering Rule
- **Small interactive pilots (`<= 10` docs and `<= 100` pages):** Curate directly (1–3 papers) or in small subagent batches, populate full `provenance.fields`, and run `verify_provenance.py` automatically.
- **Large batch sprints (`> 10` docs or `> 100` pages):** Delegate 1:1 or 2–5 papers per subagent (5–15 concurrent max) using **Gemini 4 Neon** (~ \$0.22–\$0.38/paper) with lightweight page-level provenance on Pass 1, then opt in to full verification on priority/final releases.

### Extraction & Standardization Rules
- **Grouped Multi-Row Table Forward-Filling:** When a table leaves leading cells blank on continuation rows, carry parent locus/pathogen/cohort/site columns down programmatically before emitting rows.
- **Taxonomic & Ontology Resolution:** Verify `ncbi_taxon_id` and `ontology_id`/`ontology_name` using `embl-ebi-ols` (`search_ols.py`) or `map-ncbi-taxonomy`—never guess IDs from memory.
- **Dual Verbatim + Normalized Extraction:** Store strictly normalized schema values in top-level keys and verbatim `target_text` + optional `normalized`, `page_number`, and `row_anchor` in `provenance.fields.<column>`.
- Write raw records to `curation_outputs/<paper_id>.raw.json` and run deterministic provenance verification:

```bash
uv run <CURATOR_SKILL_DIR>/scripts/verify_provenance.py \
  --input-json curation_outputs/<paper_id>.raw.json \
  --output-json curation_outputs/<paper_id>.json \
  --paper-directory data/downloads/<paper_id>
```

Inspect `curation_outputs/<paper_id>.json.verification_report.json`. Repair genuine quote/locator errors up to 2 rounds; never fabricate quotes.

---

## Step 5: Deterministic Merge, L0–L4 Scoring & Programmatic Benchmark Evaluation

1. **Merge verified per-paper outputs** without stripping `provenance`:
   ```bash
   uv run scripts/merge_curation_outputs.py \
     --input-dir curation_outputs \
     --output curation_outputs/merged_dataset.json
   ```
2. **Validate JSON Schema, score L0–L4 AI Data Readiness, and export CSV/JSONL:**
   ```bash
   uv run scripts/validate_and_score.py \
     --dataset curation_outputs/merged_dataset.json \
     --schema schemas/biomedical_surveillance_v1.schema.json \
     --verification-dir curation_outputs \
     --dataset-card pilots/<pilot_name>/DATASET_CARD.md \
     --report-out pilots/<pilot_name>/readiness_report.json \
     --export-csv pilots/<pilot_name>/dataset.csv \
     --export-jsonl pilots/<pilot_name>/dataset.jsonl
   ```
3. **Programmatic F1 Evaluation Against Held-Out Human Gold Set (SUSL Protocol):**
   When a double-curated human benchmark exists (5–10 papers curated independently by two fellows), measure both inter-curator agreement (`Human R1 vs. R2`) and `Agent vs. Gold` accuracy strictly programmatically (no LLM auto-raters):
   ```bash
   # Measure human inter-curator agreement
   uv run scripts/evaluate_benchmark.py \
     --rater1 gold_rater1.json --rater2 gold_rater2.json

   # Evaluate agentic output against reconciled gold set
   uv run scripts/evaluate_benchmark.py \
     --gold gold_reconciled.json \
     --pred curation_outputs/merged_dataset.json \
     --report-out pilots/<pilot_name>/benchmark_eval.json
   ```

---

## Step 6: Interactive Expert Audit, Publication & Literature-First Discovery

1. Open the merged dataset in the **Curated Dataset Viewer** sidecar (`open_run` / `update_run`) so domain reviewers can click individual cells and verify source highlights.
2. Finalize `DATASET_CARD.md` with full open-access citations, licenses, readiness score, and any benchmark F1 results.
3. Connect the verified dataset directly to downstream discovery tasks (e.g., spatiotemporal AMR trend analysis, outbreak forecasting, or comparative genomics).
