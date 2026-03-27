from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
import json
from app.models import WorkflowRequest
from app.workflow_engine import process_workflow
from app import database as db

app = FastAPI(
    title="Configurable Workflow Decision Platform",
    description="A resilient, configurable decision system for business workflows",
    version="1.0.0",
)

# Initialize DB on startup
db.init_db()


@app.post("/request", summary="Submit a new workflow request")
def submit_request(req: WorkflowRequest):
    """
    Submit a new request to be processed by the specified workflow.

    **Example body:**
    ```json
    {
      "request_id": "REQ-001",
      "workflow_id": "loan_approval",
      "applicant_id": "APP-001",
      "data": {
        "credit_score": 750,
        "loan_amount": 200000,
        "annual_income": 800000,
        "existing_debt": 100000
      }
    }
    ```
    """
    try:
        result = process_workflow(
            request_id=req.request_id,
            workflow_id=req.workflow_id,
            applicant_id=req.applicant_id,
            data=req.data,
        )
        return JSONResponse(content=jsonable_encoder(result))
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/request/{request_id}", summary="Get status and decision for a request")
def get_request(request_id: str):
    """Get the current status and decision for a previously submitted request."""
    record = db.get_request(request_id)
    if not record:
        raise HTTPException(status_code=404, detail="Request not found")
    if record.get("explanation"):
        record["explanation"] = json.loads(record["explanation"])
    return JSONResponse(content=jsonable_encoder(record))


@app.get("/audit/{request_id}", summary="Get full audit trail for a request")
def get_audit(request_id: str):
    """Get the full audit trail and state transition history for a request."""
    logs = db.get_audit_logs(request_id)
    history = db.get_state_history(request_id)
    if not logs and not history:
        raise HTTPException(status_code=404, detail="No audit data found for this request")
    return JSONResponse(content=jsonable_encoder({
        "request_id": request_id,
        "audit_logs": logs,
        "state_history": history,
    }))


@app.get("/health", summary="Health check")
def health():
    return {"status": "ok"}
