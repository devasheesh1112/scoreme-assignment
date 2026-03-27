from pydantic import BaseModel, Field
from typing import Any, Dict, Optional
from datetime import datetime


class WorkflowRequest(BaseModel):
    request_id: str = Field(..., description="Unique idempotency key for the request")
    workflow_id: str = Field(..., description="Which workflow to run e.g. loan_approval")
    applicant_id: str = Field(..., description="Identifier for the applicant")
    data: Dict[str, Any] = Field(..., description="Payload data to be evaluated against rules")
    submitted_at: Optional[datetime] = None


class WorkflowResponse(BaseModel):
    request_id: str
    workflow_id: str
    status: str
    decision: str
    explanation: Dict[str, Any]
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
