from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from .db import get_connection
from .models import (
    CrawlMode,
    RunCreateRequest,
    RunResponse,
    RunStatus,
    TaskCreateRequest,
    TaskResponse,
    TaskStatus,
)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _new_id(prefix: str) -> str:
    return f'{prefix}_{uuid.uuid4().hex}'


def _to_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False)


def _from_json(data: str | None) -> dict[str, Any]:
    if not data:
        return {}
    return json.loads(data)


def create_task(payload: TaskCreateRequest) -> TaskResponse:
    task_id = _new_id('task')
    now = _now_iso()
    with get_connection() as connection:
        connection.execute(
            '''
            INSERT INTO crawl_tasks (
                id, input_url, mode, schema_json, selector_spec_json,
                runtime_config_json, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                task_id,
                str(payload.inputUrl),
                payload.mode.value,
                _to_json(payload.schemaDefinition),
                _to_json(payload.selectorSpec),
                _to_json(payload.runtimeConfig),
                TaskStatus.draft.value,
                now,
                now,
            ),
        )

    return get_task(task_id)


def get_task(task_id: str) -> TaskResponse:
    with get_connection() as connection:
        row = connection.execute(
            '''
            SELECT id, input_url, mode, schema_json, selector_spec_json,
                   runtime_config_json, status, created_at, updated_at
            FROM crawl_tasks
            WHERE id = ?
            ''',
            (task_id,),
        ).fetchone()

    if row is None:
        raise KeyError(f'Task not found: {task_id}')

    return TaskResponse(
        id=row['id'],
        inputUrl=row['input_url'],
        mode=CrawlMode(row['mode']),
        schemaDefinition=_from_json(row['schema_json']),
        selectorSpec=_from_json(row['selector_spec_json']),
        runtimeConfig=_from_json(row['runtime_config_json']),
        status=TaskStatus(row['status']),
        createdAt=row['created_at'],
        updatedAt=row['updated_at'],
    )


def update_task_spec(
    task_id: str,
    schema: dict[str, Any],
    selector_spec: dict[str, Any],
) -> TaskResponse:
    now = _now_iso()
    with get_connection() as connection:
        updated = connection.execute(
            '''
            UPDATE crawl_tasks
            SET schema_json = ?,
                selector_spec_json = ?,
                status = ?,
                updated_at = ?
            WHERE id = ?
            ''',
            (
                _to_json(schema),
                _to_json(selector_spec),
                TaskStatus.planned.value,
                now,
                task_id,
            ),
        )
        if updated.rowcount == 0:
            raise KeyError(f'Task not found: {task_id}')

    return get_task(task_id)


def update_task_plan(
    task_id: str,
    *,
    mode: CrawlMode,
    schema: dict[str, Any],
    selector_spec: dict[str, Any],
) -> TaskResponse:
    now = _now_iso()
    with get_connection() as connection:
        updated = connection.execute(
            '''
            UPDATE crawl_tasks
            SET mode = ?,
                schema_json = ?,
                selector_spec_json = ?,
                status = ?,
                updated_at = ?
            WHERE id = ?
            ''',
            (
                mode.value,
                _to_json(schema),
                _to_json(selector_spec),
                TaskStatus.planned.value,
                now,
                task_id,
            ),
        )
        if updated.rowcount == 0:
            raise KeyError(f'Task not found: {task_id}')

    return get_task(task_id)


def create_run(task_id: str, payload: RunCreateRequest) -> RunResponse:
    run_id = _new_id('run')
    now = _now_iso()
    stats = {
        'maxPages': payload.maxPages,
        'maxItemsPerPage': payload.maxItemsPerPage,
        'pageCount': 0,
        'itemCount': 0,
    }
    with get_connection() as connection:
        connection.execute(
            '''
            INSERT INTO crawl_runs (
                id, task_id, status, progress, stats_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                run_id,
                task_id,
                RunStatus.queued.value,
                0,
                _to_json(stats),
                now,
                now,
            ),
        )

    return get_run(run_id)


def get_run(run_id: str) -> RunResponse:
    with get_connection() as connection:
        row = connection.execute(
            '''
            SELECT id, task_id, status, progress, stats_json, error_message,
                   started_at, finished_at, created_at, updated_at
            FROM crawl_runs
            WHERE id = ?
            ''',
            (run_id,),
        ).fetchone()

    if row is None:
        raise KeyError(f'Run not found: {run_id}')

    return RunResponse(
        id=row['id'],
        taskId=row['task_id'],
        status=RunStatus(row['status']),
        progress=row['progress'],
        stats=_from_json(row['stats_json']),
        errorMessage=row['error_message'],
        startedAt=row['started_at'],
        finishedAt=row['finished_at'],
        createdAt=row['created_at'],
        updatedAt=row['updated_at'],
    )


def update_run(
    run_id: str,
    *,
    status: RunStatus,
    progress: int,
    stats: dict[str, Any] | None = None,
    error_message: str | None = None,
    started_at: str | None = None,
    finished_at: str | None = None,
) -> RunResponse:
    now = _now_iso()
    with get_connection() as connection:
        current = connection.execute(
            'SELECT stats_json FROM crawl_runs WHERE id = ?',
            (run_id,),
        ).fetchone()
        if current is None:
            raise KeyError(f'Run not found: {run_id}')
        saved_stats = _from_json(current['stats_json'])
        merged_stats = saved_stats if stats is None else {**saved_stats, **stats}

        connection.execute(
            '''
            UPDATE crawl_runs
            SET status = ?,
                progress = ?,
                stats_json = ?,
                error_message = ?,
                started_at = COALESCE(?, started_at),
                finished_at = COALESCE(?, finished_at),
                updated_at = ?
            WHERE id = ?
            ''',
            (
                status.value,
                progress,
                _to_json(merged_stats),
                error_message,
                started_at,
                finished_at,
                now,
                run_id,
            ),
        )

    return get_run(run_id)


def replace_run_results(
    run_id: str,
    pages: list[dict[str, Any]],
    items: list[dict[str, Any]],
) -> None:
    with get_connection() as connection:
        connection.execute(
            'DELETE FROM crawl_run_items WHERE run_id = ?',
            (run_id,),
        )
        connection.execute(
            'DELETE FROM crawl_run_pages WHERE run_id = ?',
            (run_id,),
        )

        page_id_mapping: dict[int, str] = {}
        for page in pages:
            page_id = _new_id('page')
            page_id_mapping[page['pageIndex']] = page_id
            connection.execute(
                '''
                INSERT INTO crawl_run_pages (
                    id, run_id, page_index, page_url, item_count,
                    status, screenshot_path, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    page_id,
                    run_id,
                    page['pageIndex'],
                    page['pageUrl'],
                    page['itemCount'],
                    page.get('status', 'ok'),
                    page.get('screenshotPath'),
                    _now_iso(),
                ),
            )

        for index, item in enumerate(items):
            connection.execute(
                '''
                INSERT INTO crawl_run_items (
                    id, run_id, page_id, item_index, data_json,
                    data_hash, source_url, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    _new_id('item'),
                    run_id,
                    page_id_mapping.get(item['pageIndex']),
                    index,
                    _to_json(item['data']),
                    item['hash'],
                    item['sourceUrl'],
                    _now_iso(),
                ),
            )


def get_run_items(run_id: str) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            '''
            SELECT data_json
            FROM crawl_run_items
            WHERE run_id = ?
            ORDER BY item_index ASC
            ''',
            (run_id,),
        ).fetchall()

    return [_from_json(row['data_json']) for row in rows]


def get_recent_run_by_task(task_id: str) -> RunResponse | None:
    with get_connection() as connection:
        row = connection.execute(
            '''
            SELECT id
            FROM crawl_runs
            WHERE task_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            ''',
            (task_id,),
        ).fetchone()

    if row is None:
        return None
    return get_run(row['id'])
