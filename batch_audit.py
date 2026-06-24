#!/usr/bin/env python3
"""Batch runner for the Local Website Mini-Audit Kit.

Reads a CSV of permitted local HTML files or permission-based URLs and writes:
- one Markdown report per source
- summary.csv for ranking prospects
- index.md for a sales-friendly shortlist

Default/sample workflow uses local files only. Do not use URL rows unless you have
permission and the target site's terms allow it.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import pathlib
import re
import sys
from dataclasses import dataclass
from typing import Iterable, List

import audit_tool


@dataclass
class BatchResult:
    name: str
    source: str
    report_path: pathlib.Path
    score: int
    quick_wins: int
    offer_type: str
    error: str = ""


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "site"


def read_targets(csv_path: pathlib.Path) -> List[dict[str, str]]:
    with csv_path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    required = {"source"}
    missing = required.difference(rows[0].keys() if rows else [])
    if missing:
        raise ValueError(f"Batch CSV missing required column(s): {', '.join(sorted(missing))}")
    targets: List[dict[str, str]] = []
    for idx, row in enumerate(rows, start=1):
        source = (row.get("source") or "").strip()
        if not source or source.startswith("#"):
            continue
        name = (row.get("name") or pathlib.Path(source).stem or f"site-{idx}").strip()
        targets.append({"name": name, "source": source})
    return targets


def audit_one(target: dict[str, str], output_dir: pathlib.Path) -> BatchResult:
    name = target["name"]
    source = target["source"]
    report_path = output_dir / f"{slugify(name)}-audit.md"
    try:
        html, label = audit_tool.load_html(source)
        parser_obj = audit_tool.AuditHTMLParser()
        parser_obj.feed(html)
        score_value, checks, quick_wins = audit_tool.score(parser_obj.page)
        markdown = audit_tool.render_markdown(parser_obj.page, label, score_value, checks, quick_wins)
        report_path.write_text(markdown, encoding="utf-8")
        return BatchResult(
            name=name,
            source=source,
            report_path=report_path,
            score=score_value,
            quick_wins=len(quick_wins),
            offer_type=audit_tool.money_angle(score_value, quick_wins),
        )
    except Exception as exc:  # keep batch useful even if one target fails
        return BatchResult(
            name=name,
            source=source,
            report_path=report_path,
            score=0,
            quick_wins=0,
            offer_type="error",
            error=f"{type(exc).__name__}: {exc}",
        )


def write_summary_csv(results: Iterable[BatchResult], csv_out: pathlib.Path) -> None:
    with csv_out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["rank", "name", "score", "quick_wins", "report", "source", "offer_type", "error"],
        )
        writer.writeheader()
        sorted_results = sorted(results, key=lambda r: (r.error != "", r.score, -r.quick_wins, r.name))
        for rank, result in enumerate(sorted_results, start=1):
            writer.writerow(
                {
                    "rank": rank,
                    "name": result.name,
                    "score": result.score,
                    "quick_wins": result.quick_wins,
                    "report": str(result.report_path),
                    "source": result.source,
                    "offer_type": result.offer_type,
                    "error": result.error,
                }
            )


def write_index(results: List[BatchResult], index_out: pathlib.Path, batch_csv: pathlib.Path) -> None:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    sorted_results = sorted(results, key=lambda r: (r.error != "", r.score, -r.quick_wins, r.name))
    rows = "\n".join(
        f"| {idx} | {r.name} | {r.score}/100 | {r.quick_wins} | [{r.report_path.name}]({r.report_path.name}) | {r.error or 'OK'} |"
        for idx, r in enumerate(sorted_results, start=1)
    )
    if not rows:
        rows = "| - | No valid rows | - | - | - | - |"
    index_out.write_text(
        f"""# Batch Website Mini-Audit Index

Generated: {now}
Input CSV: {batch_csv}

Use this as an internal ranking aid only. Do not contact site owners, submit forms,
or edit real websites without explicit current-session approval.

## Ranked targets

Lower scores with more quick wins are better candidates for a fixed-price cleanup offer.

| Rank | Target | Score | Quick wins | Report | Status |
|---:|---|---:|---:|---|---|
{rows}

## Suggested next approval gate

Ask for explicit approval before any of these external side effects:

1. Auditing public URLs not provided by the owner.
2. Sending outreach, emails, DMs, contact forms, or social posts.
3. Publishing a landing page or marketplace listing.
4. Editing a real client website or handling private client data.
""",
        encoding="utf-8",
    )


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="Run website mini-audits from a CSV manifest.")
    parser.add_argument("batch_csv", help="CSV with at least a source column; optional name column")
    parser.add_argument("--out-dir", default="batch_reports", help="Directory for per-site reports")
    parser.add_argument("--summary", default="batch_summary.csv", help="CSV summary/ranking output")
    parser.add_argument("--index", default="batch_index.md", help="Markdown index output")
    args = parser.parse_args(argv)

    batch_csv = pathlib.Path(args.batch_csv).expanduser().resolve()
    output_dir = pathlib.Path(args.out_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_out = pathlib.Path(args.summary).expanduser().resolve()
    index_out = pathlib.Path(args.index).expanduser().resolve()

    targets = read_targets(batch_csv)
    if not targets:
        raise SystemExit("No valid targets found in batch CSV")
    results = [audit_one(target, output_dir) for target in targets]
    write_summary_csv(results, summary_out)
    write_index(results, index_out, batch_csv)

    errors = sum(1 for result in results if result.error)
    print(f"Audited {len(results)} target(s); errors={errors}")
    print(f"Reports: {output_dir}")
    print(f"Summary: {summary_out}")
    print(f"Index: {index_out}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
