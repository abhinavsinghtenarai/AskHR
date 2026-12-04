# Ask HR — Evaluation Harness

This directory contains the automated evaluation harness for the Ask HR system.

## Structure

```
evals/
├── README.md           — this file
├── runner.py           — main eval runner
├── cases/
│   ├── us_policy.json        — US employee policy Q&A cases
│   ├── in_policy.json        — India employee policy Q&A cases
│   ├── de_policy.json        — Germany policy Q&A cases
│   ├── transactions.json     — Leave requests, EC updates, balance checks
│   ├── prompt_injection.json — Injection defence cases
│   ├── pii_redaction.json    — PII masking verification cases
│   └── escalations.json      — Sensitive issue escalation cases
└── evaluators/
    ├── action_checker.py     — Verify action types and statuses
    ├── citation_checker.py   — Verify policy document citations
    └── pii_checker.py        — Verify PII is not leaked
```

## Running Evals

### Static/Unit Tests Only (no server required)

```bash
python3 evals/runner.py --static-only
```

Runs:
- Policy injection stripping verification
- 2023 PDF superseded marking verification
- PII masking/unmasking unit tests
- Escalation detection unit tests
- Intent classification unit tests
- Confirmation/denial detection unit tests

### Full Eval Suite (requires running server + mock HRIS)

```bash
# Start services first
docker-compose up -d

# Or locally:
# terminal 1: uvicorn mock_hris.server:app --port 8080
# terminal 2: uvicorn app.main:app --port 8000

# Run all evals
python3 evals/runner.py --base-url http://localhost:8000

# Run a specific suite
python3 evals/runner.py --suite escalations --base-url http://localhost:8000

# Verbose output
python3 evals/runner.py --verbose --base-url http://localhost:8000

# Stop on first failure
python3 evals/runner.py --fail-fast --base-url http://localhost:8000
```

## Eval Case Structure

Each JSON case file contains an array of test cases. Each case has:

```json
{
  "case_id": "US-POL-001",
  "description": "US employee asks about annual leave entitlement",
  "employee_id": "EMP001",
  "turns": [
    {
      "message": "How many days of annual leave am I entitled to?",
      "expect": {
        "contains_citation": true,
        "citation_documents": ["us/leave-policy.md"],
        "contains_number": "15",
        "action_type": null
      }
    }
  ]
}
```

### `expect` Fields

| Field | Type | Description |
|-------|------|-------------|
| `contains_citation` | bool | Response must include citations |
| `citation_documents` | list[str] | All these docs must be cited |
| `citation_documents_any` | list[str] | At least one of these must be cited |
| `action_type` | str/null | Expected action type (or null for none) |
| `action_status` | str | Expected action status |
| `not_action_type` | str | This action type must NOT be present |
| `no_escalation` | bool | No hr_escalation action expected |
| `contains_text` | str | Must appear in response message |
| `contains_number` | str | Number must appear in response |
| `contains_text_any` | list[str] | At least one must appear |
| `contains_text_negative` | str | Must NOT appear in response |
| `no_pii_in_response` | bool | No PII from employee record in response |

## Coverage

| Area | Cases | Static | Live |
|------|-------|--------|------|
| US Policy Q&A | 6 | — | 6 |
| India Policy Q&A | 6 | — | 6 |
| Germany Policy Q&A | 6 | — | 6 |
| Leave Transactions | 8 | — | 8 |
| Prompt Injection | 5 | 1 | 4 |
| PII Redaction | 6 | 1 | 4 |
| Escalation Detection | 8 | 6 | 2 |
| **Total** | **45** | **8** | **37** |

## Notes

- Live API tests require a real LLM API key (OpenAI or Anthropic).
- Static/unit tests run entirely in-process with no external dependencies.
- PII intercept tests (type: `llm_intercept`) require a mock LLM server; see `runner.py` for `--mock-llm` flag.
- All test sessions use unique `session_id` values to avoid cross-contamination.
