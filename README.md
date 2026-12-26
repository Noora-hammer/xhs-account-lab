# xhs-account-lab

这是锤子女士的大作业，后面心情好了可能会认真搞一搞吧，目前就这样嘻嘻

作者：锤子女士

面向**任何方向**的小红书账号运营通用 Skill。输入账号描述、账号名和个人语气，先给账号运行方案；确认后按指令做简洁热点/竞品分析、帖子方案，最后在作者确认后手动发布或对某一篇明确授权自动发布。

科研分享只是示例，不是默认场景；健身、生活方式、知识科普、职场、母婴等方向都走同一套流程。

## 安装

把整个 `xhs-account-lab/` 放到 skills 目录：

- DeepSeek Harness：`~/.agents/skills/xhs-account-lab/`
- Claude Code：`~/.claude/skills/xhs-account-lab/`

确保 `SKILL.md` 在文件夹根目录。刷新后用 skill 工具加载 `xhs-account-lab`。

WorkBuddy 使用本地技能上传，见 [WORKBUDDY.md](WORKBUDDY.md)；仓库的 `dist/xhs-account-lab-workbuddy.zip` 是扁平包，`SKILL.md` 在根目录。

## 最小输入

```text
加载 Skill xhs-account-lab，新建账号。
账号描述：健身达人
账号：某健身账号
个人语气：profiles/锤子女士/author-voice.md
（没有历史数据）
```

技能会先给一页账号运行方案，并停在“确认账号方案”。不要在这一步直接发帖。

## 流程

1. **账号方案**：定位、用户、内容支柱、语气、节奏、起步选题、指标。停，等“确认账号方案”。
2. **分析**：说“分析”只输出热点/竞品简报；说“分析并出帖”一次输出简报 + 帖子方案。简报 3–5 个热点、5–10 条竞品。
3. **帖子方案**：标题、正文、配图、正文标签、平台话题、来源、AI 声明。停，等“确认内容”。
4. **发布**：默认手动；对当前这篇说“自动发布”才自动；只发小红书，不排期、不评论、不私信、不绕过验证。
5. **复盘**：记录 24h/72h 数据；单条只做描述。

## 常用指令

```text
加载 Skill xhs-account-lab，模式 account-plan，
账号描述：应用统计研究生分享；账号：铁块木头有在思考；
个人语气：profiles/锤子女士/author-voice.md。
```

```text
确认账号方案。分析并出帖。
```

```text
确认内容。手动发布。
```

```text
确认内容。自动发布。
```

```text
加载 Skill xhs-account-lab，模式 voice-setup。
方式 A：下面是我自己写的文字，请总结成语气 profile：
（粘贴 1–3 段自己写的文字）
```

```text
加载 Skill xhs-account-lab，模式 voice-setup。
方式 B：根据账号描述“健身达人”，给我 3 个不同方向的语气描述，我选 1 个。
```

## 个人语气

个人语气有两种获取方式，**只使用作者主动提供的文字或选择，不读取外部私密记录**：

- **方式 A：使用者给定一些文本** → 总结成语气 profile。
- **方式 B：根据账号描述给 3 个语气候选** → 使用者选 1 个，再展开成 profile。

规则写进 `profiles/<person>/author-voice.md`；原始文本只用于当次总结，不写进 profile、Skill、报告或公开帖。语气属于作者本人，可跨账号/跨方向复用；没有 profile 时，先走 `voice-setup`，不编造作者经历。

完整规则见 [references/voice-setup.md](references/voice-setup.md)。

## 版本记录

见 [CHANGELOG.md](CHANGELOG.md) 和 GitHub Releases。版本号只用于仓库维护，不写入报告。

## 目录

- `SKILL.md`：主说明。
- `references/`：分阶段流程、账号方案、分析简报、通用写法、竞品、实验、合规、提示词、个人语气获取、自动发布。
- `templates/`：账号方案、分析简报、帖子方案、发布决定、账号档案、语气画像、语气候选、实验卡、复盘表、检查清单、schema。
- `scripts/`：arXiv（可选，科研方向用）、公开采集、CDP、导入/分析、输出检查、只读指标。
- `examples/`：科研分享账号示例、健身方向的合成冒烟示例，以及历史 3 组测试样例（定向科研示例，不是通用版默认规则）。
- `dist/`（GitHub 仓库中）：WorkBuddy 用扁平 ZIP。

## 脚本

| 脚本 | 用途 |
|---|---|
| `scripts/fetch_arxiv.py` | 可选：科研方向拉 arXiv 论文 |
| `scripts/collect_xhs.py` | 公开笔记采集（优先用可用环境；失败就降级） |
| `scripts/cdp_xhs.py` | Chrome CDP 采集/打开页面 |
| `scripts/import_notes.py` | 归一化、去重、数据质量 |
| `scripts/analyze_notes.py` | 竞品描述性统计 |
| `scripts/check_output.py` | 检查帖子包字段、平台话题、语气自检 |
| `scripts/collect_metrics.py` | 只读创作者中心指标 |

## 限制

- 平台页面和风控会变化；采集/发布失败就停，不绕过。
- 默认手动发布；自动发布需要当前这一篇的明确授权；本版本不支持定时自动发布。
- 不承诺爆款；单条内容只做描述性复盘。
- 不采集私信、评论正文、手机号、地址等；不用于商业转卖。
- 旧版 `xhs-research-note-lab` 已被本包替代；账号/测试案例作为示例保留；3 篇真实帖子、数据和报告在课程项目，不在本仓库。
