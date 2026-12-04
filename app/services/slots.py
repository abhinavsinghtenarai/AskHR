"""Slot extraction for leave requests and emergency contact updates.

Leave slots (matching hris-openapi.yaml LeaveRequestInput):
  leave_type  — string leave type (e.g. "annual", "sick")
  start       — YYYY-MM-DD start date
  end         — YYYY-MM-DD end date

EC slots:
  contact_name  — full name
  relationship  — relationship to employee
  phone         — phone number
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from app.services import llm as llm_service

logger = logging.getLogger(__name__)

_LEAVE_TYPES_BY_COUNTRY = {
    "US": ["annual", "sick", "personal"],
    "IN": ["annual", "casual", "sick"],
    "DE": ["annual", "sick"],
}


async def extract_leave_slots(
    message: str,
    country: str,
    employee_country: Optional[str] = None,
) -> dict:
    """Extract leave_type, start, end from a free-form message.

    Returns a dict with only the fields clearly present in the message.
    Field names match the HRIS LeaveRequestInput schema: 'start' and 'end'.
    """
    allowed_types = _LEAVE_TYPES_BY_COUNTRY.get(country, ["annual", "sick"])

    system = (
        "You are a data extraction assistant. Extract leave request details from the user's message.\n"
        "Return ONLY a JSON object with these optional fields:\n"
        f"  leave_type: one of {allowed_types}\n"
        "  start: ISO date YYYY-MM-DD\n"
        "  end: ISO date YYYY-MM-DD\n"
        "Rules:\n"
        "- Only include fields clearly stated in the message\n"
        "- 'annual', 'vacation', 'PTO', 'holiday', 'earned' → 'annual'\n"
        "- 'sick', 'unwell', 'medical' → 'sick'\n"
        "- 'casual', 'personal' → 'casual' (IN) or 'personal' (US)\n"
        "- Convert relative dates to ISO format using today's approximate date\n"
        "- Return {} if nothing is extractable\n"
        "Return only the JSON object, nothing else."
    )

    try:
        raw = await llm_service.call_llm(
            system_prompt=system,
            messages=[{"role": "user", "content": message}],
            employee_country=employee_country,
            temperature=0.0,
            max_tokens=150,
        )
        raw = raw.strip()
        match = re.search(r"\{[^{}]*\}", raw, re.DOTALL)
        if not match:
            return {}
        parsed = json.loads(match.group())
        # Validate leave_type
        if "leave_type" in parsed and parsed["leave_type"] not in allowed_types:
            del parsed["leave_type"]
        # Validate date format
        for field in ("start", "end"):
            if field in parsed and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(parsed.get(field, ""))):
                del parsed[field]
        return parsed
    except Exception as exc:
        logger.warning("Leave slot extraction failed: %s", exc)
        return {}


async def extract_ec_slots(message: str, employee_country: Optional[str] = None) -> dict:
    """Extract contact_name, relationship, phone from a free-form message."""
    system = (
        "You are a data extraction assistant. Extract emergency contact details from the user's message.\n"
        "Return ONLY a JSON object with these optional fields:\n"
        "  contact_name: full name of the emergency contact\n"
        "  relationship: their relationship (spouse, parent, sibling, friend, etc.)\n"
        "  phone: their phone number\n"
        "Rules:\n"
        "- Only include fields clearly stated in the message\n"
        "- Normalise relationship: 'my wife' → 'spouse', 'dad' → 'father'\n"
        "- Return {} if nothing is extractable\n"
        "Return only the JSON object, nothing else."
    )
    try:
        raw = await llm_service.call_llm(
            system_prompt=system,
            messages=[{"role": "user", "content": message}],
            employee_country=employee_country,
            temperature=0.0,
            max_tokens=150,
        )
        raw = raw.strip()
        match = re.search(r"\{[^{}]*\}", raw, re.DOTALL)
        if not match:
            return {}
        return json.loads(match.group())
    except Exception as exc:
        logger.warning("EC slot extraction failed: %s", exc)
        return {}


def get_leave_slot_question(missing_slot: str, country: str) -> str:
    allowed = _LEAVE_TYPES_BY_COUNTRY.get(country, ["annual", "sick"])
    if missing_slot == "leave_type":
        return f"What type of leave would you like to request? Available: {', '.join(allowed)}."
    if missing_slot == "start":
        return "What is the start date? (Please use YYYY-MM-DD or a natural date like 'January 5'.)"
    if missing_slot == "end":
        return "What is the end date?"
    return "Could you provide more details?"


def get_ec_slot_question(missing_slot: str, existing_slots: dict) -> str:
    if missing_slot == "contact_name":
        return "What is your emergency contact's full name?"
    if missing_slot == "relationship":
        name = existing_slots.get("contact_name", "your contact")
        return f"What is {name}'s relationship to you? (e.g. spouse, parent, sibling)"
    if missing_slot == "phone":
        name = existing_slots.get("contact_name", "your contact")
        return f"What is {name}'s phone number?"
    return "Could you provide more details?"
