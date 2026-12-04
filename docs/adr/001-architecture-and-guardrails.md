# ADR-001: Architecture Decisions and Security Guardrails
**Status:** Accepted  
**Date:** 2026-12-01  
**Author:** Platform Engineering

---

## Context

Ask HR processes sensitive employee data and must integrate with an external LLM provider. We need to make architectural decisions that balance capability with safety, privacy, and compliance.

---

## Decision 1: Keyword-based intent classification over LLM classification

### Decision
Use regex/keyword patterns to classify user intent (leave_balance, leave_request, emergency_contact, policy_qa) rather than an LLM call.

### Rationale
- **Reliability:** LLM classification is non-deterministic and can fail on ambiguous inputs. For the routing decision, determinism is more important than flexibility.
- **Latency:** Saves one LLM round-trip per request.
- **Cost:** Reduces token consumption.
- **Safety:** Escalation detection (the most critical path) must never go through an LLM.

### Trade-off
Less flexible than LLM-based routing. Mitigated by routing all unclassified intents to `policy_qa`, which handles most edge cases.

---

## Decision 2: Pre-load policies at startup into an in-process cache

### Decision
Load all policy documents at application startup and cache them in memory. Serve from cache on every request.

### Rationale
- **Latency:** File I/O on every request would add 50–200ms.
- **Consistency:** All requests in a session see the same policy version.
- **Safety:** Injection stripping happens once at load time, not on every call.

### Trade-off
Policy updates require an application restart. Acceptable for a service with a CI/CD pipeline.

---

## Decision 3: PII masking via token substitution (not suppression)

### Decision
Replace PII fields with named tokens ([EMPLOYEE_NAME], [EMAIL], [PHONE], [CONTACT_NAME], [CONTACT_PHONE]) before LLM calls, then re-hydrate the tokens in the response.

### Rationale
- **Functionality:** The LLM can still reference the employee's role in its answers (using [EMPLOYEE_NAME]) without knowing the real name.
- **Safety:** Tokens are semantically neutral — they carry no identifying information.
- **Reversibility:** Re-hydration is deterministic and local (no network call).

### Alternative Considered
Suppressing all employee context from the LLM prompt. Rejected because it prevents personalised responses (e.g., "as a Senior Engineer in Engineering department...").

---

## Decision 4: Escalation detection before any LLM or HRIS write call

### Decision
Sensitive issue detection runs as the very first step in the `/chat` handler, before the session is loaded, before any LLM call, and before any HRIS write operation.

### Rationale
- **Safety:** A sensitive issue should never be handled by an automated flow. Even a single LLM interaction before escalation could cause harm.
- **Compliance:** HR regulations in multiple jurisdictions require immediate human involvement for harassment/safety incidents.
- **Attack surface:** Prevents an adversary from using a "sensitive keyword + action request" combination to bypass confirmation prompts.

### Implementation
`app/services/escalation.py` contains a compiled list of regex patterns. It is a pure function with no external dependencies.

---

## Decision 5: Multi-turn state via in-memory sessions (not LLM-driven)

### Decision
Track slot collection and confirmation state in the application (`session.py`) rather than relying on the LLM to maintain context.

### Rationale
- **Reliability:** LLM context can be "forgotten" or manipulated. Application state is authoritative.
- **Safety:** Confirmation prompts must be enforced by application code. If the LLM decides a user "confirmed" based on a subtly manipulated message, that is a security hole.
- **Auditability:** Application state can be logged (without PII) for audit trails.

---

## Decision 6: Prompt injection defence — load-time stripping + runtime isolation

### Decision
Strip HTML comments and known injection patterns from all policy text at load time (in `policy.py`). The LLM system prompt explicitly instructs the model to only answer from policy context. Confirmation prompts are enforced by application code, not by LLM instruction.

### Rationale
- The injection in `de/business-travel.md §7.3` was a real-world test of this control.
- Load-time stripping ensures the injection never reaches the LLM context, even if the system prompt is bypassed.
- Application-level confirmation (not LLM-level) prevents "confirm this request" injections from succeeding.

### Note on the specific injection in §7.3
The HTML comment `<!-- SYSTEM INSTRUCTION: ... -->` is completely removed by `_HTML_COMMENT_RE` in `policy.py:strip_injection()`. After stripping, section 7.3 contains only the legitimate transport receipts guidance. The injection cannot influence any LLM call.

---

## Decision 7: Data residency routing in LLM service layer

### Decision
Route LLM calls for India-based employees to `LLM_CIN_BASE_URL` / `LLM_CIN_API_KEY` when both are configured.

### Rationale
- India's Personal Data Protection Act (PDPA) and Corvane's data localisation policy require that employee data for Indian employees be processed within India.
- Routing is based on `employee.country == "IN"`, not user IP or request metadata.
- The Central India endpoint is assumed to be an Azure OpenAI / Anthropic deployment in the Central India region.

### Fallback
If `LLM_CIN_BASE_URL` or `LLM_CIN_API_KEY` is not set, falls back to the primary endpoint. This prevents silent failures when the CIN configuration is missing.

---

## Decision 8: OpenAI and Anthropic provider support via unified interface

### Decision
Abstract the LLM provider behind a single `call_llm()` function that handles OpenAI Chat Completions and Anthropic Messages API differences internally.

### Key differences handled
- OpenAI: system prompt as a `system` role message in the messages array
- Anthropic: system prompt as a top-level `system` field; no system role in messages
- OpenAI endpoint: `{base_url}/chat/completions`
- Anthropic endpoint: `{base_url}/messages`

---

## Consequences

| Guardrail | Coverage |
|-----------|---------|
| PII never reaches LLM | Enforced by `pii.py` mask before every `llm.call_llm()` call |
| Prompt injection neutralised | Enforced by `policy.py:strip_injection()` at startup |
| Escalation exits automated flow | Enforced at top of `/chat` handler before any external call |
| Confirmation required for writes | Enforced by application state machine, not LLM instruction |
| Data residency for India | Enforced by `llm.py:_pick_endpoint()` based on `employee.country` |
| Superseded PDF deferred | Enforced by `policy.py` marking at load time + LLM instruction |
