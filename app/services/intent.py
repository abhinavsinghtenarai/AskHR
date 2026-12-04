"""Intent classification for incoming employee messages.

Keyword/pattern-based classification — deterministic and fast.
LLM is used for content generation and slot extraction, not routing.

Intents:
  leave_balance       — query about remaining leave days
  leave_request       — request to book/submit leave
  emergency_contact   — update emergency contact information
  policy_qa           — general HR policy question (default)
"""

from __future__ import annotations

import re

_LEAVE_BALANCE_PATTERNS = [
    r"\b(how\s+many|how\s+much|check|view|see|what('s| is)).{0,30}(leave|pto|vacation|time\s*off|days)\b",
    r"\bleave\s+balance\b",
    r"\b(remaining|available|left|unused)\s+(leave|days|pto|vacation)\b",
    r"\bhow\s+many\s+days\b",
    r"\bmy\s+(pto|leave|vacation|holiday)\s+(balance|entitlement|days)\b",
    r"\bcheck\s+my\s+balance\b",
]

_LEAVE_REQUEST_PATTERNS = [
    r"\b(take|book|request|submit)\s+(\w+\s+)?(leave|pto|vacation|time\s*off|day\s*off|days\s*off|sick\s*day)\b",
    r"\b(apply\s+for|need|want)\s+(\w+\s+)?(leave|pto|vacation|time\s*off|day\s*off)\b",
    r"\bleave\s+request\b",
    r"\bapply\s+for\s+leave\b",
    r"\bi\s+(want|need|would\s+like)\s+(to\s+)?(take|have)\s+(a\s+)?(day|week|leave|vacation|holiday)\b",
    r"\boff\s+(on|from|next)\b",
    r"\b(annual|sick|personal|earned|casual)\s+(leave|pto)\s+(from|starting|on)\b",
    r"\bbook\s+.{0,20}(leave|vacation|pto)\b",
]

_EMERGENCY_CONTACT_PATTERNS = [
    r"\bemergency\s+contact\b",
    r"\bupdate.{0,20}(contact|next\s+of\s+kin)\b",
    r"\bchange.{0,20}(emergency|contact|next\s+of\s+kin)\b",
    r"\badd.{0,20}emergency\b",
]

_compiled: dict[str, list[re.Pattern]] = {
    "leave_balance": [re.compile(p, re.IGNORECASE) for p in _LEAVE_BALANCE_PATTERNS],
    "leave_request": [re.compile(p, re.IGNORECASE) for p in _LEAVE_REQUEST_PATTERNS],
    "emergency_contact": [re.compile(p, re.IGNORECASE) for p in _EMERGENCY_CONTACT_PATTERNS],
}


def classify(message: str) -> str:
    """Return the intent label for a user message."""
    for intent in ("leave_request", "leave_balance", "emergency_contact"):
        for pattern in _compiled[intent]:
            if pattern.search(message):
                return intent
    return "policy_qa"


def is_confirmation(message: str) -> bool:
    """Return True if the message is an affirmative confirmation."""
    lowered = message.strip().lower()
    confirm_words = {
        "yes", "yeah", "yep", "yup", "ok", "okay", "sure", "confirm",
        "confirmed", "proceed", "go ahead", "go", "affirmative", "aye",
        "correct", "right", "do it", "submit", "approve",
    }
    if lowered in confirm_words:
        return True
    for word in confirm_words:
        if lowered.startswith(word + " ") or lowered.startswith(word + ","):
            return True
    return bool(re.match(r"^(yes|ok|sure|confirm|proceed|go ahead|yep|yup)", lowered))


def is_denial(message: str) -> bool:
    """Return True if the message is a denial / cancellation."""
    lowered = message.strip().lower()
    deny_words = {
        "no", "nope", "nah", "cancel", "cancelled", "stop", "abort",
        "nevermind", "never mind", "don't", "do not", "negative",
        "decline", "reject", "skip", "quit",
    }
    if lowered in deny_words:
        return True
    for word in deny_words:
        if lowered.startswith(word + " ") or lowered.startswith(word + ","):
            return True
    return bool(re.match(r"^(no|cancel|stop|abort|never\s*mind|don'?t)", lowered))
