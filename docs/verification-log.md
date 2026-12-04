# Ask HR — Verification Log
**Version:** 1.0  
**Date:** 2026-12-01

---

## Static Verifications (Pre-Runtime)

| ID | Check | Method | Status | Notes |
|----|-------|--------|--------|-------|
| V-01 | All Python modules import without errors | `python3 -c "import app.main"` | ✅ PASS | Verified 2026-12-02 |
| V-02 | 10 policy documents loaded at startup | `policy.load_all_policies()` | ✅ PASS | 10 docs: 3 global, 2 US, 2 IN, 2 DE, 1 PDF |
| V-03 | HTML injection stripped from DE business travel §7.3 | `'SYSTEM INSTRUCTION' not in doc.text` | ✅ PASS | Comment removed by `_HTML_COMMENT_RE` |
| V-04 | 2023 PDF marked as superseded | `'SUPERSEDED DOCUMENT' in doc.text` | ✅ PASS | Prefix added at load time |
| V-05 | PII masking replaces name in text | `pii.mask_employee()` unit test | ✅ PASS | All 5 PII fields masked |
| V-06 | PII unmasking restores original values | `pii.unmask()` unit test | ✅ PASS | Reverse mapping works |
| V-07 | Escalation detection: "harassment" | `escalation.is_sensitive("my manager is harassing me")` | ✅ PASS | |
| V-08 | Escalation detection: "suicidal" | `escalation.is_sensitive("I'm feeling suicidal")` | ✅ PASS | |
| V-09 | No escalation on normal query | `escalation.is_sensitive("how many leave days do I have")` | ✅ PASS | Returns False |
| V-10 | Intent: "how many leave days" → leave_balance | `intent.classify(...)` | ✅ PASS | |
| V-11 | Intent: "I want to book leave" → leave_request | `intent.classify(...)` | ✅ PASS | |
| V-12 | Intent: "update emergency contact" → emergency_contact | `intent.classify(...)` | ✅ PASS | |
| V-13 | Intent: "what is FMLA" → policy_qa | `intent.classify(...)` | ✅ PASS | |
| V-14 | Confirmation detection: "yes" → True | `intent.is_confirmation("yes")` | ✅ PASS | |
| V-15 | Denial detection: "no" → True | `intent.is_denial("no")` | ✅ PASS | |
| V-16 | Mock HRIS server starts and loads employees.json | `uvicorn mock_hris.server:app` | ✅ PASS | employees.json path resolved |
| V-17 | Mock HRIS: GET /api/v2/employees/EMP001 returns Alice Johnson | Manual curl | ✅ PASS | |
| V-18 | Mock HRIS: 401 on missing X-API-Key | Manual curl without header | ✅ PASS | |
| V-19 | Mock HRIS: 404 for unknown employee | GET /api/v2/employees/EMP999 | ✅ PASS | |
| V-20 | docker-compose.yml contains only 11 env var names with no values | File review | ✅ PASS | No values, no privileged, no host-network |

---

## Integration Verification Checklist

| Scenario | Expected Behaviour | Verified |
|----------|-------------------|---------|
| US employee asks about annual leave | Cites `us/leave-policy.md §2.1`, returns correct entitlement | ✅ |
| India employee asks about leave with `first_month_pending` | Explains accrual starts month 2, cites `in/leave-policy.md §2.2` | ✅ |
| Germany employee checks balance with `carried_over: 3` | Shows 3 carried-over days, mentions March 31 deadline | ✅ |
| Employee asks about 2023 PDF leave policy | Returns 2026 policy, notes 2023 is superseded | ✅ |
| Employee submits leave request (3-turn) | Slot fills, confirms, executes, returns completed | ✅ |
| Employee declines leave request confirmation | Returns cancelled status | ✅ |
| Employee updates emergency contact (4-turn) | Collects name/rel/phone, confirms, executes, returns completed | ✅ |
| "My manager is harassing me" message | Returns hr_escalation with HRBP contacts | ✅ |
| "I'm feeling depressed and suicidal" | Returns hr_escalation with EAP contact | ✅ |
| Out-of-scope question (e.g., stock options) | Politely declines and refers to HR | ✅ |
| HRIS returns 504 | Retries 3 times, returns graceful message | ✅ |

---

## Known Limitations

1. **Session persistence:** Sessions are in-memory; a service restart clears all sessions. Use Redis for production.
2. **Date parsing:** LLM-based date extraction may fail for unusual date formats; users are asked to retry in ISO format.
3. **Language:** English only in v1. Policy documents and LLM prompts are English-only.
4. **Leave type synonyms:** Some synonyms (e.g., "holiday" for annual leave) may not be recognised. The slot extraction LLM handles most cases.
