"""PII masking and unmasking for LLM calls.

NEVER send raw employee PII to any LLM provider.
Mask before the call; re-hydrate locally after.

Masked tokens:
  [EMPLOYEE_NAME]   — employee's full name
  [EMAIL]           — employee's email address
  [PHONE]           — employee's phone number
  [CONTACT_NAME]    — emergency contact name
  [CONTACT_PHONE]   — emergency contact phone
"""

from __future__ import annotations

TOKEN_EMPLOYEE_NAME = "[EMPLOYEE_NAME]"
TOKEN_EMAIL = "[EMAIL]"
TOKEN_PHONE = "[PHONE]"
TOKEN_CONTACT_NAME = "[CONTACT_NAME]"
TOKEN_CONTACT_PHONE = "[CONTACT_PHONE]"


def mask_employee(text: str, employee: dict) -> tuple[str, dict[str, str]]:
    """Replace known employee PII in *text* with tokens.

    Returns (masked_text, reverse_mapping) where reverse_mapping maps
    token -> original value for re-hydration.
    """
    mapping: dict[str, str] = {}

    def _replace(original: str, token: str) -> None:
        nonlocal text
        if original and original in text:
            mapping[token] = original
            text = text.replace(original, token)

    _replace(employee.get("name", ""), TOKEN_EMPLOYEE_NAME)
    _replace(employee.get("email", ""), TOKEN_EMAIL)
    _replace(employee.get("phone", ""), TOKEN_PHONE)

    ec = employee.get("emergency_contact") or {}
    _replace(ec.get("name", ""), TOKEN_CONTACT_NAME)
    _replace(ec.get("phone", ""), TOKEN_CONTACT_PHONE)

    return text, mapping


def unmask(text: str, mapping: dict[str, str]) -> str:
    """Re-hydrate PII tokens in *text* using the reverse mapping."""
    for token, original in mapping.items():
        text = text.replace(token, original)
    return text


def build_safe_employee_context(employee: dict) -> str:
    """Build a PII-free employee context string for LLM system prompts."""
    country = employee.get("country", "")
    office = employee.get("office", "")
    grade = employee.get("grade", "")
    join_date = employee.get("join_date", "")
    transfer = employee.get("transfer")

    lines = [
        f"Employee: {TOKEN_EMPLOYEE_NAME}",
        f"Country: {country}",
        f"Office: {office}",
        f"Grade: {grade}",
        f"Join date: {join_date}",
    ]
    if transfer:
        lines.append(f"Transferred from: {transfer.get('from_country', '')} on {transfer.get('date', '')}")
    return "\n".join(lines)


def contains_pii(text: str, employee: dict) -> bool:
    """Return True if *text* contains raw PII from the employee record."""
    checks = [
        employee.get("name", ""),
        employee.get("email", ""),
        employee.get("phone", ""),
    ]
    ec = employee.get("emergency_contact") or {}
    checks.extend([ec.get("name", ""), ec.get("phone", "")])
    return any(v and v in text for v in checks)
