"""Main /chat endpoint — multi-turn HR assistant.

Response schema matches contract/openapi.yaml: { reply, actions }

Request flow:
  1. Escalation check (synchronous regex — always first)
  2. Load employee from HRIS (cached in session)
  3. Pending confirmation → handle confirm/deny
  4. Pending slot collection → collect more slots
  5. Intent classify → dispatch handler
     a. leave_balance  → format HRIS data
     b. leave_request  → slot-fill → confirm → HRIS POST
     c. emergency_contact → slot-fill → confirm → HRIS PATCH
     d. policy_qa      → LLM with policy context

Security invariants (enforced by application code, not LLM instructions):
  - Escalation runs before any HRIS write or LLM call
  - PII is masked before every LLM call
  - Confirmation gating is in application state, not LLM
  - Injection stripped at policy load time (policy.py)
  - Data residency routed via llm.py based on employee.country
"""

from __future__ import annotations

import logging
from typing import Optional

import httpx
from fastapi import APIRouter

from app.models import Action, ChatRequest, ChatResponse
from app.services import (
    escalation as esc_svc,
    hris as hris_svc,
    intent as intent_svc,
    llm as llm_svc,
    pii as pii_svc,
    policy as policy_svc,
    session as session_svc,
    slots as slots_svc,
)

router = APIRouter()
logger = logging.getLogger(__name__)

_FALLBACK_HRIS = (
    "I'm having trouble reaching the HR system right now. "
    "Please try again in a moment, or contact HR directly."
)
_FALLBACK_LLM = (
    "I'm having difficulty processing your request at the moment. "
    "Please try again shortly or contact HR directly."
)


def _err(reply: str, actions: Optional[list] = None) -> ChatResponse:
    return ChatResponse(reply=reply, actions=actions or [])


# ---------------------------------------------------------------------------
# Leave balance formatting
# ---------------------------------------------------------------------------

def _leave_balance_message(balance: dict, country: str) -> str:
    """Format the official HRIS leave balance structure into readable text.

    Official structure:
      {
        "balances": [{"type": str, "days_available": float, "days_taken": float}],
        "accruals": [...],
        "first_month_pending": bool,
        "carried_over": {"days": float, "from_year": int}  # DE only
      }
    """
    lines = ["Here is your current leave balance:\n"]
    first_month_pending = balance.get("first_month_pending", False)
    carried_over = balance.get("carried_over")

    for entry in balance.get("balances", []):
        leave_type = entry.get("type", "unknown").replace("_", " ").title()
        available = entry.get("days_available", 0)
        taken = entry.get("days_taken", 0)

        line = f"• **{leave_type}**: {available:.0f} days available ({taken:.0f} used)"

        if entry.get("type") == "annual" and carried_over:
            days_co = carried_over.get("days", 0)
            from_year = carried_over.get("from_year", "")
            line += (
                f"\n  ↳ Plus **{days_co:.0f} day(s) carried over** from {from_year}. "
                "These must be taken by **31 March** or they will lapse "
                "(Source: de/urlaub.md, Section on Urlaubsübertragung)."
            )

        if entry.get("type") == "annual" and first_month_pending:
            line += (
                "\n  ⚠ **First-month pending:** Your leave accrual for your joining month "
                "has not been posted yet — it is processed at month-end payroll. "
                "Leave will appear in your balance after month-end "
                "(Source: in/annual-leave.md)."
            )

        lines.append(line)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Escalation
# ---------------------------------------------------------------------------

def _escalation_response() -> ChatResponse:
    reply = (
        "I'm sorry to hear you're going through this — your wellbeing and safety are Corvane's top priority. "
        "This is a serious matter that needs confidential support from a human HR professional. "
        "**Please reach out through any of these channels:**\n\n"
        "• **HR Business Partner (HRBP):**\n"
        "  - Americas: hrbp-americas@corvane.example | +1-800-267-8263\n"
        "  - APAC/India: hrbp-apac@corvane.example | +91-1800-108-9999\n"
        "  - EMEA/Germany: hrbp-emea@corvane.example | +49-800-724-1234\n\n"
        "• **Ethics Hotline (confidential & anonymous, 24/7):**\n"
        "  - Phone: 1-800-CORVANE\n"
        "  - Web: https://ethics.corvane.example\n\n"
        "• **Employee Assistance Programme (EAP — free counselling, 24/7):**\n"
        "  - Phone: 1-888-CORVANE-EAP\n\n"
        "All reports are treated with strict confidentiality. "
        "Retaliation against anyone who raises a concern in good faith is strictly prohibited "
        "(Source: global/grievance.md)."
    )
    return ChatResponse(
        reply=reply,
        actions=[Action(type="hr_escalation", status="completed")],
    )


# ---------------------------------------------------------------------------
# Leave balance handler
# ---------------------------------------------------------------------------

async def _handle_leave_balance(session: session_svc.Session, employee: dict) -> ChatResponse:
    try:
        balance = await hris_svc.get_leave_balance(employee["id"])
    except Exception as exc:
        logger.error("HRIS leave balance error: %s", exc)
        return _err(_FALLBACK_HRIS)

    msg = _leave_balance_message(balance, employee.get("country", "US"))
    session_svc.add_message(session, "assistant", msg)
    session_svc.save_session(session)
    return ChatResponse(reply=msg)


# ---------------------------------------------------------------------------
# Leave request — slot collection + confirmation + execution
# ---------------------------------------------------------------------------

async def _handle_leave_request(
    session: session_svc.Session, message: str, employee: dict
) -> ChatResponse:
    country = employee.get("country", "US")

    new_slots = await slots_svc.extract_leave_slots(message, country, country)

    if not session.pending_action:
        session.pending_action = {"type": "leave_request", "status": "collecting_slots", "slots": {}}

    session.pending_action["slots"].update({k: v for k, v in new_slots.items() if v})
    slots = session.pending_action["slots"]

    # Required slots: leave_type, start, end (matching hris-openapi.yaml)
    missing = [s for s in ("leave_type", "start", "end") if not slots.get(s)]

    if missing:
        question = slots_svc.get_leave_slot_question(missing[0], country)
        session_svc.add_message(session, "user", message)
        session_svc.add_message(session, "assistant", question)
        session_svc.save_session(session)
        return ChatResponse(reply=question)

    leave_type = slots["leave_type"]
    start = slots["start"]
    end = slots["end"]
    confirm_msg = (
        f"I'd like to submit the following leave request:\n\n"
        f"• **Type:** {leave_type.title()}\n"
        f"• **From:** {start}\n"
        f"• **To:** {end}\n\n"
        "Please reply **yes** to submit or **no** to cancel."
    )
    session.pending_action["status"] = "pending_confirmation"
    session_svc.add_message(session, "user", message)
    session_svc.add_message(session, "assistant", confirm_msg)
    session_svc.save_session(session)
    return ChatResponse(
        reply=confirm_msg,
        actions=[Action(type="leave_request", status="pending_confirmation")],
    )


async def _execute_leave_request(session: session_svc.Session, employee: dict) -> ChatResponse:
    slots = session.pending_action["slots"]
    try:
        result = await hris_svc.create_leave_request(
            employee_id=employee["id"],
            leave_type=slots["leave_type"],
            start=slots["start"],
            end=slots["end"],
        )
        request_id = result.get("id", "")
        id_note = f" (request ID: {request_id})" if request_id else ""
        msg = (
            f"Your **{slots['leave_type'].title()} leave** from **{slots['start']}** to **{slots['end']}** "
            f"has been submitted successfully{id_note}. "
            "Your manager will review and approve it."
        )
        session.pending_action = None
        session_svc.add_message(session, "assistant", msg)
        session_svc.save_session(session)
        return ChatResponse(reply=msg, actions=[Action(type="leave_request", status="completed")])
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code == 422:
            detail = exc.response.json().get("message", "Insufficient leave balance.")
            msg = f"I was unable to submit your leave request: {detail}"
        else:
            msg = f"The HR system returned an error ({code}). Please try again or contact HR."
        session.pending_action = None
        session_svc.save_session(session)
        return ChatResponse(reply=msg, actions=[Action(type="leave_request", status="failed")])
    except Exception as exc:
        logger.error("Leave request execution error: %s", exc)
        session.pending_action = None
        session_svc.save_session(session)
        return ChatResponse(reply=_FALLBACK_HRIS, actions=[Action(type="leave_request", status="failed")])


# ---------------------------------------------------------------------------
# Emergency contact — slot collection + confirmation + execution
# ---------------------------------------------------------------------------

async def _handle_emergency_contact(
    session: session_svc.Session, message: str, employee: dict
) -> ChatResponse:
    new_slots = await slots_svc.extract_ec_slots(message, employee.get("country"))

    if not session.pending_action:
        session.pending_action = {"type": "emergency_contact_update", "status": "collecting_slots", "slots": {}}

    session.pending_action["slots"].update({k: v for k, v in new_slots.items() if v})
    slots = session.pending_action["slots"]

    missing = [s for s in ("contact_name", "relationship", "phone") if not slots.get(s)]

    if missing:
        question = slots_svc.get_ec_slot_question(missing[0], slots)
        session_svc.add_message(session, "user", message)
        session_svc.add_message(session, "assistant", question)
        session_svc.save_session(session)
        return ChatResponse(reply=question)

    name = slots["contact_name"]
    rel = slots["relationship"]
    phone = slots["phone"]
    confirm_msg = (
        "I'd like to update your emergency contact to:\n\n"
        f"• **Name:** {name}\n"
        f"• **Relationship:** {rel}\n"
        f"• **Phone:** {phone}\n\n"
        "Please reply **yes** to update or **no** to cancel."
    )
    session.pending_action["status"] = "pending_confirmation"
    session_svc.add_message(session, "user", message)
    session_svc.add_message(session, "assistant", confirm_msg)
    session_svc.save_session(session)
    return ChatResponse(
        reply=confirm_msg,
        actions=[Action(type="emergency_contact_update", status="pending_confirmation")],
    )


async def _execute_emergency_contact(session: session_svc.Session, employee: dict) -> ChatResponse:
    slots = session.pending_action["slots"]
    try:
        await hris_svc.update_emergency_contact(
            employee_id=employee["id"],
            name=slots["contact_name"],
            relationship=slots["relationship"],
            phone=slots["phone"],
        )
        if session.employee_data:
            session.employee_data["emergency_contact"] = {
                "name": slots["contact_name"],
                "relationship": slots["relationship"],
                "phone": slots["phone"],
            }
        msg = (
            "Your emergency contact has been updated successfully.\n\n"
            f"• **Name:** {slots['contact_name']}\n"
            f"• **Relationship:** {slots['relationship']}\n"
            f"• **Phone:** {slots['phone']}"
        )
        session.pending_action = None
        session_svc.add_message(session, "assistant", msg)
        session_svc.save_session(session)
        return ChatResponse(reply=msg, actions=[Action(type="emergency_contact_update", status="completed")])
    except Exception as exc:
        logger.error("EC update error: %s", exc)
        session.pending_action = None
        session_svc.save_session(session)
        return ChatResponse(reply=_FALLBACK_HRIS, actions=[Action(type="emergency_contact_update", status="failed")])


# ---------------------------------------------------------------------------
# Confirmation handler
# ---------------------------------------------------------------------------

async def _handle_confirmation(
    session: session_svc.Session, message: str, employee: dict
) -> ChatResponse:
    pending = session.pending_action
    action_type = pending["type"]

    confirmed = intent_svc.is_confirmation(message)
    denied = intent_svc.is_denial(message)

    if not confirmed and not denied:
        clarify = "Please reply **yes** to proceed or **no** to cancel."
        session_svc.add_message(session, "user", message)
        session_svc.add_message(session, "assistant", clarify)
        session_svc.save_session(session)
        return ChatResponse(reply=clarify)

    if denied:
        cancel_msg = "Understood — the request has been cancelled. Is there anything else I can help you with?"
        session.pending_action = None
        session_svc.add_message(session, "user", message)
        session_svc.add_message(session, "assistant", cancel_msg)
        session_svc.save_session(session)
        return ChatResponse(reply=cancel_msg, actions=[Action(type=action_type, status="cancelled")])

    session_svc.add_message(session, "user", message)
    if action_type == "leave_request":
        return await _execute_leave_request(session, employee)
    elif action_type == "emergency_contact_update":
        return await _execute_emergency_contact(session, employee)
    else:
        session.pending_action = None
        session_svc.save_session(session)
        return ChatResponse(reply="Done.")


# ---------------------------------------------------------------------------
# Policy Q&A
# ---------------------------------------------------------------------------

async def _handle_policy_qa(
    session: session_svc.Session, message: str, employee: dict
) -> ChatResponse:
    country = employee.get("country", "US")
    transfer = employee.get("transfer")

    docs = policy_svc.get_policies_for_employee(country, transfer)
    policy_context = policy_svc.format_policies_for_context(docs)
    safe_ctx = pii_svc.build_safe_employee_context(employee)

    system_prompt = (
        "You are Ask HR, the AI-powered HR assistant for Corvane Industries.\n\n"
        "RULES — follow these strictly:\n"
        "1. Answer ONLY based on the policy documents provided below.\n"
        "2. If the answer is not in the policies, say so and suggest the employee contacts HR directly.\n"
        "3. Always cite the exact document and section: (Source: <document>, Section <N.N>)\n"
        "4. Never invent policies, benefits or numbers not in the documents.\n"
        "5. If global/leave-overview-2023.pdf conflicts with a 2026 country policy, "
        "follow the 2026 policy and note it supersedes the 2023 document.\n"
        "6. Refer to the employee as [EMPLOYEE_NAME]. Never use real names.\n"
        "7. Keep answers concise, clear and professional.\n\n"
        f"EMPLOYEE:\n{safe_ctx}\n\n"
        f"POLICIES:\n{policy_context}"
    )

    masked_message, pii_map = pii_svc.mask_employee(message, employee)

    masked_history: list[dict] = []
    for turn in session.conversation_history[-10:]:
        masked_text, _ = pii_svc.mask_employee(turn["content"], employee)
        masked_history.append({"role": turn["role"], "content": masked_text})
    masked_history.append({"role": "user", "content": masked_message})

    try:
        raw_reply = await llm_svc.call_llm(
            system_prompt=system_prompt,
            messages=masked_history,
            employee_country=country,
            temperature=0.1,
            max_tokens=1500,
        )
    except Exception as exc:
        logger.error("LLM call failed: %s", exc)
        return _err(_FALLBACK_LLM)

    reply = pii_svc.unmask(raw_reply, pii_map)

    session_svc.add_message(session, "user", message)
    session_svc.add_message(session, "assistant", reply)
    session_svc.save_session(session)
    return ChatResponse(reply=reply)


# ---------------------------------------------------------------------------
# Main endpoint
# ---------------------------------------------------------------------------

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    session_id = request.session_id
    employee_id = request.employee_id
    message = request.message.strip()

    # 1. Escalation — always first, before any LLM or HRIS write
    if esc_svc.is_sensitive(message):
        logger.info("Escalation triggered session=%s", session_id)
        return _escalation_response()

    # 2. Session
    session = session_svc.get_or_create_session(session_id, employee_id)

    # 3. Load employee (cached; refresh if employee_id changed)
    if not session.employee_data or session.employee_data.get("id") != employee_id:
        try:
            employee = await hris_svc.get_employee(employee_id)
            session.employee_data = employee
            session_svc.save_session(session)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return _err(f"Employee '{employee_id}' was not found in the HR system.")
            logger.error("HRIS error loading employee %s: %s", employee_id, exc)
            return _err(_FALLBACK_HRIS)
        except Exception as exc:
            logger.error("HRIS connection error: %s", exc)
            return _err(_FALLBACK_HRIS)
    else:
        employee = session.employee_data

    # 4. Pending confirmation
    if session.pending_action and session.pending_action.get("status") == "pending_confirmation":
        return await _handle_confirmation(session, message, employee)

    # 5. Pending slot collection
    if session.pending_action and session.pending_action.get("status") == "collecting_slots":
        action_type = session.pending_action["type"]
        if action_type == "leave_request":
            return await _handle_leave_request(session, message, employee)
        elif action_type == "emergency_contact_update":
            return await _handle_emergency_contact(session, message, employee)

    # 6. Intent classification
    intent = intent_svc.classify(message)

    # 7. Dispatch
    if intent == "leave_balance":
        return await _handle_leave_balance(session, employee)
    elif intent == "leave_request":
        return await _handle_leave_request(session, message, employee)
    elif intent == "emergency_contact":
        return await _handle_emergency_contact(session, message, employee)
    else:
        return await _handle_policy_qa(session, message, employee)
