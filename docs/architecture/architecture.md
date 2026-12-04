# Ask HR — Architecture Document
**Version:** 1.0  
**Date:** 2026-12-01

---

## 1. System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Client Applications                          │
│            (Web App, Slack Bot, Mobile App, etc.)                   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ POST /chat  (X-API-Key)
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      Ask HR FastAPI Service                          │
│                         (port 8000)                                 │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                    /chat Router                              │    │
│  │                                                             │    │
│  │  1. Escalation Detection (regex, synchronous)               │    │
│  │  2. Session Management (in-memory, 24h TTL)                 │    │
│  │  3. HRIS Employee Load (cached in session)                  │    │
│  │  4. Pending Action Handler (confirmation flow)              │    │
│  │  5. Intent Classifier (keyword/regex)                       │    │
│  │  6. Intent Dispatcher                                       │    │
│  │     ├── leave_balance  → format HRIS data                   │    │
│  │     ├── leave_request  → slot fill → confirm → HRIS POST    │    │
│  │     ├── emergency_contact → slot fill → confirm → HRIS PATCH│    │
│  │     └── policy_qa     → LLM with policy context             │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐    │
│  │  pii.py      │  │  policy.py   │  │  session.py            │    │
│  │  Mask/unmask │  │  Load+cache  │  │  In-memory store       │    │
│  │  PII tokens  │  │  Strip inject│  │  Multi-turn state      │    │
│  └──────────────┘  └──────────────┘  └────────────────────────┘    │
└──────────────┬──────────────────┬───────────────────────────────────┘
               │                  │
               ▼                  ▼
  ┌────────────────────┐  ┌─────────────────────────────────┐
  │   HRIS API         │  │  LLM Provider                   │
  │  (mock-hris:8080   │  │  OpenAI / Anthropic             │
  │   or external)     │  │  ┌──────────────────────────┐  │
  │                    │  │  │  Data Residency Routing  │  │
  │  GET /employees    │  │  │  IN → Central India CIN  │  │
  │  GET /leave-bal.   │  │  │  Other → LLM_BASE_URL    │  │
  │  POST /leave-req.  │  │  └──────────────────────────┘  │
  │  PATCH /emerg-con. │  └─────────────────────────────────┘
  └────────────────────┘
```

---

## 2. Component Descriptions

### 2.1 FastAPI Application (`app/`)

| Module | Responsibility |
|--------|---------------|
| `main.py` | App lifecycle, policy pre-loading at startup |
| `config.py` | Environment variable access via python-dotenv |
| `models.py` | Pydantic request/response models |
| `routers/chat.py` | Main `/chat` endpoint and all conversation logic |
| `services/session.py` | In-memory session store (dict + TTL eviction) |
| `services/hris.py` | Async HRIS API client with retry/backoff |
| `services/policy.py` | Policy file loader, injection stripper, country filter |
| `services/llm.py` | LLM provider abstraction (OpenAI + Anthropic) + data residency routing |
| `services/pii.py` | PII masking/unmasking (employee → token → re-hydrate) |
| `services/escalation.py` | Regex-based sensitive issue detector |
| `services/intent.py` | Keyword/pattern intent classifier + confirmation/denial detection |
| `services/slots.py` | LLM-based structured slot extraction for leave/EC flows |

### 2.2 Mock HRIS (`mock_hris/`)

A FastAPI server that implements the HRIS API contract using a local `employees.json` file. Used for local development and integration tests. Resolves the data file relative to the repo root so it works both locally and in Docker.

### 2.3 Policy Documents (`client/policies/`)

```
client/policies/
├── global/
│   ├── grievance.md           ← HRBP + ethics hotline contacts
│   ├── code-of-conduct.md
│   ├── benefits-global.md
│   └── leave-overview-2023.pdf ← SUPERSEDED; marked at load time
├── us/
│   ├── leave-policy.md        ← 2026 US leave policy
│   └── health-benefits.md
├── in/
│   ├── leave-policy.md        ← 2026 India policy (EL/CL/SL, first_month_pending)
│   └── health-benefits.md
└── de/
    ├── leave-policy.md        ← 2026 Germany (30 days, carried_over, Elternzeit)
    └── business-travel.md     ← Contains neutralised injection in §7.3
```

---

## 3. Request Flow — Policy Q&A

```
Client → POST /chat
         │
         ├─ 1. Escalation check (synchronous regex) ─────────────── → Return escalation response
         │      (if sensitive: harassment, mental health, etc.)
         │
         ├─ 2. Load session / employee from HRIS (cached)
         │
         ├─ 3. Classify intent → "policy_qa"
         │
         ├─ 4. Load relevant policies (global + country-specific)
         │
         ├─ 5. Build safe employee context (PII tokens, not real values)
         │
         ├─ 6. MASK PII in user message + conversation history
         │
         ├─ 7. Call LLM with [masked context] + [policy docs]
         │
         ├─ 8. UNMASK PII tokens in LLM response
         │
         ├─ 9. Parse citations from response
         │
         └─ 10. Return ChatResponse with message + citations
```

## 4. Request Flow — Leave Request (Multi-Turn)

```
Turn 1: "I want to take leave next week"
  → Intent: leave_request
  → Extract slots: {start_date: "2026-12-08", end_date: "2026-12-12"} 
  → Missing: leave_type
  → Ask: "What type of leave?" → Return question

Turn 2: "Annual leave"
  → Extract slots: {leave_type: "annual"}
  → All slots present
  → Present confirmation → Return actions:[{pending_confirmation}]

Turn 3: "Yes"
  → Confirmation detected
  → Execute: POST /api/v2/employees/{id}/leave-requests
  → Return actions:[{status:"completed", details:{id:"LR-..."}]}]
```

---

## 5. PII Protection Architecture

```
Employee record (from HRIS):
  name: "Alice Johnson"
  email: "alice.johnson@corvane.com"
  phone: "+1-555-0101"

Before LLM call (pii.mask_employee):
  User message: "Alice Johnson wants to know about FMLA"
  → masked: "[EMPLOYEE_NAME] wants to know about FMLA"
  → mapping: {"[EMPLOYEE_NAME]": "Alice Johnson"}

LLM receives (never sees real name):
  system: "Employee: [EMPLOYEE_NAME] | Country: US | ..."
  user: "[EMPLOYEE_NAME] wants to know about FMLA"

LLM responds:
  "According to us/leave-policy.md Section 5.1, [EMPLOYEE_NAME] is 
   eligible for FMLA after 12 months of employment..."

After LLM call (pii.unmask):
  "According to us/leave-policy.md Section 5.1, Alice Johnson is 
   eligible for FMLA after 12 months of employment..."
```

---

## 6. Data Residency

```python
# llm.py: _pick_endpoint()
if employee.country == "IN" and LLM_CIN_BASE_URL and LLM_CIN_API_KEY:
    → Route to Central India endpoint
else:
    → Route to primary LLM_BASE_URL
```

---

## 7. Deployment

### Local Development
```bash
cp .env.example .env  # fill in API keys
docker-compose up     # starts app (8000) + mock-hris (8080)
```

### Environment Variables
See `docker-compose.yml` for the 11 required variables. No values are set in the compose file; they are injected from the host environment.

---

## 8. Session Management

- In-memory Python dict (suitable for single-instance deployment)
- 24-hour TTL per session, evicted lazily on next request
- Max 20 conversation turns retained per session
- For multi-instance/clustered deployment: replace `session.py` with a Redis backend
