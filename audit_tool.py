#!/usr/bin/env python3
"""Local Business Website Mini-Audit Kit.

Generates a lightweight conversion/accessibility/SEO audit from a local HTML file
or a URL. Default workflow uses local files only; URL fetching is optional and
should only be used when you have permission and it complies with the target's terms.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html.parser
import pathlib
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class ParsedPage:
    title: str = ""
    meta: Dict[str, str] = field(default_factory=dict)
    headings: Dict[str, List[str]] = field(default_factory=lambda: {f"h{i}": [] for i in range(1, 7)})
    images: List[Dict[str, str]] = field(default_factory=list)
    links: List[Dict[str, str]] = field(default_factory=list)
    forms: int = 0
    buttons: List[str] = field(default_factory=list)
    scripts: int = 0
    text_chunks: List[str] = field(default_factory=list)
    has_json_ld: bool = False
    lang: str = ""

    @property
    def visible_text(self) -> str:
        return " ".join(chunk.strip() for chunk in self.text_chunks if chunk.strip())


class AuditHTMLParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = ParsedPage()
        self._capture: str | None = None
        self._current_link_index: int | None = None
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]) -> None:
        attrs_dict = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()

        if tag == "html":
            self.page.lang = attrs_dict.get("lang", "")
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1
            if tag == "script":
                self.page.scripts += 1
                if attrs_dict.get("type", "").lower() == "application/ld+json":
                    self.page.has_json_ld = True
            return
        if tag == "title":
            self._capture = "title"
        elif tag in self.page.headings:
            self._capture = tag
        elif tag == "meta":
            key = attrs_dict.get("name") or attrs_dict.get("property") or attrs_dict.get("http-equiv")
            if key:
                self.page.meta[key.lower()] = attrs_dict.get("content", "")
        elif tag == "img":
            self.page.images.append({"src": attrs_dict.get("src", ""), "alt": attrs_dict.get("alt", "")})
        elif tag == "a":
            self.page.links.append({"href": attrs_dict.get("href", ""), "text": ""})
            self._current_link_index = len(self.page.links) - 1
        elif tag == "form":
            self.page.forms += 1
        elif tag == "button":
            self._capture = "button"

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1
        if tag == "a":
            self._current_link_index = None
        if self._capture in {"title", "button", "h1", "h2", "h3", "h4", "h5", "h6"} and tag == self._capture:
            self._capture = None

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        clean = re.sub(r"\s+", " ", data).strip()
        if not clean:
            return
        if self._capture == "title":
            self.page.title += clean
        elif self._capture in self.page.headings:
            self.page.headings[self._capture].append(clean)
        elif self._capture == "button":
            self.page.buttons.append(clean)
        else:
            self.page.text_chunks.append(clean)
            if self._current_link_index is not None:
                link = self.page.links[self._current_link_index]
                link["text"] = (link.get("text", "") + " " + clean).strip()


def load_html(source: str) -> Tuple[str, str]:
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": "KonstantinLocalAudit/0.1"})
        with urllib.request.urlopen(req, timeout=15) as resp:  # nosec: user-supplied audit target
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace"), source
    path = pathlib.Path(source).expanduser().resolve()
    return path.read_text(encoding="utf-8", errors="replace"), str(path)


def score(page: ParsedPage) -> Tuple[int, List[Tuple[str, str, int]], List[str]]:
    checks: List[Tuple[str, str, int]] = []
    quick_wins: List[str] = []

    def add(name: str, ok: bool, points: int, win: str) -> None:
        checks.append((name, "PASS" if ok else "FIX", points if ok else 0))
        if not ok:
            quick_wins.append(win)

    desc = page.meta.get("description", "")
    viewport = page.meta.get("viewport", "")
    h1_count = len(page.headings["h1"])
    images_missing_alt = [img for img in page.images if not img.get("alt", "").strip()]
    cta_words = re.compile(r"\b(book|call|quote|contact|get started|schedule|buy|order|reserve|estimate)\b", re.I)
    cta_links = [link for link in page.links if cta_words.search((link.get("text") or "") + " " + (link.get("href") or ""))]
    text = page.visible_text
    phone = re.search(r"(?:\+?\d[\d\s().-]{7,}\d)", text)
    email = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", text, re.I)

    add("Clear page title", 10 <= len(page.title) <= 65, 10, "Rewrite title to 10-65 characters with service + location/value prop.")
    add("Meta description", 70 <= len(desc) <= 160, 10, "Add a 70-160 character meta description with buyer intent keywords.")
    add("Single primary H1", h1_count == 1, 10, f"Use exactly one H1; found {h1_count}.")
    add("Mobile viewport", bool(viewport), 10, "Add <meta name='viewport' content='width=device-width, initial-scale=1'>.")
    add("Image alt text", len(images_missing_alt) == 0, 10, f"Add descriptive alt text to {len(images_missing_alt)} image(s).")
    add("Contact path", bool(phone or email or page.forms), 15, "Add visible phone/email or a short contact form above the fold.")
    add("Call to action", bool(cta_links or page.buttons), 15, "Add a prominent CTA button/link such as Book, Call, Quote, or Schedule.")
    add("Structured data", page.has_json_ld, 10, "Add LocalBusiness/Service JSON-LD schema for richer search eligibility.")
    add("Language tag", bool(page.lang), 5, "Add lang attribute to the <html> tag for accessibility.")
    add("Reasonable script count", page.scripts <= 12, 5, f"Reduce third-party scripts if possible; found {page.scripts} script tags.")

    total = sum(points for _, _, points in checks)
    return total, checks, quick_wins


def money_angle(score_value: int, quick_wins: List[str]) -> str:
    if score_value >= 85:
        return "Maintenance/monitoring pitch: site is healthy; offer monthly checks, analytics hygiene, and conversion experiments."
    if score_value >= 65:
        return "Quick-win implementation pitch: 2-3 small fixes can plausibly improve conversions without a redesign."
    return "Mini-redesign audit pitch: many fixable issues; package as a fixed-price homepage trust/CTA cleanup."


def render_markdown(page: ParsedPage, source_label: str, score_value: int, checks: List[Tuple[str, str, int]], quick_wins: List[str]) -> str:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    rows = "\n".join(f"| {name} | {status} | {points} |" for name, status, points in checks)
    wins = "\n".join(f"- {win}" for win in quick_wins[:8]) or "- No urgent quick wins detected."
    h1s = ", ".join(page.headings["h1"][:3]) or "none"
    return f"""# Website Mini-Audit

Generated: {now}
Source: {source_label}

## Executive score

Score: {score_value}/100

{money_angle(score_value, quick_wins)}

## Findings

| Check | Status | Points |
|---|---:|---:|
{rows}

## Page snapshot

- Title: {page.title or 'missing'}
- H1: {h1s}
- Meta description length: {len(page.meta.get('description', ''))}
- Images: {len(page.images)}
- Links: {len(page.links)}
- Forms: {page.forms}
- Script tags: {page.scripts}

## Quick-win proposal bullets

{wins}

## Fixed-price offer draft

I found {len(quick_wins)} concrete website issues that are likely costing trust, leads, or search clarity. I can deliver a compact cleanup package: fix the top conversion/accessibility/SEO issues, add a clearer call-to-action path, and send before/after notes so the owner can see exactly what changed.

Suggested starter package: $149-$399 depending on site complexity. Requires owner approval before contacting or editing any real business website.
"""


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="Generate a local website mini-audit markdown report.")
    parser.add_argument("source", help="Local HTML file path, or URL if permitted")
    parser.add_argument("--out", default="audit_report.md", help="Markdown output path")
    args = parser.parse_args(argv)

    html, label = load_html(args.source)
    parser_obj = AuditHTMLParser()
    parser_obj.feed(html)
    score_value, checks, quick_wins = score(parser_obj.page)
    report = render_markdown(parser_obj.page, label, score_value, checks, quick_wins)
    out = pathlib.Path(args.out).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"Wrote {out}")
    print(f"Score: {score_value}/100; quick_wins={len(quick_wins)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
