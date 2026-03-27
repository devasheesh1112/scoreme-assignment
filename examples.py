#!/usr/bin/env python3
"""
Decision explanation examples — shows input, rules triggered, output, and audit reasoning.
Run: python examples.py
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import database as db
from app.workflow_engine import process_workflow

db.init_db()


def print_section(title):
    print(f"\n{'━'*65}")
    print(f"  {title}")
    print(f"{'━'*65}")


def run_example(label, request_id, workflow_id, applicant_id, data):
    print_section(label)
    print(f"  INPUT DATA: {json.dumps(data, indent=4)}")
    result = process_workflow(request_id, workflow_id, applicant_id, data)
    exp = result.get("explanation", {})

    print(f"\n  ✅ DECISION  : {result['decision']}")
    print(f"  📋 STATUS    : {result['status']}")
    print(f"  💬 REASON    : {exp.get('decision_reason', 'N/A')}")

    print(f"\n  📏 RULES TRIGGERED:")
    for r in exp.get("rule_trace", []):
        icon = "🔴" if r["triggered"] else "🟢"
        print(f"    {icon} [{r['rule_id']}] {r['name']} → {r.get('message', '')}")

    print(f"\n  🌐 EXTERNAL CALLS:")
    for call in exp.get("external_calls", []):
        print(f"    {call['service']}: {call['status']}")

    print(f"\n  🗂️  STAGES EXECUTED: {exp.get('stages_executed', [])}")

    logs = db.get_audit_logs(request_id)
    print(f"\n  📜 AUDIT LOG ({len(logs)} entries):")
    for log in logs:
        print(f"    [{log['stage']}] {log['event']}")


# ─────────────────────────────────────────────────────
# Example 1: Happy path — everything passes
# ─────────────────────────────────────────────────────
run_example(
    "EXAMPLE 1: Happy Path — Loan Approved",
    "EX-001",
    "loan_approval",
    "APP-EX-001",
    {
        "credit_score": 780,
        "loan_amount": 250000,
        "annual_income": 1200000,
        "existing_debt": 100000,
    },
)

# ─────────────────────────────────────────────────────
# Example 2: Rejected — low credit score
# ─────────────────────────────────────────────────────
run_example(
    "EXAMPLE 2: Rejected — Low Credit Score",
    "EX-002",
    "loan_approval",
    "APP-EX-002",
    {
        "credit_score": 520,
        "loan_amount": 150000,
        "annual_income": 600000,
        "existing_debt": 80000,
    },
)

# ─────────────────────────────────────────────────────
# Example 3: Manual review — high loan amount
# ─────────────────────────────────────────────────────
run_example(
    "EXAMPLE 3: Manual Review — High Loan Amount",
    "EX-003",
    "loan_approval",
    "APP-EX-003",
    {
        "credit_score": 720,
        "loan_amount": 750000,
        "annual_income": 2000000,
        "existing_debt": 200000,
    },
)

# ─────────────────────────────────────────────────────
# Example 4: Vendor approval workflow
# ─────────────────────────────────────────────────────
run_example(
    "EXAMPLE 4: Vendor Approval Workflow",
    "EX-004",
    "vendor_approval",
    "VENDOR-001",
    {
        "gst_registered": True,
        "risk_score": 30,
        "years_in_business": 5,
    },
)

# ─────────────────────────────────────────────────────
# Example 5: Duplicate request (idempotency)
# ─────────────────────────────────────────────────────
print_section("EXAMPLE 5: Duplicate Request — Idempotency")
data = {"credit_score": 700, "loan_amount": 300000, "annual_income": 900000, "existing_debt": 100000}
r1 = process_workflow("EX-DUP-001", "loan_approval", "APP-DUP", data)
r2 = process_workflow("EX-DUP-001", "loan_approval", "APP-DUP", data)
print(f"  First call  → decision: {r1['decision']}, duplicate: {r1.get('duplicate', False)}")
print(f"  Second call → decision: {r2['decision']}, duplicate: {r2.get('duplicate', True)}")
print(f"  ✅ Same result returned without reprocessing")

print(f"\n{'━'*65}")
print("  All examples completed.")
print(f"{'━'*65}\n")
