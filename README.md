# Local Website Mini-Audit Kit

A zero-cost local artifact for selling fixed-price website improvement audits to small local businesses, freelancers, and service providers.

The tool analyzes a local HTML file by default and produces a Markdown report with:

- 100-point conversion/accessibility/SEO hygiene score
- pass/fix checklist
- concrete quick-win bullets
- a fixed-price offer draft

The batch runner can also process a CSV manifest of permitted local files and write
a ranked shortlist for deciding which audits are strongest candidates for a
fixed-price cleanup package.

It can also fetch a URL, but only use that mode when you have permission and it complies with the target site's terms. Do not send the generated offer or contact site owners without explicit approval.

## Why this can make money

Small service businesses often have obvious, fixable site issues: unclear CTA, missing contact path, missing mobile viewport, poor title/meta, images without alt text, or no structured data. A concise mini-audit can be sold as a low-risk starter service before larger web work.

Suggested offer ladder:

1. Free/low-cost audit sample using permitted target or owner-provided HTML.
2. $149-$399 fixed-price quick-win implementation package.
3. Optional monthly monitoring/analytics cleanup retainer after owner approval.

## Run locally

```bash
cd /Users/kakpokak/konstantin-hermes/artifacts/local-website-audit-kit
python3 audit_tool.py sample_bad_homepage.html --out sample_report.md
```

Expected output:

```text
Wrote .../sample_report.md
Score: .../100; quick_wins=...
```

## Run a local batch shortlist

```bash
cd /Users/kakpokak/konstantin-hermes/artifacts/local-website-audit-kit
python3 batch_audit.py sample_batch.csv \
  --out-dir batch_reports \
  --summary batch_summary.csv \
  --index batch_index.md
```

Expected output:

```text
Audited 2 target(s); errors=0
Reports: .../batch_reports
Summary: .../batch_summary.csv
Index: .../batch_index.md
```

## Run regression tests

```bash
cd /Users/kakpokak/konstantin-hermes/artifacts/local-website-audit-kit
python3 -m unittest discover -s tests -v
python3 -m py_compile audit_tool.py batch_audit.py
```

The regression tests cover CTA link text parsing so text after a closed `<a>` tag
does not contaminate the link label, plus a positive CTA link case.

## Files

- `audit_tool.py` — standalone Python 3 CLI, stdlib only.
- `batch_audit.py` — CSV batch runner that produces per-site reports plus a ranked index.
- `tests/` — local unittest regression tests for parser behavior.
- `sample_bad_homepage.html` — intentionally flawed sample input.
- `sample_good_homepage.html` — healthier comparison input for batch smoke tests.
- `sample_batch.csv` — two-row local-only batch manifest.
- `sample_report.md` — generated smoke-test output.
- `batch_reports/` — generated per-site batch reports.
- `batch_summary.csv` — generated ranking CSV.
- `batch_index.md` — generated internal shortlist.

## Compliance notes

- No paid APIs.
- No account use.
- No outreach or public posting.
- No changes to real websites.
- URL mode is optional and should be permission-based.
