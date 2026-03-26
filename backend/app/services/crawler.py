from __future__ import annotations

import hashlib
import json
import base64
from typing import Any
from urllib.parse import urljoin

from playwright.async_api import async_playwright


def _normalize_href(base_url: str, href: str | None) -> str:
    if not href:
        return ''
    return urljoin(base_url, href.strip())


def _stable_hash(payload: dict[str, Any]) -> str:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(serialized.encode('utf-8')).hexdigest()


async def extract_preview(
    url: str,
    selector_spec: dict[str, Any],
    max_items: int,
) -> list[dict[str, Any]]:
    result = await crawl_with_playwright(
        url=url,
        selector_spec=selector_spec,
        max_pages=1,
        max_items_per_page=max_items,
    )
    return [item['data'] for item in result['items']]


async def get_page_snapshot(
    url: str,
    viewport_width: int,
    viewport_height: int,
    wait_ms: int,
) -> dict[str, Any]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': viewport_width, 'height': viewport_height}
        )
        page = await context.new_page()
        await page.goto(url, wait_until='domcontentloaded', timeout=60000)
        if wait_ms > 0:
            await page.wait_for_timeout(wait_ms)
        png_bytes = await page.screenshot(full_page=False, type='png')
        await context.close()
        await browser.close()

    return {
        'url': url,
        'imageBase64': base64.b64encode(png_bytes).decode('ascii'),
        'width': viewport_width,
        'height': viewport_height,
    }


async def get_region_text(
    url: str,
    region: dict[str, float],
    viewport_width: int,
    viewport_height: int,
    wait_ms: int,
    max_elements: int,
) -> dict[str, Any]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': viewport_width, 'height': viewport_height}
        )
        page = await context.new_page()
        await page.goto(url, wait_until='domcontentloaded', timeout=60000)
        if wait_ms > 0:
            await page.wait_for_timeout(wait_ms)

        in_view_texts = await page.evaluate(
            '''
            ({ region, maxElements }) => {
              const doc = document
              const all = Array.from(
                doc.querySelectorAll(
                  'h1,h2,h3,h4,h5,h6,p,li,td,th,a,span,div,article,section'
                )
              )
              const intersects = (rect, box) => {
                const xOverlap =
                  rect.left < box.x + box.width &&
                  rect.right > box.x
                const yOverlap =
                  rect.top < box.y + box.height &&
                  rect.bottom > box.y
                return xOverlap && yOverlap
              }
              const output = []
              for (const element of all) {
                const rect = element.getBoundingClientRect()
                if (rect.width <= 1 || rect.height <= 1) {
                  continue
                }
                if (!intersects(rect, region)) {
                  continue
                }
                const text = (element.innerText || '').trim()
                if (!text) {
                  continue
                }
                output.push(text)
                if (output.length >= maxElements) {
                  break
                }
              }
              return output
            }
            ''',
            {'region': region, 'maxElements': max_elements},
        )

        await context.close()
        await browser.close()

    deduplicated: list[str] = []
    seen: set[str] = set()
    for text in in_view_texts:
        key = ' '.join(text.split())
        if key in seen:
            continue
        seen.add(key)
        deduplicated.append(text)

    return {
        'text': '\n'.join(deduplicated),
        'sourceElementCount': len(deduplicated),
    }


async def get_region_dom_fields(
    url: str,
    region: dict[str, float],
    field_rules: list[dict[str, Any]],
    viewport_width: int,
    viewport_height: int,
    wait_ms: int,
    max_elements: int,
) -> dict[str, Any]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': viewport_width, 'height': viewport_height}
        )
        page = await context.new_page()
        await page.goto(url, wait_until='domcontentloaded', timeout=60000)
        if wait_ms > 0:
            await page.wait_for_timeout(wait_ms)

        extracted = await page.evaluate(
            '''
            ({ region, fieldRules, maxElements }) => {
              const intersects = (rect, box) => {
                const xOverlap =
                  rect.left < box.x + box.width &&
                  rect.right > box.x
                const yOverlap =
                  rect.top < box.y + box.height &&
                  rect.bottom > box.y
                return xOverlap && yOverlap
              }
              const output = {}
              for (const rule of fieldRules) {
                const nodes = Array.from(document.querySelectorAll(rule.selector))
                const values = []
                for (const node of nodes) {
                  const rect = node.getBoundingClientRect()
                  if (rect.width <= 1 || rect.height <= 1) {
                    continue
                  }
                  if (!intersects(rect, region)) {
                    continue
                  }
                  let value = null
                  if (rule.type === 'attr') {
                    const attrName = rule.attr || 'href'
                    value = node.getAttribute(attrName)
                  } else if (rule.type === 'html') {
                    value = node.innerHTML
                  } else {
                    value = node.innerText
                  }
                  if (typeof value === 'string') {
                    const normalized = value.trim()
                    if (normalized) {
                      values.push(normalized)
                    }
                  }
                  if (values.length >= maxElements) {
                    break
                  }
                }
                output[rule.name] = values
              }
              return output
            }
            ''',
            {
                'region': region,
                'fieldRules': field_rules,
                'maxElements': max_elements,
            },
        )

        await context.close()
        await browser.close()

    row_count = max((len(values) for values in extracted.values()), default=0)
    rows: list[dict[str, Any]] = []
    for index in range(row_count):
        row: dict[str, Any] = {}
        for field_name, values in extracted.items():
            value = values[index] if index < len(values) else None
            if isinstance(value, str) and value.startswith('/'):
                value = urljoin(url, value)
            row[field_name] = value
        rows.append(row)

    return {
        'fields': extracted,
        'rows': rows,
        'sourceElementCount': sum(len(values) for values in extracted.values()),
    }


async def crawl_with_playwright(
    url: str,
    selector_spec: dict[str, Any],
    max_pages: int,
    max_items_per_page: int,
) -> dict[str, Any]:
    pages: list[dict[str, Any]] = []
    all_items: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()

    container_selector = (
        selector_spec.get('container', {}).get('selector')
        or 'article, li, .item, .list-item'
    )
    field_specs = selector_spec.get('fields', [])
    pagination_selector = (
        selector_spec.get('pagination', {}).get('selector')
        or 'a.next, button.next, a[rel="next"]'
    )

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(url, wait_until='domcontentloaded', timeout=45000)

        current_page_index = 1
        while current_page_index <= max_pages:
            await page.wait_for_timeout(600)
            records = await _extract_records(
                page=page,
                page_url=page.url,
                container_selector=container_selector,
                field_specs=field_specs,
                max_items_per_page=max_items_per_page,
            )

            unique_records: list[dict[str, Any]] = []
            for record in records:
                item_hash = _stable_hash(record['data'])
                if item_hash in seen_hashes:
                    continue
                seen_hashes.add(item_hash)
                unique_records.append(
                    {
                        'pageIndex': current_page_index,
                        'sourceUrl': record['sourceUrl'],
                        'data': record['data'],
                        'hash': item_hash,
                    }
                )

            pages.append(
                {
                    'pageIndex': current_page_index,
                    'pageUrl': page.url,
                    'itemCount': len(unique_records),
                    'status': 'ok',
                }
            )
            all_items.extend(unique_records)

            if current_page_index >= max_pages:
                break

            next_node = page.locator(pagination_selector).first
            if await next_node.count() == 0:
                break

            try:
                await next_node.click(timeout=5000)
                await page.wait_for_load_state('domcontentloaded', timeout=15000)
            except Exception:
                break

            current_page_index += 1

        await context.close()
        await browser.close()

    return {
        'pages': pages,
        'items': all_items,
    }


async def _extract_records(
    page: Any,
    page_url: str,
    container_selector: str,
    field_specs: list[dict[str, Any]],
    max_items_per_page: int,
) -> list[dict[str, Any]]:
    containers = page.locator(container_selector)
    total = await containers.count()
    limit = min(total, max_items_per_page)
    extracted: list[dict[str, Any]] = []

    for index in range(limit):
        node = containers.nth(index)
        data: dict[str, Any] = {}
        for field in field_specs:
            field_name = field.get('name')
            if not field_name:
                continue

            field_selector = field.get('selector', '')
            field_type = field.get('type', 'text')
            field_attr = field.get('attr')
            target = node.locator(field_selector).first if field_selector else node

            value = await _extract_field_value(
                node=target,
                field_type=field_type,
                field_attr=field_attr,
                page_url=page_url,
            )
            data[field_name] = value

        extracted.append(
            {
                'sourceUrl': page_url,
                'data': data,
            }
        )

    return extracted


async def _extract_field_value(
    node: Any,
    field_type: str,
    field_attr: str | None,
    page_url: str,
) -> Any:
    if await node.count() == 0:
        return None

    try:
        if field_type == 'attr':
            attr_name = field_attr or 'href'
            attr_value = await node.get_attribute(attr_name)
            if attr_name == 'href':
                return _normalize_href(page_url, attr_value)
            return attr_value

        if field_type == 'html':
            html = await node.inner_html()
            return html.strip()

        text = await node.inner_text()
        return text.strip()
    except Exception:
        return None
