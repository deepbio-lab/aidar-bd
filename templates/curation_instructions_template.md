# Shared Curation Instructions Template (AIDaR-BD)

> Copy this file to `pilots/<pilot_name>/curation_instructions.md` and customize Section 1 for your sprint. When delegating to subagents (>3 papers), point every subagent to this file so all workers follow identical schema, normalization, and provenance rules.

## 1. Domain Scope & Inclusion Criteria

- **Track / Pilot Name:** `<FILL_IN>`
- **Target Schema:** `schemas/biomedical_surveillance_v1.schema.json`
- **Inclusion Criteria:**
  - Open-access empirical studies conducted in Bangladesh (or reporting disaggregated Bangladesh cohorts).
  - Quantitative measurements reported in full-text results or tables/supplements (never abstract-only).
- **Exclusion Criteria:**
  - Review articles, editorials, or secondary citations without original disaggregated data.
  - Unverified or paywalled papers where full text cannot be downloaded locally.

## 2. Core Curation Rules (Strict Zero-Mock Policy)

1. **No Extraction Without Local Files:** Every record MUST cite a physical file downloaded under `data/downloads/<paper_id>/`. Read `data/downloads/<paper_id>/logs.json` (never the shared `data/downloads/logs.json`) and `data/downloads/<paper_id>/processed/paper_manifest.json`.
2. **Never Fabricate Missing Data:** If a field (e.g., `n_positive`, `doi`, `study_period_start_year`) is absent in the paper, set it to `null`. Never use `"N/A"`, `"unknown"`, or estimated numbers.
3. **Dual Verbatim + Normalized Extraction:**
   - Top-level keys hold strictly normalized schema values (exact enums, numeric floats/ints, canonical names).
   - `provenance.fields.<column>` holds the verbatim `target_text` from the paper plus optional `normalized`, `page_number`, and `row_anchor`.
4. **Never Drop `provenance`:** Every output record MUST include a valid `provenance` object.

## 3. Provenance Format

```json
"provenance": {
  "id": "prov-1",
  "paper_id": "PMCXXXXXXX",
  "file_path": "/abs/path/to/data/downloads/PMCXXXXXXX/main.pdf",
  "source_type": "pdf_table",
  "type": "text",
  "page_number": 5,
  "row_anchor": "Meropenem",
  "fields": {
    "target_feature": {
      "target_text": "Meropenem",
      "row_anchor": "Meropenem"
    },
    "metric_value": {
      "target_text": "42.5%",
      "normalized": 42.5,
      "row_anchor": "Meropenem"
    }
  }
}
```

- Valid `source_type`: `pdf_text`, `pdf_table`, `pdf_figure`, `supplement_table`, `supplement_text`, `xml_text`.
- Valid `type`: `text`, `image`.
- `page_number` must be a positive integer (`>= 1`).

## 4. Verification Command (Small Runs `<= 10` Docs & `<= 100` Pages, or Opt-In)

Write raw records to `curation_outputs/<paper_id>.raw.json`, then run:

```bash
uv run <CURATOR_SKILL_DIR>/scripts/verify_provenance.py \
  --input-json curation_outputs/<paper_id>.raw.json \
  --output-json curation_outputs/<paper_id>.json \
  --paper-directory data/downloads/<paper_id>
```

Inspect `curation_outputs/<paper_id>.json.verification_report.json`. Repair genuine locator/quote mistakes up to 2 rounds; never invent quotes. Reply with a one-line summary only (never dump raw JSON in chat).
