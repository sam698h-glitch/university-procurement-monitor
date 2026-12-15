# Source setup guide

## 1. Choose a public source

Prefer, in order:

1. an official RSS or Atom feed;
2. a static public notice-list page;
3. a public search-result page with stable URLs.

Do not use pages that require login, a CAPTCHA, a paywall, or special access.
Check the site's terms and `robots.txt` before automated monitoring.

## 2. Add the source

```json
{
  "id": "example-university",
  "name": "Example University procurement notices",
  "url": "https://example.edu/procurement/",
  "type": "html",
  "enabled": true,
  "pages": 1
}
```

Use a stable, non-sensitive `id`. The `name` is shown in reports, so use the
name you are comfortable storing in your private configuration and outputs.

## 3. Test parsing before rules

First confirm that titles, links, and dates are extracted correctly:

```bash
university-procurement-monitor check \
  --config config.json \
  --include-unmatched \
  --limit 20 \
  --format json
```

If titles are generic words such as “查看详情”, the parser also checks the
link's `title` attribute. If the list is rendered only by JavaScript, this
version cannot parse it directly; look for a feed or a static list endpoint
that the site publicly provides.

## 4. Add pagination carefully

When page URLs follow a predictable pattern:

```json
{
  "pages": 3,
  "page_url_template": "https://example.edu/procurement/index_{page}.html"
}
```

`url` remains page 1. The template generates pages 2 and later. Start with a
small page count and a conservative `request_delay_seconds`.

## 5. Test rules and filters

```bash
university-procurement-monitor check \
  --config config.json \
  --since 2026-01-01 \
  --min-score 10 \
  --format markdown
```

Inspect matched terms before trusting the output. Then scan unmatched notices
for recurring misses.

## 6. Enable detail extraction last

Detail pages multiply requests. Start with matched notices and a low limit:

```bash
university-procurement-monitor check \
  --config config.json \
  --fetch-details \
  --detail-limit 10 \
  --format json
```

Use `--detail-scope all` only when important terms often appear in detail
pages but not in list titles or feed summaries.

## 7. Keep runtime data private

State files, generated reports, real source lists, and private rules can reveal
monitoring targets. Store them outside the public repository or in ignored
local files. Never commit credentials, cookies, or session data.
