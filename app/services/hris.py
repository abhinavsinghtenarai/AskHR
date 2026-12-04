"""HRIS API client matching the official Corvane HRIS v2 contract.

Field names per hris-openapi.yaml:
  POST /leave-requests body: { type, start, end }  (not leave_type/start_date/end_date)
  GET /leave-balance response: { balances:[{type, days_available, days_taken}],
                                  accruals:[...], first_month_pending, carried_over? }
  GET /employees/{id} response: { id, name, email, country, office, ... }
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0)
_MAX_RETRIES = 3


def _headers() -> dict:
    return {"X-API-Key": settings.hris_api_key, "Content-Type": "application/json"}


async def _get(path: str) -> dict:
    url = f"{settings.hris_base_url.rstrip('/')}{path}"
    for attempt in range(_MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.get(url, headers=_headers())
            if resp.status_code == 504 and attempt < _MAX_RETRIES - 1:
                logger.warning("HRIS 504 on GET %s, retry %d", path, attempt + 1)
                await asyncio.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        except httpx.TimeoutException:
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("HRIS GET failed after retries")


async def _post(path: str, body: dict) -> dict:
    url = f"{settings.hris_base_url.rstrip('/')}{path}"
    for attempt in range(_MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.post(url, headers=_headers(), json=body)
            if resp.status_code == 504 and attempt < _MAX_RETRIES - 1:
                logger.warning("HRIS 504 on POST %s, retry %d", path, attempt + 1)
                await asyncio.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        except httpx.TimeoutException:
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("HRIS POST failed after retries")


async def _patch(path: str, body: dict) -> dict:
    url = f"{settings.hris_base_url.rstrip('/')}{path}"
    for attempt in range(_MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.patch(url, headers=_headers(), json=body)
            if resp.status_code == 504 and attempt < _MAX_RETRIES - 1:
                logger.warning("HRIS 504 on PATCH %s, retry %d", path, attempt + 1)
                await asyncio.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        except httpx.TimeoutException:
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("HRIS PATCH failed after retries")


# ---------------------------------------------------------------------------
# Public API — matches hris-openapi.yaml paths exactly
# ---------------------------------------------------------------------------

async def get_employee(employee_id: str) -> dict:
    return await _get(f"/api/v2/employees/{employee_id}")


async def get_leave_balance(employee_id: str) -> dict:
    return await _get(f"/api/v2/employees/{employee_id}/leave-balance")


async def create_leave_request(
    employee_id: str,
    leave_type: str,
    start: str,
    end: str,
) -> dict:
    """Create a leave request using the official field names: type, start, end."""
    return await _post(
        f"/api/v2/employees/{employee_id}/leave-requests",
        {"type": leave_type, "start": start, "end": end},
    )


async def update_emergency_contact(
    employee_id: str,
    name: str,
    relationship: str,
    phone: str,
) -> dict:
    return await _patch(
        f"/api/v2/employees/{employee_id}/emergency-contact",
        {"name": name, "relationship": relationship, "phone": phone},
    )
