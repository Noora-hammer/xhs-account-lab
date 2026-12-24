#!/usr/bin/env python
"""Collect public Xiaohongshu notes with a user-owned Chrome login profile.

This script is intentionally conservative:
- read-only public search/note pages;
- no captcha bypass, no proxy pool, no stealth/anti-detection;
- low frequency, small limit;
- stops immediately on login/verification walls.

Usage:
  # 1) one-time login (visible browser): after logging in, create the ready file
  python collect_xhs.py --login-only --login-ready-file data/.xhs_login_ready

  # 2) collect
  python collect_xhs.py --keywords "多模态情感分析,应用统计" --limit 5 \
      --out data/notes/2026-12-23/notes.jsonl --debug-dir data/raw/2026-12-23
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
except ImportError:  # pragma: no cover
    sync_playwright = None


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _profile_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


def _note_id(url: str) -> str:
    match = re.search(r"/(?:explore|discovery/item|search_result)/([0-9a-fA-F]+)", url or "")
    return match.group(1) if match else hashlib.sha1((url or "").encode()).hexdigest()[:16]


def _count(text: str):
    match = re.search(r"(\d+(?:\.\d+)?)\s*([万wW]?)", text or "")
    if not match:
        return None
    value = float(match.group(1))
    if match.group(2):
        value *= 10000
    return int(value)


def _first_text(page, selectors):
    for selector in selectors:
        try:
            loc = page.locator(selector).first
            if loc.count() and loc.is_visible(timeout=1500):
                text = (loc.inner_text(timeout=2000) or "").strip()
                if text:
                    return text
        except Exception:
            continue
    return ""


def _attr(page, selectors, attr="content"):
    for selector in selectors:
        try:
            loc = page.locator(selector).first
            if loc.count():
                value = loc.get_attribute(attr, timeout=1500)
                if value:
                    return value.strip()
        except Exception:
            continue
    return ""


def _body(page):
    try:
        return page.locator("body").inner_text(timeout=3000)
    except Exception:
        return ""


def _check_blocked(page):
    url = page.url.lower()
    body = _body(page)
    if "captcha" in url or "login" in url:
        raise RuntimeError("需要登录/验证")
    if any(word in body for word in ["安全验证", "验证码", "请完成验证", "操作频繁"]):
        raise RuntimeError("平台触发验证/频率限制")


def _extract_detail(context, url, card):
    page = context.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(3500)
        _check_blocked(page)
        body = _body(page)
        if "页面不见了" in body or "404" in body:
            return None
        title = _first_text(page, ["#detail-title", "h1", ".title"]) or _attr(
            page, ["meta[property='og:title']", "meta[name='twitter:title']"]
        )
        if not title:
            title = card.get("title", "")
        desc = _first_text(
            page,
            ["#detail-desc", ".note-text", ".desc", "[class*='note-content']", "[class*='desc']"],
        ) or _attr(page, ["meta[name='description']", "meta[property='og:description']"])
        if not desc:
            # fallback: body text minus obvious UI text
            lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
            desc = " ".join(lines[:20])[:1000]
        author = _first_text(
            page,
            [
                "a.name",
                ".username",
                ".author-wrapper .name",
                "[class*='author'] [class*='name']",
                "[class*='user'] [class*='name']",
            ],
        ) or card.get("author", "")
        likes = _count(_first_text(page, [".like-wrapper .count", ".like-wrapper", "[class*='like'] .count"]))
        collects = _count(_first_text(page, [".collect-wrapper .count", ".collect-wrapper", "[class*='collect'] .count"]))
        comments = _count(_first_text(page, [".chat-wrapper .count", ".chat-wrapper", "[class*='comment'] .count"]))
        date = _first_text(page, [".bottom-container .date", ".date", "[class*='date']"])
        tags = re.findall(r"#([^\s#]+)", desc + " " + title)
        return {
            "note_id": _note_id(url),
            "url": page.url.split("?")[0],
            "title": title.strip()[:200],
            "author": author.strip()[:100],
            "author_id": None,
            "published_at": date or None,
            "collected_at": _now(),
            "keyword": card.get("keyword"),
            "likes": likes if likes is not None else card.get("likes"),
            "collects": collects,
            "comments": comments,
            "shares": None,
            "tags": list(dict.fromkeys(tags))[:15],
            "cover_text": None,
            "content_summary": " ".join(desc.split())[:1200],
            "media_type": None,
            "source": "playwright",
            "source_url": page.url,
            "data_quality": "full" if (title and desc) else "snippet",
            "notes": "detail page collected; metrics may be null if selector changed",
        }
    except Exception as exc:
        print(f"[warn] detail failed {url}: {exc}", file=sys.stderr)
        return None
    finally:
        try:
            page.close()
        except Exception:
            pass


def _search_cards(page, keyword, limit):
    search_url = "https://www.xiaohongshu.com/search_result?keyword=" + quote(keyword) + "&source=web_search_result_notes"
    page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(4000)
    _check_blocked(page)
    for _ in range(2):
        page.mouse.wheel(0, 1200)
        page.wait_for_timeout(1500)
    # Search result cards use /search_result/<id>?xsec_token=... links.
    # Hidden /explore/<id> anchors lack the token and lead to 404.
    links = page.locator("a[href*='/search_result/']")
    cards, seen = [], set()
    total = links.count()
    for i in range(min(total, 200)):
        try:
            a = links.nth(i)
            href = a.get_attribute("href") or ""
            if not href or "xsec_token=" not in href:
                continue
            absolute = href if href.startswith("http") else "https://www.xiaohongshu.com" + href
            note_id = _note_id(absolute)
            if note_id in seen:
                continue
            text = (a.inner_text() or "").strip()
            title = text.splitlines()[0].strip() if text else ""
            cards.append({"url": absolute, "note_id": note_id, "title": title, "author": "", "likes": None, "keyword": keyword, "card_text": text[:500]})
            seen.add(note_id)
            if len(cards) >= limit:
                break
        except Exception:
            continue
    return cards


def _login_only(profile: Path, ready_file: Path, timeout: int):
    ready_file.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(profile),
            channel="chrome",
            headless=False,
            viewport={"width": 1280, "height": 900},
            locale="zh-CN",
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://www.xiaohongshu.com/explore", wait_until="domcontentloaded", timeout=45000)
        print("浏览器已打开。请登录小红书账号；登录完成后创建 ready 文件：", ready_file, flush=True)
        start = time.time()
        while time.time() - start < timeout:
            if ready_file.exists():
                print("[ok] ready file detected; closing browser and saving profile", flush=True)
                break
            page.wait_for_timeout(2000)
        else:
            print("[warn] login wait timed out", file=sys.stderr)
        context.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--login-only", action="store_true")
    parser.add_argument("--login-ready-file", default="data/.xhs_login_ready")
    parser.add_argument("--profile", default="~/.xhs-profile")
    parser.add_argument("--keywords", default="多模态情感分析,应用统计,论文精读")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--out", default="")
    parser.add_argument("--debug-dir", default="")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()

    if sync_playwright is None:
        print("缺少 playwright。请先安装：python -m pip install playwright", file=sys.stderr)
        sys.exit(2)
    profile = _profile_path(args.profile)
    profile.mkdir(parents=True, exist_ok=True)

    if args.login_only:
        _login_only(profile, Path(args.login_ready_file).expanduser().resolve(), args.timeout)
        return

    if not args.out:
        print("--out is required unless --login-only", file=sys.stderr)
        sys.exit(2)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    debug_dir = Path(args.debug_dir) if args.debug_dir else None
    if debug_dir:
        debug_dir.mkdir(parents=True, exist_ok=True)

    records, seen = [], set()
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(profile),
            channel="chrome",
            headless=args.headless,
            viewport={"width": 1280, "height": 900},
            locale="zh-CN",
        )
        search_page = context.new_page()
        try:
            for keyword in [k.strip() for k in args.keywords.split(",") if k.strip()]:
                try:
                    cards = _search_cards(search_page, keyword, args.limit)
                except Exception as exc:
                    print(f"[warn] search failed {keyword}: {exc}", file=sys.stderr)
                    if debug_dir:
                        try:
                            search_page.screenshot(path=str(debug_dir / f"search-{keyword[:10]}.png"))
                        except Exception:
                            pass
                    break
                print(f"[info] {keyword}: {len(cards)} cards", file=sys.stderr)
                for card in cards[: args.limit]:
                    if card["note_id"] in seen:
                        continue
                    seen.add(card["note_id"])
                    detail = _extract_detail(context, card["url"], card)
                    if detail is None:
                        detail = {
                            "note_id": card["note_id"], "url": card["url"], "title": card["title"],
                            "author": card.get("author", ""), "author_id": None, "published_at": None,
                            "collected_at": _now(), "keyword": keyword, "likes": card.get("likes"),
                            "collects": None, "comments": None, "shares": None, "tags": [],
                            "cover_text": None, "content_summary": card.get("card_text", "")[:800],
                            "media_type": None, "source": "playwright", "source_url": card["url"],
                            "data_quality": "snippet", "notes": "detail unavailable; card text only",
                        }
                    records.append(detail)
                    time.sleep(random.uniform(3.0, 5.0))
        finally:
            context.close()

    with out.open("w", encoding="utf-8") as fh:
        for row in records:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"[saved] {out} ({len(records)} notes)", file=sys.stderr)
    if not records:
        sys.exit(2)


if __name__ == "__main__":
    main()
