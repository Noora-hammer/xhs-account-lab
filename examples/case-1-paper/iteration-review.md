# 运行与迭代记录：case 1

## 运行信息

- Skill：xhs-research-note-lab（DSH 项目级安装，`D:\DSHwork\.agents\skills\xhs-research-note-lab`）
- 日期：2026-12-23
- 输入：`validation/case-1/input.md`
- 输出：`note-package-v1.md` → `note-package-v2.md`
- 实验卡：`experiment-card.md`

## v1 结果

- `check_output.py`：PASS（旧版检查）
- 字数：1642
- 人工复核发现：
  1. 3 个标题候选分别为 28、31、23 字，超过选定的 20 字上限；
  2. 标题/正文出现“让模型能自己解释自己”，把“可解释性”写成了模型自身能力；
  3. 正文虽写了“预印本”，但标题/开头没有体现“只读到摘要”的边界（v2 补）。
- 结论：自动化检查不够，需要加标题长度/拟人化检查。

## 迭代动作

1. `scripts/check_output.py` 新增：标题候选超 20 字报错；检测“自己解释自己/模型有意识/模型有主观感受/AI 有情绪”等拟人化表述。
2. `references/note-craft.md` 新增：标题长度检查；不要把“可解释”写成“模型有意识/有主观感受”。
3. `references/compliance.md` 新增：保留“在特定实验设置下/与人类判断相似”等限定。
4. 用更新后的检查器重跑 v1：FAIL（正是上述问题）。
5. 生成 v2：标题改短；“模型能自己解释自己”改为“作者希望模型能检查这些证据”；保留摘要/预印本局限。

## v2 结果

- `check_output.py`：PASS
- 字数：1623
- 人工复核：标题均 ≤20 字；无拟人化越界；来源只到 arXiv 摘要，未写具体数字；个人经历为占位；实验卡注明 n=1。
