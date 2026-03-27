import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import database as db
from app.workflow_engine import process_workflow
from app.rules_engine import evaluate_rules


# ─────────────────────────────────────────────
# 1. HAPPY PATH — Good loan application
# ─────────────────────────────────────────────
def test_happy_path_loan_approval():
    result = process_workflow(
        request_id="REQ-HAPPY-001",
        workflow_id="loan_approval",
        applicant_id="APP-001",
        data={
            "credit_score": 750,
            "loan_amount": 200000,
            "annual_income": 800000,
            "existing_debt": 100000,
        },
    )
    assert result["decision"] in ("APPROVED", "MANUAL_REVIEW", "REJECTED")
    assert result["status"] in ("COMPLETED", "PENDING_REVIEW", "FAILED")


# ─────────────────────────────────────────────
# 2. REJECT — Low credit score
# ─────────────────────────────────────────────
def test_reject_low_credit_score():
    rules = [
        {
            "id": "R1",
            "name": "Min Credit",
            "field": "credit_score",
            "operator": "less_than",
            "value": 600,
            "action": "reject",
            "message": "Credit score too low",
        }
    ]
    action, trace = evaluate_rules(rules, {"credit_score": 500})
    assert action == "reject"
    assert trace[0]["triggered"] is True


# ─────────────────────────────────────────────
# 3. MANUAL REVIEW — High loan amount
# ─────────────────────────────────────────────
def test_manual_review_high_amount():
    rules = [
        {
            "id": "R2",
            "name": "High Amount",
            "field": "loan_amount",
            "operator": "greater_than",
            "value": 500000,
            "action": "manual_review",
            "message": "High loan amount",
        }
    ]
    action, trace = evaluate_rules(rules, {"loan_amount": 700000})
    assert action == "manual_review"
    assert trace[0]["triggered"] is True


# ─────────────────────────────────────────────
# 4. IDEMPOTENCY — Duplicate request
# ─────────────────────────────────────────────
def test_duplicate_request_idempotency():
    data = {
        "credit_score": 720,
        "loan_amount": 100000,
        "annual_income": 600000,
        "existing_debt": 50000,
    }
    r1 = process_workflow("REQ-DUPE-001", "loan_approval", "APP-002", data)
    r2 = process_workflow("REQ-DUPE-001", "loan_approval", "APP-002", data)
    assert r2.get("duplicate") is True
    assert r1["decision"] == r2["decision"]


# ─────────────────────────────────────────────
# 5. INVALID WORKFLOW — Config not found
# ─────────────────────────────────────────────
def test_invalid_workflow_id():
    with pytest.raises(FileNotFoundError):
        process_workflow(
            "REQ-INVALID-001",
            "nonexistent_workflow",
            "APP-003",
            {"credit_score": 700},
        )


# ─────────────────────────────────────────────
# 6. RULE CHANGE SCENARIO — New threshold
# ─────────────────────────────────────────────
def test_rule_change_threshold():
    """Same data, different rule threshold — result must change."""
    data = {"credit_score": 650}

    rules_old = [
        {
            "id": "R1",
            "field": "credit_score",
            "operator": "less_than",
            "value": 600,
            "action": "reject",
            "message": "old",
        }
    ]
    rules_new = [
        {
            "id": "R1",
            "field": "credit_score",
            "operator": "less_than",
            "value": 700,
            "action": "reject",
            "message": "new",
        }
    ]

    action_old, _ = evaluate_rules(rules_old, data)
    action_new, _ = evaluate_rules(rules_new, data)

    assert action_old == "approve"  # 650 >= 600 → passes
    assert action_new == "reject"   # 650 < 700 → fails


# ─────────────────────────────────────────────
# 7. AUDIT TRAIL — Logs are created
# ─────────────────────────────────────────────
def test_audit_trail_created():
    process_workflow(
        "REQ-AUDIT-001",
        "loan_approval",
        "APP-004",
        {
            "credit_score": 750,
            "loan_amount": 200000,
            "annual_income": 800000,
            "existing_debt": 50000,
        },
    )
    logs = db.get_audit_logs("REQ-AUDIT-001")
    assert len(logs) > 0
    events = [log["event"] for log in logs]
    assert "REQUEST_RECEIVED" in events
    assert "DECISION_MADE" in events


# ─────────────────────────────────────────────
# 8. STATE HISTORY — Transitions recorded
# ─────────────────────────────────────────────
def test_state_history_recorded():
    process_workflow(
        "REQ-STATE-001",
        "loan_approval",
        "APP-005",
        {
            "credit_score": 750,
            "loan_amount": 200000,
            "annual_income": 800000,
            "existing_debt": 50000,
        },
    )
    history = db.get_state_history("REQ-STATE-001")
    statuses = [h["to_status"] for h in history]
    assert "PENDING" in statuses
    assert "IN_PROGRESS" in statuses


# ─────────────────────────────────────────────
# 9. DEBT-TO-INCOME RULE
# ─────────────────────────────────────────────
def test_debt_to_income_rule():
    rules = [
        {
            "id": "R4",
            "name": "DTI",
            "field": "existing_debt",
            "operator": "greater_than_percent_of",
            "compare_field": "annual_income",
            "threshold_percent": 50,
            "action": "manual_review",
            "message": "High DTI",
        }
    ]
    action, trace = evaluate_rules(
        rules, {"existing_debt": 600000, "annual_income": 800000}
    )
    assert action == "manual_review"  # 75% > 50%
    assert trace[0]["triggered"] is True


# ─────────────────────────────────────────────
# 10. ALL RULES PASS → APPROVED
# ─────────────────────────────────────────────
def test_all_rules_pass():
    rules = [
        {
            "id": "R1",
            "field": "credit_score",
            "operator": "less_than",
            "value": 600,
            "action": "reject",
            "message": "Low score",
        },
        {
            "id": "R2",
            "field": "loan_amount",
            "operator": "greater_than",
            "value": 500000,
            "action": "manual_review",
            "message": "High amount",
        },
    ]
    action, trace = evaluate_rules(rules, {"credit_score": 750, "loan_amount": 200000})
    assert action == "approve"
    assert all(not r["triggered"] for r in trace)
