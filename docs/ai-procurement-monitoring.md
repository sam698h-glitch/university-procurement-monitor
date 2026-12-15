# Tracking AI procurement in higher education

Universities rarely buy "a model" directly. As AI moves from pilots into
regular budgets, what institutions actually procure is platforms, computing
capacity, teaching services, micro-major partnerships, and smart-campus
applications — with models embedded inside those purchases.

Those purchases are public, but fragmented. Each university, procurement
centre, and agency publishes notices on its own site, in its own format.
There is no single feed for "AI spending in higher education", so vendors,
researchers, and institutions themselves cannot easily see:

- which AI categories are being bought, and how budgets are sized;
- which suppliers win, and at what prices;
- how demand shifts between platforms, computing, and teaching services;
- whether a notice is a new opportunity or an award result.

## What this project provides

University Procurement Monitor turns those scattered public notices into
structured, reviewable data:

1. Collect public HTML notice lists (with pagination) and RSS/Atom feeds.
2. Match notices with explainable keyword and fingerprint rules — every
   match records which terms fired and how it scored.
3. Optionally extract detail fields: project code, procurement method,
   purchaser, budget and award amounts, supplier, and deadline.
4. Deduplicate across runs and report only new notices.

The bundled example configuration,
[`examples/ai-procurement.config.json`](../examples/ai-procurement.config.json),
is a starting rule pack for AI-related procurement. It groups fingerprint
terms into five rules:

| Rule | Covers | Weight |
| --- | --- | --- |
| AI 模型与平台 | large models, generative AI, agent platforms, model/inference services | 12 |
| AI 算力与基础设施 | computing capacity, GPU servers, intelligent computing centres | 10 |
| AI 教学与微专业服务 | AI teaching, general-education AI, micro-majors, AI labs | 10 |
| 智慧校园与智能应用 | smart campus, Q&A knowledge bases, digital humans | 6 |
| AI 类成交与中标结果 | award/result notices (combine with a subject rule) | 3 |

Exclusions remove common false positives such as physical models
（模型飞机、建筑模型、沙盘模型） and unrelated campus services.

A dated sample of real public notices, with amounts by category, is in
[ai-procurement-snapshot.md](ai-procurement-snapshot.md).

## Using the rule pack

Copy the example, replace the synthetic demo source with the public notice
lists you are allowed to monitor, and validate before running:

```bash
PYTHONPATH=src python3 -m university_procurement_monitor validate-config \
  --config examples/ai-procurement.config.json

PYTHONPATH=src python3 -m university_procurement_monitor check \
  --config examples/ai-procurement.config.json \
  --fetch-details \
  --format markdown
```

Keep real source lists, customer names, and internal thresholds in private
configuration files. Public examples in this repository use generic terms
and fictional institutions only.

## Responsible use

Monitor only public pages, respect `robots.txt` and each site's terms,
keep request rates low, and do not use this tool to bypass logins,
paywalls, CAPTCHAs, or other access controls. Amounts and deadlines are
reported exactly as published; always confirm details in the original
notice before acting on them.
