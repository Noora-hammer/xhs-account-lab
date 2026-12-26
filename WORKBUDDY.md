# 在 WorkBuddy 中使用 xhs-account-lab

作者：锤子女士

## 安装

WorkBuddy 支持通过界面上传本地 Skill 包：

1. 打开 WorkBuddy。
2. 左侧边栏进入 **“专家·技能·连接器”** → **“技能”**。
3. 点击 **“添加技能” → “上传技能”**。
4. 选择 `dist/xhs-account-lab-workbuddy.zip`（`SKILL.md` 在 ZIP 根目录）。
5. 导入后确认 `xhs-account-lab` 出现在“已安装”并启用。
6. 新建任务，在新任务里调用。

如果你使用 WorkBuddy Code / CodeBuddy IDE，也可以按它的 Skills 规范放到工作区的 `.codebuddy/skills/xhs-account-lab/`，或使用设置页的“导入 Skill”。

## 第一次测试

```text
使用技能 xhs-account-lab，模式 account-plan。

账号描述：健身达人
给定账号：健身达人阿远（虚构）
个人语气：examples/accounts/research-share/author-voice.md
平台：小红书
历史数据：无

请先输出账号运行方案，停在停①。
```

通过后，再按停点继续：

```text
确认账号方案。分析。
```

或：

```text
确认账号方案。分析并出帖。
```

## 语气获取（两种方式）

这个版本不依赖外部私密记录：

- **方式 A**：作者粘贴 1–3 段自己写的文字，Skill 总结成语气 profile。
- **方式 B**：根据账号描述，Skill 给 3 个不同方向的语气候选，作者选 1 个。

## 环境注意事项

- 账号方案、分析简报、帖子方案主要依赖文本能力，可在 WorkBuddy 里先测。
- 小红书竞品采集脚本依赖本机 Chrome/CDP 和登录态；不同环境可能不可用，失败时按 Skill 的降级规则处理。
- 自动发布依赖本机 Chrome 已登录小红书并开启调试接口；建议先用“手动发布”，验证通过后再试自动发布。
- 本 Skill 不读取/导入外部私密记录；作者主动提供的文本只用于当次总结。
