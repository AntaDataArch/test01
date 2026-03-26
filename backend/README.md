# LLM Autonomous Crawler (MVP Skeleton)

最小可运行后端骨架，包含：

- 数据库表结构（`db/schema.sql`）
- FastAPI 接口（任务、规划、预览、运行、结果）
- Playwright 抓取执行器（同步最小版）
- 前端交互页面（模型配置 + 区域框选 + LLM 抽取）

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
  frontend/
    index.html
    app.js
    styles.css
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

- 前端工作台: `http://127.0.0.1:8000/ui`
- Swagger: `http://127.0.0.1:8000/docs`
- 健康检查: `http://127.0.0.1:8000/health`

## 4. 前端区域抽取工作流

1. 打开 `/ui`
2. 配置：
   - 目标网址
   - 模型地址（OpenAI 兼容，例如 `https://api.openai.com/v1`）
   - API Key（可选）
   - 模型名称（如 `gpt-4o-mini`）
   - 用户提示词（例如“抽取标题和链接，返回 JSON 数组”）
   - 可将模型配置保存为“预设”，后续一键切换
3. 点击“加载页面快照”
4. 在中间快照区域拖拽框选目标区域
5. 选择抽取模式：
   - 文本模式：先提取区域文本，再交给模型
   - DOM 精准模式：按字段规则（selector/type/attr）提取结构化源数据
6. 可选择关闭“启用大模型整理 JSON”，仅预览源结构化数据
7. 点击“抽取选中区域数据”
8. 右侧查看 `parsedJson`、区域原始文本、源载荷

## 5. 快速调用示例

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

## 6. 说明

- 当前为 MVP 骨架：
  - `/plan` 使用规则逻辑模拟 LLM 规划
  - `/run` 为同步执行，便于快速验证链路
- 生产化建议：
  - 用消息队列改为异步执行
  - 接入真实 LLM（规划、选择器修复、字段归一化）
  - 增加权限、审计、限流与合规策略
