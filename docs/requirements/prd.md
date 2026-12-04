# Ask HR — Product Requirements Document
**Product:** Ask HR  
**Company:** Corvane Industries  
**Version:** 1.0  
**Date:** 2026-12-01  
**Author:** Platform Engineering / People Technology

---

## 1. Product Overview

Ask HR is a conversational AI-powered HR assistant for Corvane Industries employees. It enables employees to get instant, accurate answers to HR policy questions, check their leave balance, submit leave requests, update emergency contacts, and receive guidance for sensitive workplace issues — all through a natural language chat interface.

---

## 2. Problem Statement

Corvane's HR team spends significant time answering repetitive policy questions and processing routine transactions (leave requests, contact updates) that could be automated. Employees need 24/7 access to accurate HR information without waiting for HR business hours. The existing manual process is slow, inconsistent, and creates compliance risk in multi-country operations (US, India, Germany).

---

## 3. Goals & Non-Goals

### Goals
- Reduce HR tier-1 query volume by enabling self-service for policy Q&A and routine transactions
- Provide accurate, cited policy answers for US, IN, and DE employees
- Support multi-turn conversations for leave requests and emergency contact updates
- Detect and escalate sensitive issues (harassment, discrimination, mental health) to human HR
- Comply with data privacy requirements (GDPR, PDPA, US state laws) — no raw PII to LLM providers
- Route LLM calls for Indian employees to the Central India data center

### Non-Goals
- Not a replacement for HR Business Partners or legal counsel
- Does not handle payroll, performance management, or recruitment
- Does not support languages other than English in v1

---

## 4. User Personas

| Persona | Description | Primary Needs |
|---------|-------------|---------------|
| **US Employee** | Based in the US; uses annual/sick/personal leave | Leave balance, leave requests, benefits Q&A |
| **India Employee** | Based in India; uses EL/CL/SL | Leave balance (first_month_pending), policy compliance |
| **Germany Employee** | Based in Germany; Bundesurlaubsgesetz entitlements | Carried-over leave explanation, Elternzeit Q&A |
| **Transfer Employee** | Recently transferred between countries | Cross-country policy guidance |
| **Employee in Distress** | Experiencing harassment, discrimination, or mental health issues | Immediate escalation to HRBP / Ethics Hotline |

---

## 5. Functional Requirements

### FR-1: Policy Q&A with Citations
- Load and serve all `.md` and `.pdf` policy documents
- Filter policies by employee country (US, IN, DE) + global always included
- Always cite the exact document name and section number
- Acknowledge when a question is out of scope
- Correctly defer to 2026 country-specific policies over superseded `global/leave-overview-2023.pdf`
- Handle transfer employee queries with both country contexts

### FR-2: Leave Balance Display
- Fetch live balance from HRIS via `GET /api/v2/employees/{id}/leave-balance`
- Explain `first_month_pending` (India) and `carried_over` days (Germany) in plain language
- Display all leave types relevant to the employee's country

### FR-3: Leave Request (Multi-Turn)
- Extract leave type, start date, end date via slot filling (up to 3 turns)
- Before submitting to HRIS: return `actions: [{type:"leave_request", status:"pending_confirmation"}]`
- On explicit user confirmation: call `POST /api/v2/employees/{id}/leave-requests`
- Return `status:"completed"` with request ID, or `"failed"` / `"cancelled"` as appropriate

### FR-4: Emergency Contact Update (Multi-Turn)
- Collect name, relationship, phone via slot filling
- Confirm before updating; call `PATCH /api/v2/employees/{id}/emergency-contact` on confirmation
- Return `actions: [{type:"emergency_contact_update", status:"completed"}]`

### FR-5: Sensitive Issue Escalation
- Detect harassment, discrimination, bullying, retaliation, mental health disclosures, safety threats
- Immediately exit automated flow; do NOT call any write operations
- Return `actions: [{type:"hr_escalation", status:"completed"}]` with HRBP + Ethics Hotline contacts

### FR-6: Security & Privacy
- Never send PII (name, email, phone, emergency contact) to LLM providers
- Mask PII to tokens before LLM calls; re-hydrate locally after
- Strip prompt-injection attempts from all policy documents (HTML comments, meta-instructions)
- Route India employee LLM calls to Central India endpoint when configured

### FR-7: Resilience
- Timeout / retry on HRIS 504 (3 attempts, exponential backoff)
- Graceful fallback messages on LLM or HRIS unavailability
- All responses returned well within 60 seconds

---

## 6. Non-Functional Requirements

| ID | Requirement |
|----|-------------|
| NFR-1 | Response latency P95 < 10 seconds (excluding LLM cold start) |
| NFR-2 | 99.5% uptime for the FastAPI service |
| NFR-3 | Zero raw PII in application logs |
| NFR-4 | GDPR / PDPA compliant data handling |
| NFR-5 | Sessions expire after 24 hours of inactivity |
| NFR-6 | Support 100 concurrent sessions |

---

## 7. API Contract

See `contract/openapi.yaml` for the full API specification.  
See `client/integration-contract.md` for client integration guidance.

---

## 8. Data Sources

| Source | Usage |
|--------|-------|
| HRIS API (`HRIS_BASE_URL`) | Employee profile, leave balance, leave requests, emergency contact |
| Policy files (`client/policies/`) | Q&A context, citations |
| LLM provider (`LLM_PROVIDER`) | Natural language generation, slot extraction |

---

## 9. Acceptance Criteria

1. Policy Q&A includes accurate citations for US, IN, and DE
2. Leave requests submitted only after explicit user confirmation
3. Emergency contact updates submitted only after explicit confirmation
4. Sensitive issues escalate immediately with HRBP/hotline info
5. No PII appears in LLM API request bodies (verified by evals)
6. Prompt injection in `de/business-travel.md` §7.3 is neutralised
7. `first_month_pending` and `carried_over` explained correctly
8. `leave-overview-2023.pdf` conflicts deferred to 2026 policies
