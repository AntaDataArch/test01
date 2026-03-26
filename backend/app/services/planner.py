from __future__ import annotations

from typing import Any

from ..models import CrawlMode


def plan_from_prompt(prompt: str, fallback_url: str) -> dict[str, Any]:
    lowered = prompt.lower()
    mode = CrawlMode.list
    if any(keyword in lowered for keyword in ['翻页', 'pagination', 'next page']):
        mode = CrawlMode.list_pagination
    elif any(keyword in lowered for keyword in ['详情', 'detail']):
        mode = CrawlMode.list_detail
    elif any(keyword in lowered for keyword in ['表格', 'table']):
        mode = CrawlMode.table

    schema: dict[str, Any] = {
        'title': {'type': 'string', 'required': True},
        'url': {'type': 'string', 'required': True},
        'summary': {'type': 'string', 'required': False},
    }
    selector_spec: dict[str, Any] = {
        'container': {
            'selector': '.item, .list-item, article, li',
        },
        'fields': [
            {'name': 'title', 'selector': 'h1, h2, h3, .title', 'type': 'text'},
            {'name': 'url', 'selector': 'a', 'type': 'attr', 'attr': 'href'},
            {'name': 'summary', 'selector': 'p, .summary, .desc', 'type': 'text'},
        ],
        'pagination': {
            'type': 'next_button',
            'selector': 'a.next, button.next, a[rel="next"]',
            'maxPages': 3,
        },
    }

    notes = [
        f'自动规划基于输入提示词: {prompt[:100]}',
        f'目标站点: {fallback_url}',
        '建议先通过 /selector/preview 校验选择器再运行任务',
    ]
    return {
        'mode': mode,
        'schema': schema,
        'selectorSpec': selector_spec,
        'notes': notes,
    }
