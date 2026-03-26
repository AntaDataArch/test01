# LLM Autonomous Crawler (MVP Skeleton)

最小可运行后端骨架，包含：

- 数据库表结构（`db/schema.sql`）
- FastAPI 接口（任务、规划、预览、运行、结果）
- Playwright 抓取执行器（同步最小版）

## 1. 目录结构

```text
backend/
  app/
    main.py
    models.py
    repository.py
    db.py
    config.py
    services/
      planner.py
      crawler.py
  db/
    schema.sql
  docs/
    api-design.md
  requirements.txt
```

## 2. 环境要求

- Python 3.11+
- Linux/macOS

## 3. 安装与启动

在 `backend` 目录执行：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

启动后访问：

- Swagger: `http://127.0.0.1:8000/docs`
- 健康检查: `http://127.0.0.1:8000/health`

## 4. 快速调用示例

### 4.1 创建任务

```bash
curl -s -X POST "http://127.0.0.1:8000/api/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "inputUrl": "https://example.com",
    "mode": "list",
    "schema": {},
    "selectorSpec": {},
    "runtimeConfig": {}
  }'
```

### 4.2 任务规划（占位版）

```bash
curl -s -X POST "http://127.0.0.1:8000/api/tasks/<TASK_ID>/plan" \
  -H "Content-Type: application/json" \
  -d '{"prompt":"抓取标题和链接，支持翻页"}'
```

### 4.3 执行抓取

```bash
curl -s -X POST "http://127.0.0.1:8000/api/tasks/<TASK_ID>/run" \
  -H "Content-Type: application/json" \
  -d '{"maxPages":1,"maxItemsPerPage":20}'
```

### 4.4 获取结果

```bash
curl -s "http://127.0.0.1:8000/api/runs/<RUN_ID>/result"
```

## 5. 说明

- 当前为 MVP 骨架：
  - `/plan` 使用规则逻辑模拟 LLM 规划
  - `/run` 为同步执行，便于快速验证链路
- 生产化建议：
  - 用消息队列改为异步执行
  - 接入真实 LLM（规划、选择器修复、字段归一化）
  - 增加权限、审计、限流与合规策略
