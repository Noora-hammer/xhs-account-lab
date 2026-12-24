#!/usr/bin/env python
"""Chrome DevTools Protocol collector for public Xiaohongshu pages.

Use this when Playwright cannot be installed (for example, restricted PyPI).
It connects to a user-owned Chrome profile and never bypasses verification.

Typical flow:
  python cdp_xhs.py --launch --visible --url https://www.xiaohongshu.com/explore
  # user logs in once in the opened Chrome window
  python cdp_xhs.py --check
  python cdp_xhs.py --collect --keywords "多模态情感分析,应用统计" --limit 5 \
      --out data/notes/2026-12-23/notes.jsonl
  python cdp_xhs.py --close
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests
import websocket

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]
DEFAULT_PORT = 9222


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _chrome():
    for path in CHROME_CANDIDATES:
        if Path(path).exists():
            return path
    raise FileNotFoundError("找不到 Chrome，请在脚本中配置路径")


def _port(port):
    try:
        r = requests.get(f"http://127.0.0.1:{port}/json/version", timeout=2)
        return r.ok
    except Exception:
        return False


def _pages(port):
    return requests.get(f"http://127.0.0.1:{port}/json", timeout=5).json()


def launch(port, profile, url, visible=True):
    if _port(port):
        print(f"[info] Chrome remote debugging already at {port}", file=sys.stderr)
        return
    args = [
        _chrome(),
        f"--remote-debugging-port={port}",
        f"--user-data-dir={Path(profile).expanduser().resolve()}",
        "--remote-allow-origins=*",
        "--no-first-run",
        "--no-default-browser-check",
        "--start-maximized",
        url,
    ]
    if not visible:
        args.insert(1, "--headless=new")
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[info] launched Chrome pid={proc.pid}; profile={profile}", file=sys.stderr)
    for _ in range(30):
        if _port(port):
            print(f"[ok] remote debugging ready on {port}", file=sys.stderr)
            return
        time.sleep(1)
    print("[warn] Chrome started but remote debugging is not ready", file=sys.stderr)


def _page(port, prefer=None):
    pages = _pages(port)
    candidates = [p for p in pages if p.get("type") == "page"]
    if prefer:
        for p in candidates:
            if prefer in p.get("url", ""):
                return p
    for p in candidates:
        if "xiaohongshu.com" in p.get("url", ""):
            return p
    if not candidates:
        raise RuntimeError("没有可用的 page target")
    return candidates[0]


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=40, suppress_origin=True)
        self.n = 0
        self.send("Page.enable")
        self.send("Runtime.enable")

    def send(self, method, params=None):
        self.n += 1
        msg_id = self.n
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        while True:
            raw = self.ws.recv()
            data = json.loads(raw)
            if data.get("id") == msg_id:
                if "error" in data:
                    raise RuntimeError(f"{method}: {data['error']}")
                return data.get("result", {})

    def navigate(self, url, wait=4.0):
        self.send("Page.navigate", {"url": url})
        time.sleep(wait)

    def evaluate(self, expression):
        result = self.send("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": False,
        })
        value = result.get("result", {}).get("value")
        return value

    def body(self):
        return self.evaluate("document.body ? document.body.innerText : ''") or ""

    def screenshot(self, path):
        result = self.send("Page.captureScreenshot", {"format": "png"})
        data = base64.b64decode(result["data"])
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(data)

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def _check_login(port):
    p = _page(port)
    cdp = CDP(p["webSocketDebuggerUrl"])
    try:
        url = cdp.evaluate("location.href") or ""
        title = cdp.evaluate("document.title") or ""
        body = cdp.body()
        logged = "xiaohongshu.com" in url and "login" not in url and "explore" in url
        print(json.dumps({"url": url, "title": title, "logged_likely": logged, "body_head": body[:200]}, ensure_ascii=False, indent=2))
    finally:
        cdp.close()


def _blocked(url, body):
    low = (url + " " + body[:3000]).lower()
    if "captcha" in low or "login" in url.lower() and "xiaohongshu.com" in low:
        raise RuntimeError("需要登录/验证")
    if any(word in body for word in ["安全验证", "验证码", "请完成验证", "操作频繁"]):
        raise RuntimeError("平台触发验证/频率限制")


def _parse_count(text):
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*([万wW]?)", str(text))
    if not match:
        return None
    value = float(match.group(1))
    if match.group(2):
        value *= 10000
    return int(value)


def _note_id(url):
    match = re.search(r"/(?:explore|discovery/item|search_result)/([0-9a-fA-F]+)", url or "")
    return match.group(1) if match else hashlib.sha1((url or "").encode()).hexdigest()[:16]


SEARCH_JS = r"""
(() => {
  const out = [];
  const byId = new Map();
  // Search result cards use /search_result/<id>?xsec_token=... links.
  // The hidden /explore/<id> anchors do not carry the token and lead to 404.
  const anchors = [...document.querySelectorAll("a[href*='/search_result/']")];
  for (const a of anchors) {
    const href = a.href || '';
    if (!href || !href.includes('xsec_token=')) continue;
    const m = href.match(/\/search_result\/([0-9a-fA-F]+)/);
    const nid = m ? m[1] : '';
    if (!nid) continue;
    const text = (a.innerText || '').trim();
    if (!byId.has(nid)) {
      byId.set(nid, {href, title: text || '', text: text.slice(0, 600)});
    } else if (!byId.get(nid).title && text) {
      byId.get(nid).title = text;
    }
    if (byId.size >= 80) break;
  }
  for (const v of byId.values()) out.push(v);
  return out;
})()
"""

DETAIL_JS = r"""
(() => {
  const t = (s) => { const e = document.querySelector(s); return e ? (e.innerText || '').trim() : ''; };
  const m = (s) => { const e = document.querySelector(s); return e ? (e.getAttribute('content') || '') : ''; };
  const body = document.body ? document.body.innerText : '';
  return {
    url: location.href,
    title: t('#detail-title') || t('h1') || m('meta[property="og:title"]'),
    desc: t('#detail-desc') || t('.note-text') || t('.desc') || m('meta[name="description"]') || body.slice(0, 1200),
    author: t('a.name') || t('.username') || t('.author-wrapper .name') || '',
    like: t('.like-wrapper .count') || t('.like-wrapper'),
    collect: t('.collect-wrapper .count') || t('.collect-wrapper'),
    comment: t('.chat-wrapper .count') || t('.chat-wrapper'),
    date: t('.bottom-container .date') || t('.date'),
    body: body.slice(0, 2500)
  };
})()
"""


def collect(port, keywords, limit, out, debug_dir=None):
    p = _page(port)
    cdp = CDP(p["webSocketDebuggerUrl"])
    records, seen = [], set()
    try:
        for keyword in [k.strip() for k in keywords.split(",") if k.strip()]:
            url = "https://www.xiaohongshu.com/search_result?keyword=" + quote(keyword) + "&source=web_search_result_notes"
            cdp.navigate(url, 4.0)
            body = cdp.body()
            if "登录" in body and len(body) < 1200:
                raise RuntimeError("需要登录小红书后再采集")
            _blocked(url, body)
            for _ in range(2):
                cdp.evaluate("window.scrollTo(0, document.body.scrollHeight); true")
                time.sleep(1.8)
            cards = cdp.evaluate(SEARCH_JS) or []
            cards = cards[: max(0, limit * 3)]
            print(f"[info] {keyword}: {len(cards)} cards", file=sys.stderr)
            for card in cards:
                if len(records) >= limit:
                    break
                href = card.get("href", "")
                if not href:
                    continue
                nid = _note_id(href)
                if nid in seen:
                    continue
                seen.add(nid)
                try:
                    cdp.navigate(href, 4.0)
                    detail_url = cdp.evaluate("location.href") or href
                    body = cdp.body()
                    _blocked(detail_url, body)
                    data = cdp.evaluate(DETAIL_JS) or {}
                    title = (data.get("title") or card.get("title") or "").strip()
                    desc = (data.get("desc") or "").strip()
                    if not title and not desc:
                        raise RuntimeError("详情页无内容")
                    tags = list(dict.fromkeys(re.findall(r"#([^\s#]+)", desc + " " + title)))
                    records.append({
                        "note_id": nid,
                        "url": (detail_url or href).split("?")[0],
                        "title": title[:200],
                        "author": (data.get("author") or "").strip()[:100],
                        "author_id": None,
                        "published_at": data.get("date") or None,
                        "collected_at": _now(),
                        "keyword": keyword,
                        "likes": _parse_count(data.get("like")) if data.get("like") else None,
                        "collects": _parse_count(data.get("collect")) if data.get("collect") else None,
                        "comments": _parse_count(data.get("comment")) if data.get("comment") else None,
                        "shares": None,
                        "tags": tags[:15],
                        "cover_text": None,
                        "content_summary": " ".join(desc.split())[:1200],
                        "media_type": None,
                        "source": "cdp",
                        "source_url": detail_url,
                        "data_quality": "full" if (title and desc) else "snippet",
                        "notes": "collected with CDP; metrics may be null if selector changed",
                    })
                except Exception as exc:
                    print(f"[warn] {href}: {exc}", file=sys.stderr)
                    if debug_dir:
                        try:
                            cdp.screenshot(str(Path(debug_dir) / f"debug-{nid}.png"))
                        except Exception:
                            pass
                time.sleep(random.uniform(3.0, 5.0))
    finally:
        cdp.close()
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for row in records:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"[saved] {out_path} ({len(records)} notes)", file=sys.stderr)
    if not records:
        raise SystemExit(2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--profile", default="~/.xhs-profile")
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--visible", action="store_true")
    parser.add_argument("--url", default="https://www.xiaohongshu.com/explore")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--close", action="store_true")
    parser.add_argument("--keywords", default="多模态情感分析,应用统计,论文精读")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--out", default="")
    parser.add_argument("--debug-dir", default="")
    args = parser.parse_args()

    if args.launch:
        launch(args.port, args.profile, args.url, visible=args.visible)
        return
    if args.close:
        try:
            pages = _pages(args.port)
            for p in pages:
                try:
                    requests.get(f"http://127.0.0.1:{args.port}/json/close/{p['id']}", timeout=3)
                except Exception:
                    pass
            print("[ok] close requested")
        except Exception as exc:
            print(f"[warn] close failed: {exc}", file=sys.stderr)
        return
    if args.check:
        _check_login(args.port)
        return
    if args.collect:
        if not args.out:
            raise SystemExit("--out is required")
        collect(args.port, args.keywords, args.limit, args.out, args.debug_dir or None)
        return
    parser.print_help()


if __name__ == "__main__":
    main()
