from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .config import FRONTEND_DIR
from .db import init_database
from .models import (
    PageSnapshotRequest,
    PageSnapshotResponse,
    PlanRequest,
    PlanResponse,
    RegionExtractRequest,
    RegionExtractResponse,
    RunCreateRequest,
    RunResponse,
    RunResultResponse,
    RunStatus,
    RegionExtractionMode,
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
from .services.crawler import get_page_snapshot, get_region_dom_fields, get_region_text
from .services.llm import extract_region_with_llm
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


@app.get('/')
def frontend_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / 'index.html')


@app.get('/ui')
def frontend_ui() -> FileResponse:
    return FileResponse(FRONTEND_DIR / 'index.html')


@app.get('/frontend/app.js')
def frontend_js() -> FileResponse:
    return FileResponse(
        FRONTEND_DIR / 'app.js',
        media_type='application/javascript',
    )


@app.get('/frontend/styles.css')
def frontend_css() -> FileResponse:
    return FileResponse(FRONTEND_DIR / 'styles.css', media_type='text/css')


@app.post('/api/region/snapshot', response_model=PageSnapshotResponse)
async def api_region_snapshot(payload: PageSnapshotRequest) -> PageSnapshotResponse:
    snapshot = await get_page_snapshot(
        url=str(payload.url),
        viewport_width=payload.viewportWidth,
        viewport_height=payload.viewportHeight,
        wait_ms=payload.waitMs,
    )
    return PageSnapshotResponse(
        url=snapshot['url'],
        imageBase64=snapshot['imageBase64'],
        width=snapshot['width'],
        height=snapshot['height'],
    )


@app.post('/api/region/extract', response_model=RegionExtractResponse)
async def api_region_extract(payload: RegionExtractRequest) -> RegionExtractResponse:
    region_data = payload.region.model_dump()
    extracted_text = ''
    source_payload: object = None
    model_input = ''

    if payload.extractionMode == RegionExtractionMode.dom:
        if not payload.fieldRules:
            raise HTTPException(
                status_code=400,
                detail='fieldRules is required when extractionMode=dom',
            )
        dom_result = await get_region_dom_fields(
            url=str(payload.url),
            region=region_data,
            field_rules=[rule.model_dump() for rule in payload.fieldRules],
            viewport_width=payload.viewportWidth,
            viewport_height=payload.viewportHeight,
            wait_ms=payload.waitMs,
            max_elements=payload.maxElements,
        )
        source_element_count = dom_result['sourceElementCount']
        source_payload = dom_result['rows']
        extracted_text = '\n'.join(
            json.dumps(row, ensure_ascii=False) for row in dom_result['rows']
        )
        model_input = json.dumps(dom_result['rows'], ensure_ascii=False)
    else:
        region_result = await get_region_text(
            url=str(payload.url),
            region=region_data,
            viewport_width=payload.viewportWidth,
            viewport_height=payload.viewportHeight,
            wait_ms=payload.waitMs,
            max_elements=payload.maxElements,
        )
        extracted_text = region_result['text']
        source_element_count = region_result['sourceElementCount']
        source_payload = extracted_text
        model_input = extracted_text

    if not payload.useLlm:
        return RegionExtractResponse(
            url=str(payload.url),
            region=payload.region,
            extractedText=extracted_text,
            sourceElementCount=source_element_count,
            llmUsed=False,
            model='disabled',
            rawModelOutput='',
            parsedJson=source_payload,
            sourcePayload=source_payload,
        )

    try:
        llm_result = await extract_region_with_llm(
            base_url=payload.llm.baseUrl,
            api_key=payload.llm.apiKey,
            model=payload.llm.modelName,
            temperature=payload.llm.temperature,
            max_tokens=payload.llm.maxTokens,
            system_prompt=payload.llm.systemPrompt,
            page_url=str(payload.url),
            user_prompt=payload.userPrompt,
            region_text=model_input,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f'LLM extraction failed: {exc}',
        ) from exc
    return RegionExtractResponse(
        url=str(payload.url),
        region=payload.region,
        extractedText=extracted_text,
        sourceElementCount=source_element_count,
        llmUsed=True,
        model=llm_result['model'],
        rawModelOutput=llm_result['rawModelOutput'],
        parsedJson=llm_result['parsedJson'],
        sourcePayload=source_payload,
    )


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
