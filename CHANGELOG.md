# Changelog

## Unreleased

### Added

- AI procurement snapshot (`docs/ai-procurement-snapshot.md`): a dated,
  sourced sample of 15 public university AI procurement notices with
  budget/award amounts by category.

## 0.2.2 - 2026-12-15

### Added

- AI procurement rule pack example
  (`examples/ai-procurement.config.json`): fingerprint rules for AI models
  and platforms, computing capacity, AI teaching and micro-major services,
  smart-campus applications, and award notices, with common false-positive
  exclusions.
- Ecosystem guide (`docs/ai-procurement-monitoring.md`) explaining how
  universities procure AI platforms, computing, and teaching services
  through fragmented public notices, and how to track them responsibly.

## 0.2.1 - 2026-12-15

### Added

- Configurable monitoring for public HTML notice lists and RSS/Atom feeds.
- HTML pagination through `pages` and `page_url_template`.
- Explainable keyword and fingerprint-term rules with exclusions and scoring.
- Optional detail-page extraction for project code, procurement method,
  purchaser, budget and award amounts, supplier, and deadline.
- Date and minimum-score filters.
- Notice deduplication and local seen-state tracking.
- Markdown, CSV, and JSON output.
- Source setup and rule design guides.
- Fully synthetic offline demo data, detail pages, and unit tests.
- MIT licence.
