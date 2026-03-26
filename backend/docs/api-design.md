# 后端 API 设计（FastAPI + Playwright）

本文档对应最小可运行版本，覆盖：
- 任务创建
- LLM 规划（占位实现）
- 选择器预览
- 运行抓取
- 获取结果 JSON
- 区域框选 + 大模型抽取

## 1. 通用约定

- Base URL: `http://127.0.0.1:8000`
- Content-Type: `application/json`
- 时间字段使用 ISO 8601（UTC）
- ID 使用前缀 + UUID，例如 `task_xxx`, `run_xxx`

## 2. 任务管理

## 2.1 创建任务

`POST /api/tasks`

请求体：

```json
{
  "inputUrl": "https://example.com",
  "mode": "list",
  "schema": {
    "title": {"type": "string", "required": true}
  },
  "selectorSpec": {},
  "runtimeConfig": {}
}
```

返回：

```json
{
  "id": "task_xxx",
  "inputUrl": "https://example.com/",
  "mode": "list",
  "schema": {},
  "selectorSpec": {},
  "runtimeConfig": {},
  "status": "draft",
  "createdAt": "2026-03-26T00:00:00+00:00",
  "updatedAt": "2026-03-26T00:00:00+00:00"
}
```

## 2.2 获取任务

`GET /api/tasks/{taskId}`

## 3. 规划与选区

## 3.1 任务规划（LLM 占位实现）

`POST /api/tasks/{taskId}/plan`

请求体：

```json
{
  "prompt": "抓取新闻列表，支持翻页，字段包括标题和链接"
}
```

返回：

```json
{
  "taskId": "task_xxx",
  "recommendedMode": "list_pagination",
  "schema": {},
  "selectorSpec": {},
  "notes": []
}
```

说明：
- 当前为规则+关键词规划器，后续可替换成真实大模型调用。
- 会将规划结果写回 `crawl_tasks`（mode/schema/selectorSpec）。

## 3.2 选择器预览

`POST /api/tasks/{taskId}/selector/preview`

请求体：

```json
{
  "selectorSpec": {
    "container": {"selector": "article"},
    "fields": [
      {"name": "title", "selector": "h2", "type": "text"},
      {"name": "url", "selector": "a", "type": "attr", "attr": "href"}
    ]
  },
  "maxItems": 20
}
```

返回：

```json
{
  "taskId": "task_xxx",
  "itemCount": 10,
  "items": [
    {"title": "xxx", "url": "https://example.com/a"}
  ]
}
```

说明：
- 如果请求未传 `selectorSpec`，则使用任务里已保存的规则。
- 仅预览单页，便于前端即时校验规则。

## 3.3 页面快照（用于前端框选）

`POST /api/region/snapshot`

请求体：

```json
{
  "url": "https://example.com",
  "viewportWidth": 1366,
  "viewportHeight": 900,
  "waitMs": 1000
}
```

返回：

```json
{
  "url": "https://example.com",
  "imageBase64": "<base64 png>",
  "width": 1366,
  "height": 900
}
```

说明：
- 后端通过 Playwright 打开页面并截取可视区域快照。
- 前端基于快照进行拖拽框选，得到像素坐标区域。

## 3.4 指定区域 + 大模型抽取

`POST /api/region/extract`

请求体：

```json
{
  "url": "https://example.com",
  "region": {"x": 120, "y": 220, "width": 860, "height": 420},
  "userPrompt": "提取该区域中的标题、链接、摘要，返回 JSON 数组",
  "extractionMode": "dom",
  "fieldRules": [
    {"name": "title", "selector": ".card .title", "type": "text"},
    {"name": "url", "selector": ".card a", "type": "attr", "attr": "href"}
  ],
  "useLlm": true,
  "viewportWidth": 1366,
  "viewportHeight": 900,
  "waitMs": 1000,
  "maxElements": 300,
  "llm": {
    "baseUrl": "https://api.openai.com/v1",
    "apiKey": "sk-***",
    "model": "gpt-4o-mini",
    "temperature": 0.1,
    "maxTokens": 1600,
    "systemPrompt": "你是数据抽取助手，仅返回 JSON。"
  }
}
```

返回：

```json
{
  "url": "https://example.com",
  "region": {"x": 120, "y": 220, "width": 860, "height": 420},
  "extractedText": "....",
  "sourceElementCount": 38,
  "llmUsed": true,
  "model": "gpt-4o-mini",
  "rawModelOutput": "{...}",
  "parsedJson": [],
  "sourcePayload": []
}
```

说明：
- `llm.baseUrl` 支持可配置 OpenAI 兼容地址，可对接不同模型网关。
- 后端先在页面中按区域提取可见文本，再将文本和提示词交给大模型抽取结构化 JSON。
- 当 `extractionMode=dom` 时，后端会按 `fieldRules` 在区域内做字段级 DOM 抽取，得到更稳定的结构化源数据。
- 当 `useLlm=false` 时，接口不会调用大模型，`parsedJson` 直接返回源数据（用于无模型预览和规则调试）。

## 4. 抓取执行

## 4.1 创建并执行抓取

`POST /api/tasks/{taskId}/run`

请求体：

```json
{
  "maxPages": 3,
  "maxItemsPerPage": 50
}
```

返回：

```json
{
  "id": "run_xxx",
  "taskId": "task_xxx",
  "status": "success",
  "progress": 100,
  "stats": {
    "maxPages": 3,
    "maxItemsPerPage": 50,
    "pageCount": 3,
    "itemCount": 120,
    "phase": "done"
  },
  "errorMessage": null,
  "startedAt": "2026-03-26T00:00:00+00:00",
  "finishedAt": "2026-03-26T00:01:00+00:00",
  "createdAt": "2026-03-26T00:00:00+00:00",
  "updatedAt": "2026-03-26T00:01:00+00:00"
}
```

说明：
- 当前实现是“同步执行后返回最终状态”，适合 MVP。
- 后续可替换成异步队列（Redis + Worker）。

## 4.2 查询运行状态

`GET /api/runs/{runId}`

## 4.3 查询运行结果

`GET /api/runs/{runId}/result`

返回：

```json
{
  "runId": "run_xxx",
  "taskId": "task_xxx",
  "itemCount": 120,
  "items": []
}
```

## 4.4 查询任务最近一次结果

`GET /api/tasks/{taskId}/result/latest`

## 5. 错误码（MVP）

- `400` 参数错误/selector 为空
- `404` task 或 run 不存在
- `500` 抓取执行异常（写入 run.errorMessage）

## 6. 后续扩展建议

- 增加模板接口：`/api/templates`
- 增加 Webhook 回调
- 增加任务取消：`POST /api/runs/{runId}/cancel`
- 接入真实 LLM（规划、选择器修复、字段语义映射）
