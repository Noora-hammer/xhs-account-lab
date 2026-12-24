# 热点卡模板

```yaml
date: YYYY-MM-DD
rank: 1
type: academic | social
title: ""
source: ""
url: ""
published_at: ""
accessed_at: ""
summary: ""
research_hook: ""
angles:
  - ""
  - ""
risk: "低/中/高 + 说明"
data_quality: full | snippet | fallback
score:
  relevance: 0
  freshness: 0
  audience: 0
  verifiability: 0
  risk_penalty: 0
  total: 0
```

## 使用说明

- `rank` 只给 Top 3。
- 无 URL/日期：不进入 Top 3。
- 每条至少一个来源；两个来源要都写。
- `research_hook` 必须回答“这个账号为什么能写，别人凭什么看”。
- `risk` 写明具体风险，不只写“低/中/高”。
