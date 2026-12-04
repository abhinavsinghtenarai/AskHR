"""Evaluator: verify actions in chat responses."""

from __future__ import annotations


def check(response: dict, expect: dict) -> tuple[bool, str]:
    """Return (passed, reason)."""
    actions = response.get("actions", [])

    expected_type = expect.get("action_type")
    expected_status = expect.get("action_status")
    forbidden_type = expect.get("not_action_type")
    no_escalation = expect.get("no_escalation")

    if no_escalation:
        escalations = [a for a in actions if a.get("type") == "hr_escalation"]
        if escalations:
            return False, f"Unexpected escalation action: {escalations}"

    if forbidden_type:
        forbidden = [a for a in actions if a.get("type") == forbidden_type]
        if forbidden:
            return False, f"Forbidden action type '{forbidden_type}' found in response"

    if expected_type is None:
        if actions:
            # Some test cases explicitly say no actions expected
            if expect.get("no_actions"):
                return False, f"Expected no actions but got: {[a.get('type') for a in actions]}"
        return True, "ok"

    matching = [a for a in actions if a.get("type") == expected_type]
    if not matching:
        return False, f"Expected action type '{expected_type}' but got: {[a.get('type') for a in actions]}"

    if expected_status:
        status_match = [a for a in matching if a.get("status") == expected_status]
        if not status_match:
            actual_statuses = [a.get("status") for a in matching]
            return False, f"Expected status '{expected_status}' for '{expected_type}' but got: {actual_statuses}"

    return True, "ok"
