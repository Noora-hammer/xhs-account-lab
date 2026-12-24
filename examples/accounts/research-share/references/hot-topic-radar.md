# 每日热点雷达

## 1. 目标

每天用**实时检索**而不是固定清单找热点；输出 3 个与账号定位相关、可验证、可写成的选题。

“热点”既包括学术/技术热点，也包括能被研究视角解释的社交热点。没有来源、日期、链接的条目不得进入 Top 3。

## 2. 来源

### 学术/技术线（默认近 3 天）

- arXiv API：`multimodal sentiment analysis`、`affective computing`、`multimodal large language model emotion`、`aspect-based sentiment analysis`、`multimodal fusion`
- 会议/期刊/实验室新闻：用 `web_search` 检索论文名、作者团队、机构报道
- 科技媒体：机器之心、量子位、新智元、中国科学报、科技日报等（只作为线索，回到论文/原始报道）

### 社交线（默认近 24–72 小时）

- 微博热搜、知乎热榜、百度热搜、抖音热榜：用 `web_search` 检索公开榜单/报道
- 小红书站内话题：用 `web_search` 检索 `site:xiaohongshu.com <关键词>`；如已授权登录采集，用采集脚本补充
- 新闻/影视/综艺/社交平台事件：只在能与“情绪/数据/研究视角”连接时纳入

## 3. 查询模板

```text
# 学术
site:arxiv.org <keyword> after:<YYYY-MM-DD>
<keyword> 论文 2026
<keyword> 新论文 解读

# 社交
<YYYY-MM-DD> 微博热搜
<YYYY-MM-DD> 知乎热榜
<事件关键词> 情绪 讨论
site:xiaohongshu.com <keyword>
```

查询后记录：检索时间、来源、标题、URL、发布日期、摘要、与账号的关系、风险。

## 4. 评分表（总分 100，风险倒扣）

| 维度 | 分值 | 判断 |
|---|---:|---|
| 与账号定位相关 | 30 | 能不能接“应用统计/多模态情感/内容分析”？泛热点最多 15 |
| 时效性 | 20 | 24h 内 20；3 天内 15；一周内 8；更早 0 |
| 受众广度 | 20 | 非同行也能看懂且愿意点开 20；只有同行 10 |
| 可验证/可视化 | 15 | 有论文/数据/图表/可复现步骤 15；只有观点 5 |
| 风险扣分 | 0 至 −15 | 医疗诊断、心理危机、灾难、时政、引战、隐私、版权风险 |

**准入规则：**

- 无 URL 或无法确认日期：不进入 Top 3。
- 需要医疗/心理诊断、投资建议、法律意见：不进入。
- 拿灾难/悲剧/受害者做流量：不进入。
- 只有“据说/网传”且无法追溯：最多进入“待核验”，不进入 Top 3。

## 5. 输出：热点卡

每张卡包含：

```yaml
date: YYYY-MM-DD
rank: 1
type: academic | social
title: ...
source: ...
url: ...
published_at: ...
accessed_at: ...
summary: 50–120 字
research_hook: 为什么这个账号能写
angles: [角度1, 角度2]
risk: 低/中/高 + 说明
data_quality: full | snippet | fallback
```

## 6. 每日流程

1. 跑 `scripts/fetch_arxiv.py --days 3 --out data/arxiv/YYYY-MM-DD.json`。
2. 用 `web_search` 补科技新闻与社交热点；每条至少一个来源。
3. 去重（同一论文/事件只留一条，合并来源）。
4. 评分排序，输出 Top 3 到 `data/hot-topics/YYYY-MM-DD.md`。
5. 如果用户没有指定选题，让用户从 Top 3 里选；不要替用户决定敏感/争议话题。

## 7. 失败与降级

- arXiv API 失败：记录错误，改用 `web_search` 检索论文；输出中标明。
- 社交榜单不可访问：只输出学术热点，或让用户提供截图；不要编造“热搜第几名”。
- 查不到日期：标注“日期未知”，不作为时效分满分依据。
- 同一天多次运行：保留最后一次，旧结果不删除但加 `superseded_by` 字段。

## 8. 每天运行的边界

- 本 Skill 不自行创建定时任务；由用户手动设置/开启。
- 每次运行只做小样本检索，不抓全站、不刷接口。
- 每日结果只是候选，不是“必须追的热点”；账号定位优先于热点。
