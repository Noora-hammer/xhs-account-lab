#!/usr/bin/env python
"""Check a note package for required sections, sources, AI label and risky phrases.

Usage:
  python check_output.py --input data/notes-out/2026-12-23/case-1/note-package.md
Exit code 1 when a required check fails.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REQUIRED = [
    ("标题候选", "标题候选"),
    ("推荐标题", "推荐标题"),
    ("正文", "正文"),
    ("封面文案", "封面文案"),
    ("配图分镜", "配图分镜"),
    ("标签", "标签"),
    ("来源", "来源"),
    ("AI", "AI 标注"),
    ("个人经历", "个人经历占位"),
    ("实验卡", "实验卡"),
]
BANNED = ["震惊", "必看", "百分百", "彻底解决", "必爆", "包过", "稳赚", "保证", "颠覆", "绝了"]
ANTHROPOMORPHIZE = ["自己解释自己", "模型有意识", "模型有主观感受", "AI有情绪", "AI 有情绪"]


def _title_candidates(text: str):
    if "## 2. 标题候选" not in text:
        return []
    block = text.split("## 2. 标题候选", 1)[1].split("**推荐标题**", 1)[0]
    out = []
    for line in block.splitlines():
        match = re.match(r"\s*\d+[.、]\s*(.+)", line)
        if match:
            out.append(match.group(1).strip())
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    text = Path(args.input).read_text(encoding="utf-8")
    failures, warnings = [], []
    for needle, label in REQUIRED:
        if needle not in text:
            failures.append(f"缺少必需部分：{label}")
    if not re.search(r"https?://", text):
        failures.append("没有可访问的来源链接")
    if "待用户补充" not in text:
        warnings.append("未发现个人经历占位符（如本次不需要，请确认）")
    if "平台话题" not in text:
        warnings.append("未发现“平台话题”字段：正文 # 只是文本，发布前必须在编辑器选择平台话题")
    if "作者语气" not in text and "语气自检" not in text:
        warnings.append("未发现“作者语气自检”：生成前先读 profiles/<person>/author-voice.md，避免通用 AI 腔")
    for word in BANNED:
        if word in text:
            failures.append(f"出现高风险/绝对化词：{word}")
    for word in ANTHROPOMORPHIZE:
        if word in text:
            failures.append(f"出现把模型拟人化的表述：{word}")
    for title in _title_candidates(text):
        if len(title) > 20:
            failures.append(f"标题候选超过 20 字（{len(title)}）：{title}")
    if "单条" not in text and "n=1" not in text and "试点" not in text:
        warnings.append("未看到单条试点/n=1 的局限说明")

    print(f"文件：{args.input}")
    print(f"字数：{len(text)}")
    if failures:
        print("结果：FAIL")
        for item in failures:
            print("  -", item)
    else:
        print("结果：PASS")
    for item in warnings:
        print("  [warn]", item)
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
