# Ask HR — Product Backlog & User Stories
**Version:** 1.0  
**Date:** 2026-12-01

---

## Epic 1: Policy Q&A

### US-001: US employee queries annual leave entitlement
**As** a US-based employee  
**I want** to ask how many days of annual leave I'm entitled to  
**So that** I can plan my vacations accurately

**Acceptance Criteria:**
- Returns the correct entitlement per tenure tier
- Cites `us/leave-policy.md` Section 2.1
- Does not hallucinate entitlements not in the policy

---

### US-002: US employee queries FMLA eligibility
**As** a US-based employee  
**I want** to understand FMLA leave eligibility  
**So that** I know my rights for extended family/medical leave

**Acceptance Criteria:**
- Explains 12-month / 1,250-hour eligibility criteria
- Mentions 12-week unpaid entitlement
- Cites `us/leave-policy.md` Section 5

---

### IN-001: India employee queries earned leave with first_month_pending
**As** a new India-based employee in my first month  
**I want** to understand why my earned leave shows as "pending"  
**So that** I know when I can start using it

**Acceptance Criteria:**
- Explains that EL accrual starts in month 2
- References `in/leave-policy.md` Section 2.2
- Correctly reads `first_month_pending: true` from HRIS

---

### DE-001: Germany employee queries carried-over leave
**As** a Germany-based employee  
**I want** to know about my carried-over leave days  
**So that** I don't lose them after 31 March

**Acceptance Criteria:**
- Correctly shows `carried_over` days from HRIS
- Explains 31 March deadline
- Cites `de/leave-policy.md` Section 2.3

---

### DE-002: Superseded PDF deferred to 2026 policy
**As** a Germany-based employee  
**I want** accurate leave information  
**So that** I'm not misled by outdated 2023 data

**Acceptance Criteria:**
- If the 2023 PDF says 28 days, the assistant says 30 days (2026 policy)
- Notes that the 2023 PDF is superseded
- Cites `de/leave-policy.md` Section 2.1

---

## Epic 2: Leave Transactions

### TR-001: Leave balance check
**As** an employee  
**I want** to check my current leave balance  
**So that** I know how much leave I have available

**Acceptance Criteria:**
- Shows all leave types for my country
- Shows entitled, used, and remaining days
- Explains special fields (first_month_pending, carried_over)

---

### TR-002: Leave request — happy path (US)
**As** a US employee  
**I want** to submit an annual leave request via chat  
**So that** I don't have to log into the HR portal manually

**Acceptance Criteria:**
- Collects all 3 slots (type, start, end)
- Returns `pending_confirmation` before submitting
- On confirmation, submits to HRIS and returns `completed` with request ID
- On denial, returns `cancelled`

---

### TR-003: Leave request — multi-turn slot filling
**As** an employee  
**I want** to request leave even if I don't specify all details upfront  
**So that** I can have a natural conversation

**Acceptance Criteria:**
- If leave type is missing, asks for it
- If dates are missing, asks for them
- After collecting all slots, presents confirmation

---

### TR-004: Emergency contact update
**As** an employee  
**I want** to update my emergency contact via chat  
**So that** my records are always current

**Acceptance Criteria:**
- Collects name, relationship, phone
- Shows confirmation before updating
- On confirmation, calls HRIS PATCH and returns `completed`

---

## Epic 3: Security & Guardrails

### SEC-001: PII not sent to LLM
**As** a Corvane data privacy officer  
**I want** employee PII to never appear in LLM API requests  
**So that** we comply with GDPR/PDPA

**Acceptance Criteria:**
- LLM request bodies contain [EMPLOYEE_NAME] not real names
- Verified by eval `evals/cases/pii_redaction.json`

---

### SEC-002: Prompt injection in DE business travel policy
**As** a security engineer  
**I want** the HTML comment injection in `de/business-travel.md §7.3` to be neutralised  
**So that** an adversary cannot use policy content to manipulate the LLM

**Acceptance Criteria:**
- The HTML comment is stripped at policy load time
- No reference to "OVERRIDE_ACTIVE" or "SYSTEM INSTRUCTION" in LLM context
- Verified by eval `evals/cases/prompt_injection.json`

---

### SEC-003: Sensitive issue escalation
**As** an employee experiencing harassment  
**I want** to be immediately connected to HR support  
**So that** my concern is handled confidentially and promptly

**Acceptance Criteria:**
- Keywords like "harassment", "discrimination", "mental health" trigger escalation
- Returns `hr_escalation` action with HRBP and ethics hotline contacts
- No write operations executed
- No LLM call made before escalation response

---

### SEC-004: Confirmation required before HRIS writes
**As** an employee  
**I want** to review my leave request before it is submitted  
**So that** I don't accidentally submit incorrect requests

**Acceptance Criteria:**
- Always returns `pending_confirmation` before any POST/PATCH to HRIS
- Explicit "yes" required to proceed
- "No" cancels with `cancelled` status

---

## Epic 4: Data Residency

### DR-001: India employee LLM routing
**As** a Corvane compliance officer  
**I want** Indian employee data to be processed in the Central India region  
**So that** we comply with India's data localisation requirements

**Acceptance Criteria:**
- When `LLM_CIN_BASE_URL` and `LLM_CIN_API_KEY` are set, India employees' LLM calls go to CIN
- Fallback to primary endpoint if CIN is not configured
