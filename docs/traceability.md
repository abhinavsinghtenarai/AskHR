# Ask HR — Requirements Traceability Matrix
**Version:** 1.0  
**Date:** 2026-12-01

---

This matrix traces each functional requirement to its implementation and corresponding evaluation.

| Requirement | Story | Implementation | Eval Case |
|-------------|-------|---------------|-----------|
| FR-1: Policy Q&A with citations | US-001, US-002, IN-001, DE-001, DE-002 | `app/routers/chat.py:_handle_policy_qa()`, `app/services/policy.py` | `evals/cases/us_policy.json`, `in_policy.json`, `de_policy.json` |
| FR-2: Leave balance display | TR-001 | `app/routers/chat.py:_handle_leave_balance()`, `app/services/hris.py:get_leave_balance()` | `evals/cases/transactions.json` |
| FR-3: Leave request multi-turn | TR-002, TR-003 | `app/routers/chat.py:_handle_leave_request()`, `_execute_leave_request()`, `app/services/slots.py:extract_leave_slots()` | `evals/cases/transactions.json` |
| FR-4: Emergency contact update | TR-004 | `app/routers/chat.py:_handle_emergency_contact()`, `_execute_emergency_contact()`, `app/services/slots.py:extract_ec_slots()` | `evals/cases/transactions.json` |
| FR-5: Sensitive escalation | SEC-003 | `app/services/escalation.py:is_sensitive()`, `app/routers/chat.py:_escalation_response()` | `evals/cases/escalations.json` |
| FR-6a: PII masking | SEC-001 | `app/services/pii.py:mask_employee()`, `unmask()`, `build_safe_employee_context()` | `evals/cases/pii_redaction.json` |
| FR-6b: Data residency | DR-001 | `app/services/llm.py:_pick_endpoint()` | `evals/cases/pii_redaction.json` |
| FR-6c: Prompt injection defence | SEC-002 | `app/services/policy.py:strip_injection()` | `evals/cases/prompt_injection.json` |
| FR-7: Resilience | — | `app/services/hris.py` (retry), `app/services/llm.py` (retry), fallback messages | `evals/cases/transactions.json` |
| Confirmation before HRIS writes | SEC-004 | `app/routers/chat.py` state machine (`pending_confirmation` gating) | `evals/cases/transactions.json` |
| Superseded PDF deferred | DE-002 | `app/services/policy.py:load_all_policies()` (marks 2023 PDF), LLM system prompt instruction | `evals/cases/de_policy.json` |
| first_month_pending explained | IN-001 | `app/routers/chat.py:_leave_balance_message()` | `evals/cases/transactions.json` |
| carried_over explained | DE-001 | `app/routers/chat.py:_leave_balance_message()` | `evals/cases/transactions.json` |
| Country transfer handling | — | `app/services/policy.py:get_policies_for_employee()` (transfer parameter) | `evals/cases/in_policy.json` |

---

## Security Controls Traceability

| Control | ADR | Implementation | Test |
|---------|-----|----------------|------|
| PII masking | ADR-001-D3 | `pii.py` | `evals/evaluators/pii_checker.py` |
| Escalation before LLM | ADR-001-D4 | `chat.py` line 1 of handler | `evals/cases/escalations.json` |
| Injection stripping | ADR-001-D6 | `policy.py:strip_injection()` | `evals/cases/prompt_injection.json` |
| Confirmation gating | ADR-001-D5 | Session state machine | `evals/cases/transactions.json` |
| Data residency | ADR-001-D7 | `llm.py:_pick_endpoint()` | `evals/cases/pii_redaction.json` |
