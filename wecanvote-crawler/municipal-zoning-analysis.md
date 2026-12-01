# Municipal Zoning Analysis System

## Goal

Build a transparent, machine-readable record of local land-use decisions across Virginia (and eventually all 50 states). Every rezoning, variance, special-use permit, and subdivision — from application to final vote — should be traceable through structured data, with source documents linked at every step.

## Architecture

```
Probe Pipeline (existing)
    └─ Enhanced Crawl Strategies (new)
         └─ Zoning PDF Download
              └─ PDF Parse (pdfplumber)
                   └─ Matter Extraction (regex)
                        └─ Timeline Assembly
                             └─ Per-entity JSON output
```

### Pipeline Stages

1. **Probe Pipeline** — The existing 7-phase probe runs against each entity, detecting platforms (Legistar, CivicClerk, Granicus), enumerating governing bodies, navigating meetings, and inventorying documents with classification.

2. **Enhanced Crawl** — Five supplementary strategies run when the standard pipeline finds 0 results:
   - Deep link exploration (follows About/Government/Investor Relations pages)
   - Document center probing (tries `/DocumentCenter`, `/AgendaCenter`, etc.)
   - CMS-aware paths (CivicEngage, WordPress, Drupal-specific routes)
   - Sitemap parsing (discovers civic document URLs in `sitemap.xml`)
   - Link-text heuristic (follows links matching civic vocabulary)

3. **Zoning PDF Download** — Filters the document inventory for `zoning_permitting` and `ordinance` categories, plus title-based vocabulary matching. Downloads to `crawl-cache/{slug}/zoning-pdfs/` with a manifest for resume.

4. **PDF Parse** — Uses `pdfplumber` to extract text and tables. Detects sections via regex headers: STAFF REPORT, RECOMMENDATION, CONDITIONS, APPLICANT, PROPERTY INFORMATION, FINDINGS.

5. **Matter Extraction** — Regex patterns extract structured fields: case/matter ID, applicant, property address, parcel ID, current/proposed zoning, vote tallies, conditions of approval. Each field contributes to a 0–1 confidence score.

6. **Timeline Assembly** — Groups extracted partials by normalized matter ID, applies fuzzy matching (Jaccard address similarity + applicant token overlap) for unlinked items, cross-references Legistar agenda data, sorts events chronologically, and infers current status.

## Data Model

Each zoning matter is a JSON object:

```json
{
  "matter_id": "REZ-2024-0012",
  "alternate_ids": ["Legistar:12345"],
  "entity": {"name": "...", "state": "VA", "census_id": "..."},
  "request_type": "rezoning",
  "applicant": {
    "name": "John Doe",
    "representative": "Jane Smith, Esq."
  },
  "property": {
    "address": "456 Oak Ave",
    "parcel_id": "012-034-056",
    "current_zoning": "R-1",
    "proposed_zoning": "C-2",
    "acreage": 2.5
  },
  "description": "Rezoning from residential to commercial...",
  "events": [
    {
      "date": "2024-01-15",
      "body": "Planning Commission",
      "action_type": "public_hearing",
      "outcome": "deferred",
      "vote": {"ayes": 5, "nays": 2, "abstentions": 0},
      "conditions": ["Submit revised site plan"]
    }
  ],
  "current_status": "pending",
  "extraction_confidence": 0.75
}
```

### Request Types
`rezoning` · `variance` · `special_use_permit` · `conditional_use_permit` · `site_plan` · `subdivision` · `text_amendment` · `annexation` · `planned_unit_development` · `proffer_amendment` · `other`

### Event Action Types
`public_hearing` · `work_session` · `vote` · `first_reading` · `second_reading` · `deferral` · `withdrawal` · `recommendation` · `other`

## Coverage

### VA Probe Results (Initial Run)
- **379 entities** probed across all Virginia local governments
- **4,842 documents** catalogued in the inventory
- **34 zoning_permitting documents** across 9 entities
- **5 known-broken cities** (Alexandria, Hampton, Charlottesville, Falls Church, Fairfax) now have manual overrides

### Why Coverage Is Sparse
The homepage-only analysis fails to detect platforms that don't embed references on their homepage. The 5 cities above all use Legistar or CivicEngage but require client-slug overrides. Special districts (CBBT, ESVBA) have document-rich subpages the standard navigator never reaches — the enhanced crawler's deep link strategy addresses this.

## Limitations

1. **No OCR** — Image-only PDFs are detected and flagged but not processed. A future OCR stage (Tesseract or cloud OCR) would increase coverage.

2. **Confidence-based extraction** — Regex patterns work well for structured staff reports but poorly for free-form meeting minutes. The confidence score (0–1) lets downstream consumers filter by quality.

3. **Fuzzy matching heuristics** — Cross-meeting matter linkage uses Jaccard similarity on addresses and token overlap on applicant names. This can produce false matches for common addresses or applicant names.

4. **Platform dependency** — Legistar provides the richest structured data (matter IDs, action text, attachment URLs). Entities on generic CMS platforms yield less structured output.

## Tools & Dependencies

- **Python 3.11+** (tested on 3.14)
- **pdfplumber 0.11.10** — PDF text and table extraction
- **requests** — HTTP client (via TieredHttpClient)
- **Standard library** — `re`, `json`, `hashlib`, `pathlib`, `dataclasses`

## Usage

```bash
# Full pipeline
python3 zoning-analysis.py --state VA

# Specific entity
python3 zoning-analysis.py --entity "COUNTY OF BUCKINGHAM"

# Download only / parse only
python3 zoning-analysis.py --state VA --download-only
python3 zoning-analysis.py --state VA --parse-only

# Enhanced discovery first
python3 zoning-analysis.py --state VA --enhanced-crawl
```

## Output

Per-entity JSON files are written to:
```
crawl-results/zoning-analysis/va/{entity-slug}.json
```

Each file contains the entity slug, state, matter count, and an array of unified matter objects with full event timelines.
