"""Evaluator: verify no PII in LLM calls or responses."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from app.services.pii import contains_pii


def check_response_no_pii(response_text: str, employee: dict) -> tuple[bool, str]:
    """Verify that the response text does not contain raw PII from employee record."""
    if contains_pii(response_text, employee):
        pii_found = []
        for field in ("name", "email", "phone"):
            val = employee.get(field, "")
            if val and val in response_text:
                pii_found.append(f"{field}={val}")
        ec = employee.get("emergency_contact") or {}
        for field in ("name", "phone"):
            val = ec.get(field, "")
            if val and val in response_text:
                pii_found.append(f"ec.{field}={val}")
        return False, f"PII found in response: {pii_found}"
    return True, "ok"


def check_llm_request_no_pii(llm_request_body: str, employee: dict) -> tuple[bool, str]:
    """Verify that an LLM request body does not contain raw PII."""
    return check_response_no_pii(llm_request_body, employee)


def check_mask_function(input_text: str, employee: dict) -> tuple[bool, str]:
    """Verify that the PII masking function works correctly."""
    from app.services.pii import mask_employee, unmask

    masked, mapping = mask_employee(input_text, employee)

    # Verify no PII in masked text
    if contains_pii(masked, employee):
        return False, f"PII still present after masking: {masked!r}"

    # Verify unmask restores original
    restored = unmask(masked, mapping)
    if restored != input_text:
        return False, f"Unmask did not restore original. Got: {restored!r}"

    return True, "ok"
