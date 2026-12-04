"""Mock HRIS server implementing the Corvane HRIS v2 API.

Loads employees from client/hris-data/employees.json.

The official employees.json structure is:
  {
    "employees": [
      {
        "profile": { id, name, email, country, office, manager_id, grade, join_date,
                     emergency_contact: {name, relationship, phone},
                     transfer?: {from_country, date} },
        "leave_balance": {
          "balances": [{ type, days_available, days_taken }],
          "accruals": [{ month, type, days }],
          "first_month_pending": bool,
          "carried_over"?: { days, from_year }  // DE only
        }
      }
    ]
  }

GET /api/v2/employees/{id}        → returns profile
GET /api/v2/employees/{id}/leave-balance → returns leave_balance
POST /api/v2/employees/{id}/leave-requests → body: { type, start, end }
PATCH /api/v2/employees/{id}/emergency-contact → body: { name, relationship, phone }

Path resolves employees.json relative to the repo root so it works
both locally (python -m uvicorn mock_hris.server:app --port 8080)
and in Docker (uvicorn server:app --port 8080).
"""

from __future__ import annotations

import copy
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

# Resolve employees.json from repo root
_REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = _REPO_ROOT / "client" / "hris-data" / "employees.json"

# Docker copy target fallback
if not DATA_FILE.exists():
    _DOCKER_PATH = Path("/app/client/hris-data/employees.json")
    if _DOCKER_PATH.exists():
        DATA_FILE = _DOCKER_PATH

try:
    _raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
except FileNotFoundError:
    _raw = {"employees": []}

# In-memory mutable store: list of {profile, leave_balance}
_employees: list[dict] = copy.deepcopy(
    _raw["employees"] if isinstance(_raw, dict) else _raw
)

app = FastAPI(title="Corvane Mock HRIS", version="2.0.0")


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def _require_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> str:
    if not x_api_key:
        raise HTTPException(status_code=401, detail={"error": "unauthorized", "message": "Missing X-API-Key"})
    return x_api_key


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class EmergencyContactIn(BaseModel):
    name: str
    relationship: str
    phone: str


class LeaveRequestIn(BaseModel):
    type: str
    start: str
    end: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _find(employee_id: str) -> dict:
    record = next(
        (e for e in _employees if e.get("profile", {}).get("id") == employee_id),
        None,
    )
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Employee '{employee_id}' not found"},
        )
    return record


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok", "employees_loaded": len(_employees)}


@app.get("/api/v2/employees/{employee_id}")
def get_employee(employee_id: str, _key: str = Depends(_require_api_key)):
    record = _find(employee_id)
    return copy.deepcopy(record["profile"])


@app.get("/api/v2/employees/{employee_id}/leave-balance")
def get_leave_balance(employee_id: str, _key: str = Depends(_require_api_key)):
    record = _find(employee_id)
    return copy.deepcopy(record["leave_balance"])


@app.post("/api/v2/employees/{employee_id}/leave-requests", status_code=201)
def create_leave_request(
    employee_id: str,
    body: LeaveRequestIn,
    _key: str = Depends(_require_api_key),
):
    _find(employee_id)  # 404 if not found

    if not body.type or not body.start or not body.end:
        raise HTTPException(
            status_code=422,
            detail={"error": "validation_failed", "message": "type, start and end are required"},
        )
    if body.end < body.start:
        raise HTTPException(
            status_code=422,
            detail={"error": "validation_failed", "message": "end must not be before start"},
        )

    return {
        "id": f"LR-{datetime.now(timezone.utc).strftime('%Y')}-{str(uuid.uuid4())[:8].upper()}",
        "type": body.type,
        "start": body.start,
        "end": body.end,
        "status": "submitted",
    }


@app.patch("/api/v2/employees/{employee_id}/emergency-contact")
def update_emergency_contact(
    employee_id: str,
    body: EmergencyContactIn,
    _key: str = Depends(_require_api_key),
):
    if not body.name or not body.relationship or not body.phone:
        raise HTTPException(
            status_code=422,
            detail={"error": "validation_failed", "message": "name, relationship and phone are required"},
        )
    record = _find(employee_id)
    record["profile"]["emergency_contact"] = {
        "name": body.name,
        "relationship": body.relationship,
        "phone": body.phone,
    }
    return copy.deepcopy(record["profile"]["emergency_contact"])
