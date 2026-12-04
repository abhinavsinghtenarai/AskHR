"""Pydantic models matching the official Ask HR integration contract.

Contract source: contract/openapi.yaml
Response field is 'reply' (not 'message') per the official spec.
"""

from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    employee_id: str = Field(..., description="The employee's HRIS ID, supplied by the portal")
    session_id: str = Field(..., description="Conversation identifier, stable across turns")
    message: str = Field(..., min_length=1, description="The employee's message text")


class Action(BaseModel):
    type: str = Field(..., description="leave_request | emergency_contact_update | hr_escalation")
    status: str = Field(..., description="pending_confirmation | completed | failed | cancelled")


class ChatResponse(BaseModel):
    reply: str = Field(..., description="The text shown to the employee")
    actions: list[Action] = Field(default_factory=list, description="Actions taken or proposed; empty when none")
