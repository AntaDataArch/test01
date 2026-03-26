from __future__ import annotations

from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException

from .db import init_database
from .models import (
    PlanRequest,
    PlanResponse,
    RunCreateRequest,
    RunResponse,
    RunResultResponse,
    RunStatus,
    SelectorPreviewRequest,
    SelectorPreviewResponse,
    TaskCreateRequest,
    TaskResponse,
)
from .repository import (
    create_run,
    create_task,
    get_recent_run_by_task,
    get_run,
    get_run_items,
    get_task,
    replace_run_results,
    update_run,
    update_task_plan,
)
from .services.crawler import crawl_with_playwright, extract_preview
from .services.planner import plan_from_prompt

app = FastAPI(
    title='LLM Autonomous Crawler API',
    version='0.1.0',
    description='Minimal runnable FastAPI + Playwright crawler skeleton.',
)


@app.on_event('startup')
def on_startup() -> None:
    init_database()


@app.get('/health')
def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.post('/api/tasks', response_model=TaskResponse)
def api_create_task(payload: TaskCreateRequest) -> TaskResponse:
    return create_task(payload)


@app.get('/api/tasks/{task_id}', response_model=TaskResponse)
def api_get_task(task_id: str) -> TaskResponse:
    try:
        return get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post('/api/tasks/{task_id}/plan', response_model=PlanResponse)
def api_plan_task(task_id: str, payload: PlanRequest) -> PlanResponse:
    try:
        task = get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    plan = plan_from_prompt(payload.prompt, task.inputUrl)
    updated = update_task_plan(
        task_id=task_id,
        mode=plan['mode'],
        schema=plan['schema'],
        selector_spec=plan['selectorSpec'],
    )
    return PlanResponse(
        taskId=updated.id,
        recommendedMode=updated.mode,
        schema=updated.schemaDefinition,
        selectorSpec=updated.selectorSpec,
        notes=plan['notes'],
    )


@app.post(
    '/api/tasks/{task_id}/selector/preview',
    response_model=SelectorPreviewResponse,
)
async def api_selector_preview(
    task_id: str,
    payload: SelectorPreviewRequest,
) -> SelectorPreviewResponse:
    try:
        task = get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    merged_selector_spec = (
        payload.selectorSpec if payload.selectorSpec else task.selectorSpec
    )
    if not merged_selector_spec:
        raise HTTPException(
            status_code=400,
            detail='selectorSpec is empty; call /plan or provide selectorSpec.',
        )

    items = await extract_preview(
        url=task.inputUrl,
        selector_spec=merged_selector_spec,
        max_items=payload.maxItems,
    )
    return SelectorPreviewResponse(taskId=task_id, itemCount=len(items), items=items)


@app.post('/api/tasks/{task_id}/run', response_model=RunResponse)
async def api_create_run(task_id: str, payload: RunCreateRequest) -> RunResponse:
    try:
        task = get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if not task.selectorSpec:
        raise HTTPException(
            status_code=400,
            detail='selectorSpec is empty; call /plan or edit task spec first.',
        )

    run = create_run(task_id, payload)
    started_at = datetime.now(UTC).isoformat()
    update_run(
        run.id,
        status=RunStatus.running,
        progress=10,
        started_at=started_at,
        stats={'phase': 'crawling'},
    )

    try:
        crawl_result = await crawl_with_playwright(
            url=task.inputUrl,
            selector_spec=task.selectorSpec,
            max_pages=payload.maxPages,
            max_items_per_page=payload.maxItemsPerPage,
        )
        pages = crawl_result['pages']
        items = crawl_result['items']
        replace_run_results(run.id, pages, items)
        final_status = RunStatus.success if items else RunStatus.partial_success
        finished_at = datetime.now(UTC).isoformat()
        return update_run(
            run.id,
            status=final_status,
            progress=100,
            finished_at=finished_at,
            stats={
                'phase': 'done',
                'pageCount': len(pages),
                'itemCount': len(items),
            },
        )
    except Exception as exc:
        finished_at = datetime.now(UTC).isoformat()
        return update_run(
            run.id,
            status=RunStatus.failed,
            progress=100,
            finished_at=finished_at,
            error_message=str(exc),
            stats={'phase': 'failed'},
        )


@app.get('/api/runs/{run_id}', response_model=RunResponse)
def api_get_run(run_id: str) -> RunResponse:
    try:
        return get_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get('/api/runs/{run_id}/result', response_model=RunResultResponse)
def api_get_run_result(run_id: str) -> RunResultResponse:
    try:
        run = get_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    items = get_run_items(run_id)
    return RunResultResponse(
        runId=run.id,
        taskId=run.taskId,
        itemCount=len(items),
        items=items,
    )


@app.get('/api/tasks/{task_id}/result/latest', response_model=RunResultResponse)
def api_get_latest_run_result(task_id: str) -> RunResultResponse:
    recent_run = get_recent_run_by_task(task_id)
    if recent_run is None:
        raise HTTPException(status_code=404, detail=f'No runs found for task: {task_id}')

    items = get_run_items(recent_run.id)
    return RunResultResponse(
        runId=recent_run.id,
        taskId=task_id,
        itemCount=len(items),
        items=items,
    )
