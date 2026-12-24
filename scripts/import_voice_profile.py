#!/usr/bin/env python
"""Build a private style sample from a WeFlow message export.

Only the user's own text messages are used for the sample:
  isSend == 1 and localType == 1
Incoming messages, images, voice, video and files are excluded.

Input can be:
  - WeFlow HTTP API JSON, with a top-level "messages" list
  - a JSON list of message objects
  - a JSONL file of message objects

The output is for local style analysis. Do not upload the output or the
WeFlow raw export to a public service. Delete the raw export after use.
"""
from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))
MEDIA = {"[图片]", "[语音]", "[视频]", "[表情]", "[动画表情]", "[文件]"}


def load_messages(path: Path):
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".jsonl":
        out = []
        for line in text.splitlines():
            line = line.strip()
            if line:
                out.append(json.loads(line))
        return out
    data = json.loads(text)
    if isinstance(data, dict):
        return data.get("messages", [])
    if isinstance(data, list):
        return data
    return []


def clean(text):
    text = str(text or "").replace("\r", "").strip()
    if not text or text in MEDIA:
        return ""
    if re.search(r"https?://|www\.", text):
        return ""
    if re.search(r"\d{8,}", text):
        return ""
    if len(text) > 300:
        return ""
    if re.search(r"(.)\1{20,}", text):
        return ""
    return text


def month_key(ts):
    return datetime.fromtimestamp(ts, TZ).strftime("%Y-%m")


def sample_by_month(pairs, target):
    pairs = sorted(pairs)
    buckets = {}
    for t, x in pairs:
        buckets.setdefault(month_key(t), []).append((t, x))
    total = sum(len(v) for v in buckets.values())
    picked = []
    for k in sorted(buckets):
        v = buckets[k]
        want = max(1, round(target * len(v) / total)) if total else 1
        if want >= len(v):
            picked.extend(v)
        else:
            step = len(v) / want
            picked.extend(v[min(len(v) - 1, int(i * step))] for i in range(want))
    picked = sorted(set(picked), key=lambda x: x[0])
    if len(picked) > target:
        step = len(picked) / target
        picked = [picked[min(len(picked) - 1, int(i * step))] for i in range(target)]
    return picked


def main():
    p = argparse.ArgumentParser(description="从 WeFlow 消息导出中提取本人文字，生成语气抽样与统计（只读本人发送的文字）")
    p.add_argument("--input", nargs="+", required=True, help="WeFlow API JSON / JSON 列表 / JSONL，可多个")
    p.add_argument("--out", required=True, help="输出目录，如 data/voice/YYYY-MM-DD/")
    p.add_argument("--max-samples", type=int, default=600, help="抽样条数，默认 600")
    p.add_argument("--start", default="", help="开始日期，YYYYMMDD，可选")
    p.add_argument("--end", default="", help="结束日期，YYYYMMDD，可选")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    start = datetime.strptime(args.start, "%Y%m%d").replace(tzinfo=TZ).timestamp() if args.start else None
    end = (datetime.strptime(args.end, "%Y%m%d").replace(tzinfo=TZ) + timedelta(days=1)).timestamp() if args.end else None
    random.seed(args.seed)

    by_id = {}
    for fname in args.input:
        path = Path(fname)
        for m in load_messages(path):
            if int(m.get("isSend", 0) or 0) != 1:
                continue
            if int(m.get("localType", 0) or 0) != 1:
                continue
            ts = int(m.get("createTime", 0) or 0)
            if start and ts < start:
                continue
            if end and ts >= end:
                continue
            x = clean(m.get("content"))
            if not x:
                continue
            key = m.get("serverId") or m.get("localId") or (ts, x)
            by_id[key] = (ts, x)

    pairs = sorted(set(by_id.values()))
    # Remove exact adjacent duplicates while preserving order.
    dedup = []
    for ts, x in pairs:
        if not dedup or dedup[-1][1] != x:
            dedup.append((ts, x))
    pairs = dedup

    selected = sample_by_month(pairs, args.max_samples) if len(pairs) > args.max_samples else pairs
    texts = [x for _, x in selected]
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "style-sample.txt").write_text("\n".join(texts), encoding="utf-8")

    lens = [len(x) for x in texts]
    stats = {
        "own_text_total": len(pairs),
        "sample_count": len(texts),
        "months": sorted(set(month_key(t) for t, _ in pairs)),
        "avg_len": round(sum(lens) / len(lens), 2) if lens else None,
        "median_len": sorted(lens)[len(lens) // 2] if lens else None,
        "no_end_punct": sum(1 for x in texts if not re.search(r"[。！？!?…]", x)),
        "question_mark": sum(1 for x in texts if "？" in x or "?" in x),
        "exclamation": sum(1 for x in texts if "！" in x or "!" in x),
        "ellipsis": sum(1 for x in texts if "..." in x or "…" in x),
        "first_person": sum(1 for x in texts if "我" in x),
        "second_person": sum(1 for x in texts if "你" in x),
        "emoji_bracket": sum(1 for x in texts if re.search(r"\[[^\]]+\]", x)),
    }
    (outdir / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    draft = f"""# 作者语气画像（草稿）

> 由 `scripts/import_voice_profile.py` 生成。只含本人发送的文字消息，不含对方消息、图片、语音或文件。
> 原始 WeFlow 导出和本文件都应只留在本地；不要把聊天原文放进 Skill 包、课程报告或公开帖。

## 数据

- 本人文字总数：{stats['own_text_total']}
- 本次抽样：{stats['sample_count']} 条
- 覆盖月份：{', '.join(stats['months']) if stats['months'] else '（无）'}
- 平均句长：{stats['avg_len']} 字；中位数：{stats['median_len']} 字
- 句末无标点：{stats['no_end_punct']}/{stats['sample_count']}
- 第一人称出现：{stats['first_person']}；第二人称出现：{stats['second_person']}

## 人工归纳（请作者/助手根据 style-sample.txt 填写）

1. 句长与分行：
2. 标点与语气词：
3. 常用开场/收尾：
4. 表情使用：
5. 幽默/自嘲方式：
6. 对“像不像 AI 文案”的判断：
7. 公开帖注意事项（隐私、人名、关系、经历）：

## 写完后

- 把最终规则写入 `profiles/<person>/author-voice.md`（个人长期复用）；不要复制聊天原文。
- 删除 WeFlow 原始导出、临时样本和本草稿，或按本地隐私约定保存。
- 用 `templates/voice-profile.md` 检查是否漏了伦理边界。
"""
    (outdir / "voice-profile-draft.md").write_text(draft, encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("saved:", outdir)


if __name__ == "__main__":
    main()
