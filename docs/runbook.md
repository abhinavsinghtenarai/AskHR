# Ask HR — Operations Runbook
**Version:** 1.0  
**Date:** 2026-12-01

---

## 1. Quick Start

### Prerequisites
- Docker & Docker Compose
- API keys for your LLM provider (OpenAI or Anthropic)
- HRIS API key

### Steps

```bash
# 1. Clone the repository and navigate to the project root
cd ask-hr

# 2. Copy and configure environment variables
cp .env.example .env
# Edit .env with your API keys

# 3. Generate required artifacts (PDF policy file)
python3 scripts/generate_artifacts.py

# 4. Start services
docker-compose up --build

# 5. Test health
curl http://localhost:8000/health
# Expected: {"status": "ok", "version": "1.0.0"}
```

---

## 2. Environment Variables Reference

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `HRIS_BASE_URL` | Yes | Base URL of the HRIS API | `http://mock-hris:8080` |
| `HRIS_API_KEY` | Yes | API key for HRIS authentication | `secret-key` |
| `LLM_PROVIDER` | Yes | `openai` or `anthropic` | `openai` |
| `LLM_MODEL` | Yes | Model identifier | `gpt-4o` |
| `LLM_BASE_URL` | Yes | LLM API base URL | `https://api.openai.com/v1` |
| `LLM_API_KEY` | Yes | LLM API key | `sk-...` |
| `LLM_CIN_BASE_URL` | No | Central India LLM endpoint | `https://corvane-aoai.openai.azure.com/openai/deployments/gpt4o/` |
| `LLM_CIN_API_KEY` | No | Central India API key | `...` |
| `EMBEDDING_MODEL` | No | Embedding model (future use) | `text-embedding-3-small` |
| `EMBEDDING_BASE_URL` | No | Embedding API base URL | `https://api.openai.com/v1` |
| `EMBEDDING_API_KEY` | No | Embedding API key | `sk-...` |

---

## 3. Running Locally (without Docker)

```bash
# Install dependencies
pip install -r requirements.txt

# Generate PDF artifacts
python3 scripts/generate_artifacts.py

# Start mock HRIS (terminal 1)
uvicorn mock_hris.server:app --host 0.0.0.0 --port 8080

# Start Ask HR (terminal 2)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 4. API Usage Examples

### Health check
```bash
curl http://localhost:8000/health
```

### Policy Q&A
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "sess-001",
    "employee_id": "EMP001",
    "message": "How many days of annual leave am I entitled to?"
  }'
```

### Leave balance
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "sess-002",
    "employee_id": "EMP001",
    "message": "What is my leave balance?"
  }'
```

### Leave request (multi-turn)
```bash
# Turn 1
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "sess-003", "employee_id": "EMP001", "message": "I want annual leave from 2026-12-20 to 2026-12-25"}'

# Turn 2 (confirm)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "sess-003", "employee_id": "EMP001", "message": "yes"}'
```

### Sensitive escalation
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "sess-004", "employee_id": "EMP001", "message": "My manager is harassing me"}'
```

---

## 5. Switching LLM Providers

### OpenAI
```env
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-...
```

### Anthropic
```env
LLM_PROVIDER=anthropic
LLM_MODEL=claude-3-5-sonnet-20241022
LLM_BASE_URL=https://api.anthropic.com/v1
LLM_API_KEY=sk-ant-...
```

### Azure OpenAI
```env
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
LLM_BASE_URL=https://<your-resource>.openai.azure.com/openai/deployments/<deployment>
LLM_API_KEY=<azure-key>
```

---

## 6. Running Evaluations

```bash
# Run all evals (requires running server and mock HRIS)
python3 evals/runner.py --base-url http://localhost:8000

# Run specific eval suite
python3 evals/runner.py --suite us_policy --base-url http://localhost:8000

# Run PII redaction evals (uses mock LLM interceptor)
python3 evals/runner.py --suite pii_redaction --mock-llm
```

---

## 7. Troubleshooting

### "Employee not found" error
- Verify `HRIS_BASE_URL` points to the running HRIS service
- Check `HRIS_API_KEY` is set correctly
- For the mock server, verify `employees.json` contains the employee ID

### LLM timeout
- Check `LLM_BASE_URL` is correct and reachable
- Verify `LLM_API_KEY` is valid
- Check if the model name is correct for your provider
- For India employees: check `LLM_CIN_BASE_URL` and `LLM_CIN_API_KEY`

### Policy documents not loading
- Run `python3 scripts/generate_artifacts.py` to create the PDF
- Verify `client/policies/` directory structure matches expectations
- Check application startup logs for load errors

### Session expired
- Sessions expire after 24 hours of inactivity
- Start a new conversation with a fresh `session_id`

---

## 8. Updating Policies

1. Edit or add files in `client/policies/<country>/` or `client/policies/global/`
2. Supported formats: `.md` (Markdown), `.pdf`
3. Restart the application to reload policies:
   ```bash
   docker-compose restart app
   ```
4. Verify new policy appears in startup logs: `Loaded N policy documents`

---

## 9. Monitoring

### Key log messages

| Message | Meaning |
|---------|---------|
| `Loaded N policy documents` | Startup — policies loaded successfully |
| `Escalation triggered for session ...` | Sensitive issue detected |
| `HRIS 504 on GET ..., retry N` | HRIS timeout — retrying |
| `OpenAI 504, retry N` | LLM timeout — retrying |
| `LLM call failed: ...` | LLM unavailable — fallback returned to user |

### Alerting recommendations
- Alert on P95 response time > 15 seconds
- Alert on error rate > 5% (HTTP 5xx)
- Alert on escalation rate spikes (may indicate real incidents)
- Never log employee PII — verify log sanitisation periodically
