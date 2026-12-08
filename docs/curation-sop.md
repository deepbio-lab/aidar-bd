# AIDaR-BD Researcher Curation SOP

This Standard Operating Procedure (SOP) guides researchers, faculty, and student fellows through creating an **L3/L4 AI-ready scientific dataset** using the DeepMind Science skills ecosystem (`literature-search-europepmc`, `literature-search-openalex`, `paper-finder`, `paper-processing`, `dataset-curator`, and `curated-dataset-viewer`) together with AIDaR-BD's validation toolkit.

---

## Workflow Overview

```
1. Scope & Schema  ──▶  2. Open-Access Search  ──▶  3. Retrieve & Decompose
                                                            │
6. Viewer & Publish ◀──  5. Score & Package    ◀──  4. Extract & Verify Provenance
```

---

## Step 1: Define Scope & Target Schema

1. Select a well-scoped scientific question relevant to Bangladesh (e.g., *antimicrobial resistance prevalence in clinical isolates across Bangladeshi hospitals* or *dengue serotype distribution across divisions*).
2. Reuse an existing schema in `schemas/` (such as `schemas/biomedical_surveillance_v1.schema.json`) or draft a new JSON Schema that separates:
   - **Target measurements:** metric name, numeric value, standardized unit, numerator/denominator (`n_positive`, `sample_size`), uncertainty/CI.
   - **Study & local context:** pathogen/target, specimen type, study population, Bangladesh division/district, study period, assay method.
   - **Mandatory `provenance` object:** aligned with `schemas/provenance.schema.json`.
3. Write shared curation instructions from `templates/curation_instructions_template.md` into `pilots/<pilot_name>/curation_instructions.md`.

---

## Step 2: Open-Access Literature Search

- **Biomedical / Public Health (No API Key Required):** Use `literature-search-europepmc` (`europepmc_api.py search`), which automatically enforces `OPEN_ACCESS:y` and supports `HAS_FT:y`, `PUB_YEAR`, and Boolean filters.
- **Cross-Disciplinary / High-Scale:** Use `literature-search-openalex` (recommended with a free `OPENALEX_API_KEY` configured in Antigravity's plugin **Accounts** tab) and supplement with PubMed or bioRxiv as needed.
- Record all selected identifiers (`PMCID` or `DOI`, one per line) in `./paper_ids.txt` so the **Curated Dataset Viewer** can track live pipeline stages.
- Always check and record the open-access license of every selected article (e.g., CC BY 4.0) before reusing extracted data.

---

## Step 3: Retrieve Local Files & Decompose

**Zero-Mock Rule:** Never extract from abstracts alone or from model memory. Every record must be grounded in a physical file under `data/downloads/<paper_id>/`.

1. **Download full-text PDFs / supplements:**
   - Via `literature-search-europepmc`:
     ```bash
     uv run <EUROPEPMC_SKILL_DIR>/scripts/europepmc_api.py download_pdf <PMCID> \
       --output data/downloads/<PMCID>/main.pdf
     ```
   - Or via `paper-finder` (`get_papers.py`) for multi-publisher PDFs and supplementary spreadsheets.
2. **Decompose synchronously via `paper-processing`:**
   ```bash
   uv run <PAPER_PROCESSING_SKILL_DIR>/scripts/process_paper.py \
     --paper_dir data/downloads/<paper_id> \
     --output_dir data/downloads/<paper_id>/processed
   ```
   - Inspect `data/downloads/<paper_id>/processed/paper_manifest.json` first to inventory pages, tables, figures, and supplements.
   - Read `<pdf_basename>.txt` and cropped figure/page PNGs directly; never open raw `.pdf` files with text-reading tools.

---

## Step 4: Dual Verbatim + Normalized Extraction & Verification

### Scaling Rule
- **1–3 papers:** Curate directly in-context and run automatic per-field provenance verification.
- **> 3 papers:** Delegate 1:1 or in mini-batches (2–5 papers per subagent) with shared guidelines saved on disk. Keep 5–15 concurrent subagents max.
- **Small runs (`<= 10` docs and `<= 100` total pages):** Always populate `provenance.fields` and run `verify_provenance.py` automatically.
- **Larger runs (`> 10` docs or `> 100` total pages):** Write lightweight provenance first, display an unverified-LLM disclaimer, and ask the domain lead before running full per-field verification.

### Extraction Rules
- Populate **top-level keys** with strictly normalized values matching the JSON Schema.
- Populate **`provenance.fields.<column>`** with verbatim `target_text` (exact substring from the PDF or table), `page_number`, optional `row_anchor`, and optional `normalized` value when unit/label normalization occurred.
- Write raw records to `curation_outputs/<paper_id>.raw.json`.

### Deterministic Provenance Verification
Run `dataset-curator`'s verifier on each paper:

```bash
uv run <CURATOR_SKILL_DIR>/scripts/verify_provenance.py \
  --input-json curation_outputs/<paper_id>.raw.json \
  --output-json curation_outputs/<paper_id>.json \
  --paper-directory data/downloads/<paper_id>
```

Inspect `curation_outputs/<paper_id>.json.verification_report.json`:
- If `rejected_records > 0` or `ungrounded_field_counts` is non-empty, fix genuine locator/quote errors (up to 2 repair rounds per paper).
- Never fabricate quotes to bypass verification. Report any remaining rejections transparently.

---

## Step 5: Deterministic Merge, Validation & Readiness Scoring

1. **Merge per-paper verified outputs** without dropping `provenance`:
   ```bash
   uv run scripts/merge_curation_outputs.py \
     --input-dir curation_outputs \
     --output curation_outputs/merged_dataset.json
   ```
2. **Validate schema, check Zero-Mock integrity, compute AIDaR-BD Readiness Level (L0–L4), and export CSV/JSONL:**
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

---

## Step 6: Interactive Expert Audit & Publication

1. Open the merged dataset in the **Curated Dataset Viewer** sidecar (`open_run` / `update_run`).
2. Domain experts click individual cells to inspect the highlighted PDF bounding boxes or spreadsheet coordinates directly inside the source paper.
3. Complete `DATASET_CARD.md` using `templates/dataset_card_template.md`, documenting all source URLs, licenses, readiness score, and known limitations before publishing.
