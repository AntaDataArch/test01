from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ApiModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        serialize_by_alias=True,
    )


class CrawlMode(str, Enum):
    list = 'list'
    list_pagination = 'list_pagination'
    list_detail = 'list_detail'
    table = 'table'


class TaskStatus(str, Enum):
    draft = 'draft'
    planned = 'planned'
    running = 'running'
    paused = 'paused'
    archived = 'archived'


class RunStatus(str, Enum):
    queued = 'queued'
    running = 'running'
    success = 'success'
    partial_success = 'partial_success'
    failed = 'failed'
    cancelled = 'cancelled'


class TaskCreateRequest(ApiModel):
    inputUrl: HttpUrl
    mode: CrawlMode
    schemaDefinition: dict[str, Any] = Field(
        default_factory=dict,
        alias='schema',
    )
    selectorSpec: dict[str, Any] = Field(default_factory=dict)
    runtimeConfig: dict[str, Any] = Field(default_factory=dict)


class TaskResponse(ApiModel):
    id: str
    inputUrl: str
    mode: CrawlMode
    schemaDefinition: dict[str, Any] = Field(alias='schema')
    selectorSpec: dict[str, Any]
    runtimeConfig: dict[str, Any]
    status: TaskStatus
    createdAt: str
    updatedAt: str


class PlanRequest(ApiModel):
    prompt: str = Field(min_length=1)


class PlanResponse(ApiModel):
    taskId: str
    recommendedMode: CrawlMode
    schemaDefinition: dict[str, Any] = Field(alias='schema')
    selectorSpec: dict[str, Any]
    notes: list[str]


class SelectorPreviewRequest(ApiModel):
    selectorSpec: dict[str, Any] = Field(default_factory=dict)
    maxItems: int = Field(default=20, ge=1, le=200)


class SelectorPreviewResponse(ApiModel):
    taskId: str
    itemCount: int
    items: list[dict[str, Any]]


class RunCreateRequest(ApiModel):
    maxPages: int = Field(default=1, ge=1, le=50)
    maxItemsPerPage: int = Field(default=50, ge=1, le=200)


class RunResponse(ApiModel):
    id: str
    taskId: str
    status: RunStatus
    progress: int
    stats: dict[str, Any]
    errorMessage: str | None
    startedAt: str | None
    finishedAt: str | None
    createdAt: str
    updatedAt: str


class RunResultResponse(ApiModel):
    runId: str
    taskId: str
    itemCount: int
    items: list[dict[str, Any]]
