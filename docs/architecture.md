# Architecture

## Data flow

```text
JSON config
    │
    ▼
fetch public HTML pages / RSS / Atom / local fixture
    │
    ▼
parse into Notice records
    │
    ├── optional: fetch detail pages before matching (`--detail-scope all`)
    ▼
apply explainable keyword rules, date and score filters
    │
    ├── optional: fetch detail pages for output notices (default scope)
    │
    ▼
dedupe by title + URL fingerprint
    │
    ▼
mark new against local state
    │
    ▼
render Markdown / CSV / JSON
```

## Design choices

- **Standard library only.** Installation stays simple and the first release
  is easy to audit.
- **Rules are data, not code.** Users can adapt monitoring topics without
  editing Python.
- **Matches are explainable.** Every result carries matched rule labels,
  matched terms, and a deterministic score.
- **State is local.** Seen-notice history remains in a user-controlled JSON
  file and is ignored by Git by default.
- **Public sources only.** The fetcher does not log in, solve challenges, or
  bypass access controls. It honours `robots.txt` by default and waits between
  list-page and detail-page requests.
- **Detail extraction is opt-in.** List monitoring stays lightweight; detail
  fields preserve published amount and deadline text instead of converting
  units or time zones silently.

## Current limitations

- Static HTML only; JavaScript-rendered lists need a future adapter.
- Detail-field extraction depends on common Chinese labels and page layouts.
- Date extraction from HTML is heuristic because notice lists use many layouts.
- No scheduler or notification transport is bundled yet.
