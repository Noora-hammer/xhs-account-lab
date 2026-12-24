#!/usr/bin/env python
"""Read-only metrics for the one real publish pilot from Xiaohongshu creator center.

Usage:
  python collect_metrics.py --title "..." --out report/metrics-24h.json \
      --screenshot report/metrics-24h.png

Stat order on the creator note card: views, comments, likes, collects, shares.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import cdp_xhs as c


def _page(port=9222):
    return c._page(port)


def collect(port: int, title: str):
    p = _page(port)
    cdp = c.CDP(p["webSocketDebuggerUrl"])
    try:
        cdp.navigate("https://creator.xiaohongshu.com/new/note-manager?source=official", 5)
        js = r"""
(() => {
  const cards = [...document.querySelectorAll('.note-card')];
  const card = cards.find(c => (c.querySelector('.note-card__title')?.innerText || '').trim() === %s);
  if (!card) return {found:false, count:cards.length};
  const stats = [...card.querySelectorAll('.note-card__stat')].map(e => (e.innerText||'').trim());
  return {found:true, title:(card.querySelector('.note-card__title')?.innerText||'').trim(),
          stats, text:(card.innerText||'').slice(0,500)};
})()
""" % json.dumps(title, ensure_ascii=False)
        result = cdp.evaluate(js) or {}
        cdp.navigate("https://creator.xiaohongshu.com/new/home", 4)
        followers = cdp.evaluate(r"""
(() => {
  const t = document.body ? document.body.innerText : '';
  const m = t.match(/(\d[\d,]*)\s*粉丝数/);
  return m ? parseInt(m[1].replace(/,/g,''), 10) : null;
})()
""")
        return {"result": result, "followers": followers}
    finally:
        cdp.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9222)
    parser.add_argument("--title", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--screenshot", default="")
    args = parser.parse_args()

    data = collect(args.port, args.title)
    card = data["result"]
    if not card.get("found"):
        print(json.dumps({"error": "note card not found", **card}, ensure_ascii=False))
        raise SystemExit(2)
    stats = [int(str(x).replace(",", "")) for x in card.get("stats", [])]
    stats += [None] * (5 - len(stats))
    payload = {
        "collected_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "timezone": "Asia/Shanghai",
        "title": args.title,
        "found": True,
        "note_card_text": card.get("text"),
        "views": stats[0],
        "comments": stats[1],
        "likes": stats[2],
        "collects": stats[3],
        "shares": stats[4],
        "followers": data.get("followers"),
        "source": "creator.xiaohongshu.com/new/note-manager (read-only)",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.screenshot:
        p = _page(args.port)
        cdp = c.CDP(p["webSocketDebuggerUrl"])
        cdp.navigate("https://creator.xiaohongshu.com/new/note-manager?source=official", 4)
        cdp.screenshot(args.screenshot)
        cdp.close()
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
