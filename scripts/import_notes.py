#!/usr/bin/env python
"""Normalize and de-duplicate competitor notes from JSON/JSONL/CSV.

Usage:
  python import_notes.py --inputs data/raw/*.jsonl --out data/notes/2026-12-23/notes.jsonl
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

REQUIRED = ["note_id", "url", "title", "author", "collected_at", "source", "data_quality"]


def _rows(path: Path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                yield row
        return
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".jsonl":
        for line in text.splitlines():
            if line.strip():
                yield json.loads(line)
    else:
        data = json.loads(text)
        if isinstance(data, list):
            yield from data
        elif isinstance(data, dict) and isinstance(data.get("notes"), list):
            yield from data["notes"]
        else:
            yield data


def normalize(row: dict) -> dict:
    url = str(row.get("url") or row.get("note_url") or "").strip()
    note_id = str(row.get("note_id") or "").strip() or hashlib.sha1(url.encode()).hexdigest()[:16]
    out = {
        "note_id": note_id,
        "url": url,
        "title": str(row.get("title") or "").strip(),
        "author": str(row.get("author") or "").strip(),
        "author_id": row.get("author_id"),
        "published_at": row.get("published_at"),
        "collected_at": row.get("collected_at") or "",
        "keyword": row.get("keyword"),
        "likes": _int(row.get("likes")),
        "collects": _int(row.get("collects")),
        "comments": _int(row.get("comments")),
        "shares": _int(row.get("shares")),
        "tags": _tags(row.get("tags")),
        "cover_text": row.get("cover_text"),
        "content_summary": (str(row.get("content_summary") or "")[:1200] or None),
        "media_type": row.get("media_type"),
        "source": row.get("source") or "manual",
        "source_url": row.get("source_url") or url,
        "data_quality": row.get("data_quality") or "snippet",
        "notes": row.get("notes"),
    }
    for key in REQUIRED:
        out[key] = out.get(key) if out.get(key) not in (None, "") else "unknown"
    return out


def _int(value):
    if value is None or value == "":
        return None
    try:
        return int(float(str(value).replace(",", "").replace("+", "")))
    except (TypeError, ValueError):
        return None


def _tags(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value).replace(",", "#").split("#") if v.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    merged, seen = [], set()
    for raw in args.inputs:
        for path in sorted(Path().glob(raw)) if any(ch in raw for ch in "*?[") else [Path(raw)]:
            if not path.exists():
                continue
            for row in _rows(path):
                item = normalize(row)
                key = item["note_id"] or item["url"]
                if key in seen and key != "unknown":
                    continue
                seen.add(key)
                merged.append(item)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for item in merged:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"[saved] {out} ({len(merged)} notes)")
    if not merged:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
