#!/usr/bin/env python
"""Fetch recent arXiv papers for the research-sharing account.

Usage:
  python fetch_arxiv.py --days 3 --out data/arxiv/2026-12-23.json
  python fetch_arxiv.py --queries "multimodal sentiment analysis" --max-results 10

Uses the public arXiv API (no key). Records every query, fetch time and source URL.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET

import requests

DEFAULT_QUERIES = [
    '"multimodal sentiment analysis"',
    '"affective computing"',
    '"multimodal large language model" emotion',
    '"aspect-based sentiment analysis"',
    '"multimodal fusion"',
]
ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def _text(node, path):
    item = node.find(path, ATOM)
    return (item.text or "").strip() if item is not None else ""


def fetch(query: str, days: int, max_results: int):
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": str(max_results),
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    url = "https://export.arxiv.org/api/query"
    resp = requests.get(url, params=params, timeout=40)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = []
    for entry in root.findall("a:entry", ATOM):
        published = _text(entry, "a:published")
        try:
            when = datetime.fromisoformat(published.replace("Z", "+00:00"))
        except ValueError:
            when = None
        if when is not None and when < cutoff:
            continue
        raw_id = _text(entry, "a:id")
        pdf = ""
        for link in entry.findall("a:link", ATOM):
            if link.attrib.get("title") == "pdf":
                pdf = link.attrib.get("href", "")
        rows.append(
            {
                "id": raw_id.rsplit("/abs/", 1)[-1] if "/abs/" in raw_id else raw_id,
                "title": " ".join(_text(entry, "a:title").split()),
                "authors": [_text(a, "a:name") for a in entry.findall("a:author", ATOM)],
                "published_at": published,
                "updated_at": _text(entry, "a:updated"),
                "summary": " ".join(_text(entry, "a:summary").split()),
                "categories": [c.attrib.get("term") for c in entry.findall("a:category", ATOM)],
                "url": raw_id,
                "pdf_url": pdf,
                "query": query,
                "source": "arxiv_api",
                "source_url": url,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "data_quality": "full",
            }
        )
    return rows, resp.url


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--queries", nargs="*", default=DEFAULT_QUERIES)
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--max-results", type=int, default=10)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    all_rows, seen = [], set()
    for query in args.queries:
        try:
            rows, used_url = fetch(query, args.days, args.max_results)
            print(f"[ok] {query}: {len(rows)} recent records; {used_url}", file=sys.stderr)
            for row in rows:
                if row["id"] not in seen:
                    seen.add(row["id"])
                    all_rows.append(row)
            time.sleep(1)
        except Exception as exc:  # keep other queries alive
            print(f"[warn] {query}: {exc}", file=sys.stderr)

    all_rows.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "queries": args.queries,
        "days": args.days,
        "count": len(all_rows),
        "papers": all_rows,
    }
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[saved] {out} ({len(all_rows)} papers)", file=sys.stderr)
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    if not all_rows:
        sys.exit(2)


if __name__ == "__main__":
    main()
