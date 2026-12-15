# Contributing

Thanks for helping improve University Procurement Monitor.

## Development setup

Python 3.11 or newer is required. The runtime uses only the standard library.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m university_procurement_monitor check \
  --config examples/demo.config.json
```

## Contribution guidelines

- Keep examples and tests fully synthetic. Do not commit real monitoring
  targets, customer data, private datasets, credentials, or local paths.
- Add a test for parser, matching, state, or output behaviour you change.
- Prefer small, explainable rules over opaque scoring.
- Do not add login automation, CAPTCHA handling, access-control bypasses, or
  aggressive crawling behaviour.
- Document new configuration fields in `README.md`.

## Reporting parser problems

Include a minimal synthetic HTML or feed fixture that reproduces the problem.
Remove real institution names, account details, and private URLs before
posting.
