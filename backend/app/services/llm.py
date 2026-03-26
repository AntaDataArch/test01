from __future__ import annotations

import json
import re
from typing import Any

import httpx


def _build_chat_completions_url(base_url: str) -> str:
    normalized = base_url.strip().rstrip('/')
    if normalized.endswith('/chat/completions'):
        return normalized
    if normalized.endswith('/v1'):
        return f'{normalized}/chat/completions'
    return f'{normalized}/v1/chat/completions'


def _extract_json_from_text(content: str) -> Any:
    fenced_match = re.search(
        r'```json\s*(.*?)\s*```',
        content,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fenced_match:
        return json.loads(fenced_match.group(1))

    stripped = content.strip()
    if stripped.startswith('{') or stripped.startswith('['):
        return json.loads(stripped)

    object_match = re.search(r'(\{.*\}|\[.*\])', content, flags=re.DOTALL)
    if object_match:
        return json.loads(object_match.group(1))

    raise ValueError('Model output does not contain valid JSON payload')


async def extract_region_with_llm(
    *,
    base_url: str,
    api_key: str | None,
    model: str,
    temperature: float,
    max_tokens: int,
    system_prompt: str | None,
    page_url: str,
    user_prompt: str,
    region_text: str,
) -> dict[str, Any]:
    endpoint = _build_chat_completions_url(base_url)
    headers = {'Content-Type': 'application/json'}
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'

    base_system_prompt = (
        'You are a web data extraction assistant. '
        'Return strictly valid JSON without markdown. '
        'The response must be parseable by json.loads.'
    )
    full_system_prompt = (
        f'{base_system_prompt}\n\n{system_prompt.strip()}'
        if system_prompt and system_prompt.strip()
        else base_system_prompt
    )
    extraction_prompt = (
        'Extract data from the provided page region text by following the '
        'user instruction. Respond with valid JSON only.\n\n'
        f'Page URL:\n{page_url}\n\n'
        f'User instruction:\n{user_prompt}\n\n'
        'Region text:\n'
        f'{region_text}'
    )
    payload = {
        'model': model,
        'temperature': temperature,
        'max_tokens': max_tokens,
        'messages': [
            {'role': 'system', 'content': full_system_prompt},
            {'role': 'user', 'content': extraction_prompt},
        ],
    }

    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(endpoint, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    choices = data.get('choices', [])
    if not choices:
        raise ValueError('LLM response missing choices')
    message = choices[0].get('message', {})
    content = message.get('content')
    if not isinstance(content, str) or not content.strip():
        raise ValueError('LLM response missing message content')

    parsed_json = _extract_json_from_text(content)
    return {
        'rawModelOutput': content,
        'parsedJson': parsed_json,
        'model': model,
    }
