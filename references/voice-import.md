# 从 WeFlow 导入作者语言习惯

目标：只从作者本人发送的文字消息中提炼写作风格，生成 `profiles/<person>/author-voice.md`（个人长期复用）；不把聊天原文、人名、关系或经历放进公开内容或 Skill 包。

## 1. 先确定范围

- 只用作者本人发送的文字：`isSend=1` 且 `localType=1`。
- 不用对方消息；不导出图片、语音、视频、文件和转账。
- 建议 2 个长期私聊、最近 12 个月、抽样 300–600 条；时间太短会混入旧状态，太长会稀释当前语气。
- 需要作者明确同意；不要抓取他人的聊天。

## 2. 用 WeFlow 导出

### 方式 A：界面导出

1. 打开 WeFlow，确认已解锁并连接到本地微信数据。
2. 在聊天列表选择作者同意的会话。
3. 用导出功能导出 JSON/TXT（能选 JSON 时优先 JSON；TXT 需确认只含本人发送的文字）。
4. 保存到 `data/voice/YYYY-MM-DD/raw/`；不要放进 Skill 包。
5. 如果 WeFlow 提示登录/数据库/版本错误，先修复 WeFlow，不要用不可信脚本绕过。

### 方式 B：本地 HTTP API（可选）

WeFlow 设置 → API 服务启动后，默认地址是 `http://127.0.0.1:5031`。接口文档见 WeFlow 的 `docs/HTTP-API.md`。每次导出只读一个会话，保存为 JSON：

```http
GET /api/v1/messages?talker=<会话ID>&start=YYYYMMDD&end=YYYYMMDD&limit=10000
Authorization: Bearer <本地 Token>
```

- Token 在 WeFlow 本地配置中，只在本机使用；不要写进 Skill、报告、截图或提交包。
- `messages` 是本次要的原始 JSON；不要调用主动推送/发送接口。
- 有些旧版 WeFlow 会因构建过期返回 `-101`；升级到可用版本即可，本 Skill 不修改原生库、不绕过平台安全机制。

## 3. 生成抽样

在 Skill 根目录运行：

```bash
python scripts/import_voice_profile.py \
  --input data/voice/YYYY-MM-DD/raw/chat-a.json data/voice/YYYY-MM-DD/raw/chat-b.json \
  --start 20251223 --end 20261223 \
  --out data/voice/YYYY-MM-DD/ \
  --max-samples 600
```

脚本只保留 `isSend=1`、`localType=1`，排除链接、长数字、媒体占位和异常长串；输出：

- `style-sample.txt`：本人文字抽样，供本地阅读与归纳
- `stats.json`：句长、标点、人称等统计
- `voice-profile-draft.md`：语气画像草稿（含待填写项）

## 4. 归纳成规则

- 按 `templates/voice-profile.md` 填 7 项：句长/分行、标点语气词、常用开场收尾、表情、幽默、AI 腔判断、公开帖边界。
- 用 `templates/voice-profile.md` 的字段整理，最终写到 `profiles/<person>/author-voice.md`；不要复制聊天原句。
- 生成一条示例帖时，按 `author-voice.md` 的自检清单逐项检查。
- 如果样本与作者在公开帖里的呈现差异很大，先问作者；不要用私聊语气硬套公开内容。

## 5. 清理与隐私

- 原始 WeFlow 导出、Token、截图、完整 JSONL 在生成规则后删除。
- `style-sample.txt` 仍含作者原话；只留本地，按需要删除。
- Skill 包、报告和公开帖只放规则，不放样本。
- 不要把作者私聊中的人名、关系、具体经历写进公开帖；引用作者观点前先确认。

## 6. 何时重新导入

- 作者说“不像我”或风格漂移；
- 距离上次导入超过 6–12 个月；
- 换赛道但作者希望保留本人语气时，不必重导；只有作者本人表达习惯变化时才重导；
- 重新导入时保留旧版 `author-voice.md` 作为对照；不同作者用不同 `profiles/<person>/`，不要混用。
