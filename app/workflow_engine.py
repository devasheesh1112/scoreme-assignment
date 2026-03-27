import logging
import json
from datetime import datetime
from app.config_loader import load_workflow_config
from app.rules_engine import evaluate_rules
from app.external_service import call_with_retry
from app import database as db

logger = logging.getLogger(__name__)

# Required fields per workflow — driven by config ideally, hardcoded here for clarity
WORKFLOW_REQUIRED_FIELDS = {
    "loan_approval": ["credit_score", "loan_amount", "annual_income", "existing_debt"],
    "vendor_approval": ["gst_registered", "risk_score", "years_in_business"],
}


def process_workflow(request_id: str, workflow_id: str, applicant_id: str, data: dict) -> dict:
    """
    Core workflow engine. Processes a request through all configured stages.
    Returns the final decision with full explanation.
    """

    # --- Idempotency Check ---
    if db.request_exists(request_id):
        logger.info(f"[{request_id}] Duplicate request detected. Returning existing record.")
        existing = db.get_request(request_id)
        return {
            "request_id": request_id,
            "status": existing["status"],
            "decision": existing["decision"],
            "explanation": json.loads(existing["explanation"]) if existing["explanation"] else {},
            "duplicate": True,
        }

    # --- Create Record ---
    db.create_request(request_id, workflow_id, applicant_id, data)
    db.add_state_history(request_id, None, "PENDING", "Request received")
    db.add_audit_log(request_id, "intake", "REQUEST_RECEIVED", {"applicant_id": applicant_id, "workflow_id": workflow_id})

    # --- Load Config ---
    try:
        config = load_workflow_config(workflow_id)
    except FileNotFoundError as e:
        db.update_request(request_id, "FAILED", "error", {"error": str(e)})
        db.add_audit_log(request_id, "config", "CONFIG_LOAD_FAILED", {"error": str(e)})
        raise

    db.add_audit_log(request_id, "config", "CONFIG_LOADED", {"stages": config.get("stages", [])})
    db.update_request(request_id, "IN_PROGRESS")
    db.add_state_history(request_id, "PENDING", "IN_PROGRESS", "Workflow started")

    explanation = {
        "workflow_id": workflow_id,
        "stages_executed": [],
        "rule_trace": [],
        "external_calls": [],
        "final_decision": None,
        "decision_reason": None,
    }

    enriched_data = dict(data)
    final_status = "COMPLETED"
    final_decision = "APPROVED"

    # --- Stage Execution ---
    for stage in config.get("stages", []):

        db.add_audit_log(request_id, stage, "STAGE_STARTED", None)
        explanation["stages_executed"].append(stage)

        if stage == "validate_input":
            try:
                _stage_validate(request_id, workflow_id, data)
            except ValueError as e:
                db.update_request(request_id, "FAILED", "error", {"error": str(e)})
                db.add_state_history(request_id, "IN_PROGRESS", "FAILED", str(e))
                return _build_response(request_id, "FAILED", "REJECTED", explanation, error=str(e))

        elif stage in ("external_credit_check", "external_compliance_check"):
            deps = config.get("external_dependencies", [])
            for dep in deps:
                retry_cfg = {**dep, **config.get("retry", {})}
                try:
                    result = call_with_retry(retry_cfg, enriched_data)
                    enriched_data.update(result.get("enriched", {}))
                    explanation["external_calls"].append({"service": dep["name"], "status": "success", "result": result})
                    db.add_audit_log(request_id, stage, "EXTERNAL_CALL_SUCCESS", result)
                except ConnectionError as e:
                    explanation["external_calls"].append({"service": dep["name"], "status": "failed", "error": str(e)})
                    db.add_audit_log(request_id, stage, "EXTERNAL_CALL_FAILED", {"error": str(e)})
                    db.update_request(request_id, "FAILED", "error", {"error": f"External dependency failed: {str(e)}"})
                    db.add_state_history(request_id, "IN_PROGRESS", "FAILED", str(e))
                    return _build_response(request_id, "FAILED", "error", explanation, error=str(e))

        elif stage == "evaluate_rules":
            rules = config.get("rules", [])
            action, rule_trace = evaluate_rules(rules, enriched_data)
            explanation["rule_trace"] = rule_trace
            db.add_audit_log(request_id, stage, "RULES_EVALUATED", {"action": action, "rule_trace": rule_trace})

        elif stage == "make_decision":
            action = _get_action_from_trace(explanation["rule_trace"])
            decision_map = {
                "approve": "APPROVED",
                "reject": "REJECTED",
                "manual_review": "MANUAL_REVIEW",
            }
            final_decision = decision_map.get(action, "APPROVED")
            explanation["final_decision"] = final_decision
            explanation["decision_reason"] = _build_decision_reason(explanation["rule_trace"])

            status_map = {
                "APPROVED": "COMPLETED",
                "REJECTED": "COMPLETED",
                "MANUAL_REVIEW": "PENDING_REVIEW",
            }
            final_status = status_map.get(final_decision, "COMPLETED")

            db.update_request(request_id, final_status, final_decision, explanation)
            db.add_state_history(request_id, "IN_PROGRESS", final_status, final_decision)
            db.add_audit_log(request_id, stage, "DECISION_MADE", {"decision": final_decision, "status": final_status})

        db.add_audit_log(request_id, stage, "STAGE_COMPLETED", None)

    return _build_response(request_id, final_status, final_decision, explanation)


def _stage_validate(request_id, workflow_id, data):
    """
    Validates that all required fields for the given workflow are present in data.
    Required fields are defined per workflow — not inside the payload.
    """
    required_fields = WORKFLOW_REQUIRED_FIELDS.get(workflow_id, [])
    missing = [f for f in required_fields if f not in data]
    if missing:
        db.add_audit_log(request_id, "validate_input", "VALIDATION_FAILED", {"missing": missing})
        raise ValueError(f"Missing required fields for '{workflow_id}': {missing}")
    db.add_audit_log(request_id, "validate_input", "VALIDATION_PASSED", {"fields_checked": required_fields})


def _get_action_from_trace(rule_trace):
    priority = {"reject": 3, "manual_review": 2, "approve": 1}
    action = "approve"
    for r in rule_trace:
        if r.get("triggered"):
            a = r.get("action_if_triggered", "approve")
            if priority.get(a, 0) > priority.get(action, 0):
                action = a
    return action


def _build_decision_reason(rule_trace):
    triggered = [r for r in rule_trace if r.get("triggered")]
    if not triggered:
        return "All rules passed. Request approved."
    return "; ".join([r.get("message", r["rule_id"]) for r in triggered])


def _build_response(request_id, status, decision, explanation, error=None):
    record = db.get_request(request_id)
    return {
        "request_id": request_id,
        "status": status,
        "decision": decision,
        "explanation": explanation,
        "created_at": record["created_at"] if record else None,
        "updated_at": record["updated_at"] if record else None,
        "error": error,
    }
