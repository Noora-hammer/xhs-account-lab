#!/usr/bin/env python
"""Descriptive analysis of competitor notes.

Usage:
  python analyze_notes.py --input data/notes/2026-12-23/notes.jsonl --out data/analysis/2026-12-23.md
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd


def load(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    df = load(Path(args.input))
    lines = ["# 竞品笔记描述性分析", ""]
    lines.append(f"- 样本量：{len(df)}")
    lines.append("- 数据质量：" + ", ".join(f"{k}={v}" for k, v in df.get("data_quality", pd.Series(dtype=str)).value_counts().items()))
    lines.append("")
    if len(df) == 0:
        lines.append("无可用样本。")
        Path(args.out).write_text("\n".join(lines), encoding="utf-8")
        return

    for col in ["likes", "collects", "comments"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    available = [c for c in ["likes", "collects", "comments"] if c in df.columns and df[c].notna().any()]
    lines.append("## 互动概况")
    if available:
        df["_engagement_available"] = df[available].sum(axis=1, min_count=1)
        desc = df["_engagement_available"].describe()
        lines.append(f"- 可用指标：{', '.join(available)}")
        lines.append(f"- 互动量（可用项相加）：中位数 {desc.get('50%', float('nan')):.0f}，均值 {desc.get('mean', float('nan')):.0f}，最大 {desc.get('max', float('nan')):.0f}")
        n = df["_engagement_available"].notna().sum()
        if n >= 10:
            top = df[df["_engagement_available"] >= df["_engagement_available"].quantile(0.8)]
            lines.append(f"- 高互动样本（n≥10，前 20%）：{len(top)} 条；阈值 {df['_engagement_available'].quantile(0.8):.0f}")
        else:
            lines.append("- 样本不足 10 条：不做“高互动样本”划分，只做描述。")
    else:
        lines.append("- 没有可用互动数据：不做互动排名；只做文本结构分析（data_quality 多为 snippet）。")
    lines.append("")

    lines.append("## 标题模式")
    titles = df.get("title", pd.Series(dtype=str)).fillna("").astype(str)
    if len(titles):
        n_digits = titles.str.contains(r"\d", regex=True).sum()
        n_question = titles.str.contains(r"[？?]|为什么|怎么|如何", regex=True).sum()
        n_first = titles.str.contains(r"我|我的|亲测", regex=True).sum()
        n_method = titles.str.contains(r"论文|模型|方法|综述|精读|多模态|情感", regex=True).sum()
        lines.append(f"- 平均长度：{titles.str.len().mean():.1f} 字")
        lines.append(f"- 含数字：{n_digits}/{len(titles)}")
        lines.append(f"- 含问号/疑问：{n_question}/{len(titles)}")
        lines.append(f"- 含第一人称：{n_first}/{len(titles)}")
        lines.append(f"- 含论文/方法词：{n_method}/{len(titles)}")
        if len(titles) >= 3:
            lines.append("- 标题样例（最多 5 条）：")
            for t in titles.head(5):
                lines.append(f"  - {t}")
    lines.append("")

    lines.append("## 标签")
    tags = []
    for value in df.get("tags", pd.Series(dtype=object)):
        if isinstance(value, list):
            tags.extend([str(t).strip() for t in value if str(t).strip()])
        elif isinstance(value, str):
            tags.extend([t.strip() for t in re.split(r"[,，;#\s]+", value) if t.strip()])
    if tags:
        lines.append("- 最高频：" + "、".join(f"{k}（{v}）" for k, v in pd.Series(tags).value_counts().head(10).items()))
    else:
        lines.append("- 无标签数据。")
    lines.append("")

    lines.append("## 数据边界")
    lines.append("- 互动量只使用平台公开可见字段；缺失为 null，未补造。")
    lines.append("- 样本来自关键词搜索，不等于平台全量；不同账号体量/品类不可直接横比。")
    lines.append("- 共同点只是相关性，不能当“爆款原因”；单条数据不能做因果结论。")
    lines.append("")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"[saved] {out}")


if __name__ == "__main__":
    main()
