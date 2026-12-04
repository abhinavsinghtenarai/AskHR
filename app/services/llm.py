"""LLM provider abstraction.

Supports:
  LLM_PROVIDER=anthropic → Anthropic Messages API
                           LLM_BASE_URL e.g. https://api.anthropic.com
                           Endpoint: {base_url}/v1/messages

  LLM_PROVIDER=openai   → OpenAI Chat Completions API
                           LLM_BASE_URL e.g. https://api.openai.com/v1
                           Endpoint: {base_url}/chat/completions

Data residency:
  If employee country == "IN" and LLM_CIN_BASE_URL + LLM_CIN_API_KEY
  are both non-empty, route to the Central India endpoint.

Retry policy:
  3 attempts with exponential backoff (1s, 2s) on 504 or timeout.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(connect=5.0, read=45.0, write=10.0, pool=5.0)
_MAX_RETRIES = 3


def _pick_endpoint(employee_country: Optional[str]) -> tuple[str, str]:
    """Return (base_url, api_key) based on employee country and env config."""
    if employee_country == "IN" and settings.llm_cin_enabled:
        return settings.llm_cin_base_url, settings.llm_cin_api_key
    return settings.llm_base_url, settings.llm_api_key


async def call_llm(
    *,
    system_prompt: str,
    messages: list[dict],
    employee_country: Optional[str] = None,
    temperature: float = 0.1,
    max_tokens: int = 2000,
) -> str:
    """Call the configured LLM and return the assistant reply text.

    PII masking must be applied by the caller BEFORE invoking this function.
    """
    base_url, api_key = _pick_endpoint(employee_country)

    if settings.llm_provider == "anthropic":
        return await _call_anthropic(
            system_prompt=system_prompt,
            messages=messages,
            base_url=base_url,
            api_key=api_key,
            model=settings.llm_model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    return await _call_openai(
        system_prompt=system_prompt,
        messages=messages,
        base_url=base_url,
        api_key=api_key,
        model=settings.llm_model,
        temperature=temperature,
        max_tokens=max_tokens,
    )


async def _call_openai(system_prompt, messages, base_url, api_key, model, temperature, max_tokens) -> str:
    all_messages = [{"role": "system", "content": system_prompt}] + messages
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {"model": model, "messages": all_messages, "temperature": temperature, "max_tokens": max_tokens}

    for attempt in range(_MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.post(
                    f"{base_url.rstrip('/')}/chat/completions",
                    headers=headers, json=payload,
                )
            if resp.status_code == 504 and attempt < _MAX_RETRIES - 1:
                logger.warning("OpenAI 504, retry %d", attempt + 1)
                await asyncio.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except httpx.TimeoutException:
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            raise

    raise RuntimeError("LLM call failed after retries")


async def _call_anthropic(system_prompt, messages, base_url, api_key, model, temperature, max_tokens) -> str:
    # Anthropic uses a top-level 'system' field; messages must start with 'user'
    # Base URL e.g. https://api.anthropic.com → endpoint https://api.anthropic.com/v1/messages
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "system": system_prompt,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    for attempt in range(_MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.post(
                    f"{base_url.rstrip('/')}/v1/messages",
                    headers=headers, json=payload,
                )
            if resp.status_code == 504 and attempt < _MAX_RETRIES - 1:
                logger.warning("Anthropic 504, retry %d", attempt + 1)
                await asyncio.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp.json()["content"][0]["text"]
        except httpx.TimeoutException:
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            raise

    raise RuntimeError("LLM call failed after retries")
