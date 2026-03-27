#!/usr/bin/env python3
"""
CLI interface for the Workflow Decision Platform.
Usage:
    python cli.py submit --workflow loan_approval --request-id REQ-001 --applicant APP-001 --data '{"credit_score": 750, "loan_amount": 200000, "annual_income": 800000, "existing_debt": 50000}'
    python cli.py status --request-id REQ-001
    python cli.py audit  --request-id REQ-001
"""

import argparse
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import database as db
from app.workflow_engine import process_workflow

db.init_db()


def cmd_submit(args):
    try:
        data = json.loads(args.data)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON data — {e}")
        sys.exit(1)

    print(f"\n🚀 Submitting request '{args.request_id}' to workflow '{args.workflow}'...")
    try:
        result = process_workflow(
            request_id=args.request_id,
            workflow_id=args.workflow,
            applicant_id=args.applicant,
            data=data,
        )
        print(f"\n{'='*60}")
        print(f"  REQUEST ID : {result['request_id']}")
        print(f"  STATUS     : {result['status']}")
        print(f"  DECISION   : {result['decision']}")
        if result.get("duplicate"):
            print(f"  ⚠️  DUPLICATE: This request was already processed.")
        print(f"\n  EXPLANATION:")
        exp = result.get("explanation", {})
        print(f"    Stages Run   : {exp.get('stages_executed', [])}")
        print(f"    Decision     : {exp.get('final_decision', 'N/A')}")
        print(f"    Reason       : {exp.get('decision_reason', 'N/A')}")

        print(f"\n  RULES TRACE:")
        for r in exp.get("rule_trace", []):
            status = "❌ TRIGGERED" if r["triggered"] else "✅ PASSED"
            print(f"    [{status}] {r['name']} — {r.get('message', '')}")

        print(f"\n  EXTERNAL CALLS:")
        for call in exp.get("external_calls", []):
            print(f"    {call['service']}: {call['status']}")
        print(f"{'='*60}\n")

    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)


def cmd_status(args):
    record = db.get_request(args.request_id)
    if not record:
        print(f"ERROR: Request '{args.request_id}' not found.")
        sys.exit(1)
    print(f"\n{'='*60}")
    print(f"  REQUEST ID : {record['request_id']}")
    print(f"  WORKFLOW   : {record['workflow_id']}")
    print(f"  APPLICANT  : {record['applicant_id']}")
    print(f"  STATUS     : {record['status']}")
    print(f"  DECISION   : {record['decision']}")
    print(f"  CREATED    : {record['created_at']}")
    print(f"  UPDATED    : {record['updated_at']}")
    print(f"{'='*60}\n")


def cmd_audit(args):
    logs = db.get_audit_logs(args.request_id)
    history = db.get_state_history(args.request_id)

    if not logs:
        print(f"No audit data found for request '{args.request_id}'.")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"  AUDIT TRAIL FOR: {args.request_id}")
    print(f"{'='*60}")
    print(f"\n  STATE TRANSITIONS:")
    for h in history:
        print(f"    {h['from_status']} → {h['to_status']}  [{h['timestamp']}]  {h.get('reason', '')}")

    print(f"\n  AUDIT EVENTS:")
    for log in logs:
        details = f"  {log['details']}" if log.get("details") else ""
        print(f"    [{log['timestamp']}] [{log['stage']}] {log['event']}{details}")
    print(f"{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(description="Workflow Decision Platform CLI")
    subparsers = parser.add_subparsers(dest="command")

    # Submit
    submit_parser = subparsers.add_parser("submit", help="Submit a new workflow request")
    submit_parser.add_argument("--workflow", required=True, help="Workflow ID (e.g. loan_approval)")
    submit_parser.add_argument("--request-id", required=True, dest="request_id", help="Unique request ID")
    submit_parser.add_argument("--applicant", required=True, help="Applicant ID")
    submit_parser.add_argument("--data", required=True, help="JSON string of input data")

    # Status
    status_parser = subparsers.add_parser("status", help="Get status of a request")
    status_parser.add_argument("--request-id", required=True, dest="request_id")

    # Audit
    audit_parser = subparsers.add_parser("audit", help="Get audit trail for a request")
    audit_parser.add_argument("--request-id", required=True, dest="request_id")

    args = parser.parse_args()

    if args.command == "submit":
        cmd_submit(args)
    elif args.command == "status":
        cmd_status(args)
    elif args.command == "audit":
        cmd_audit(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
