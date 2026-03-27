# Configurable Workflow Decision Platform

A resilient, rule-driven decision engine for business workflows — configurable without code changes.

---

## Features

- ✅ Config-driven workflows and rules (YAML)
- ✅ Idempotency (duplicate requests return cached result)
- ✅ Full audit trail and state history
- ✅ External dependency simulation with retry + backoff
- ✅ Explainable decisions with rule trace
- ✅ REST API + CLI interface
- ✅ Multiple workflow support (loan, vendor, etc.)

---

## Project Structure

```
workflow_platform/
├── app/
│   ├── main.py              # FastAPI REST API
│   ├── models.py            # Pydantic request/response models
│   ├── workflow_engine.py   # Core orchestrator
│   ├── rules_engine.py      # Rule evaluator
│   ├── external_service.py  # Simulated external dependency + retry
│   ├── config_loader.py     # YAML config loader
│   └── database.py          # SQLite persistence + audit logging
├── configs/
│   ├── loan_approval.yaml   # Loan workflow config
│   └── vendor_approval.yaml # Vendor workflow config
├── tests/
│   └── test_workflow.py     # 10 test cases
├── cli.py                   # CLI interface
├── examples.py              # Decision explanation examples
├── requirements.txt
├── ARCHITECTURE.md
└── README.md
```

---

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the API server
uvicorn app.main:app --reload

# 3. Visit API docs
http://localhost:8000/docs
```

---

## REST API Usage

### Submit a request
```bash
curl -X POST http://localhost:8000/request \
  -H "Content-Type: application/json" \
  -d '{
    "request_id": "REQ-001",
    "workflow_id": "loan_approval",
    "applicant_id": "APP-001",
    "data": {
      "credit_score": 750,
      "loan_amount": 200000,
      "annual_income": 800000,
      "existing_debt": 100000
    }
  }'
```

### Get request status
```bash
curl http://localhost:8000/request/REQ-001
```

### Get audit trail
```bash
curl http://localhost:8000/audit/REQ-001
```

---

## CLI Usage

```bash
# Submit a loan application
python cli.py submit \
  --workflow loan_approval \
  --request-id REQ-CLI-001 \
  --applicant APP-001 \
  --data '{"credit_score": 750, "loan_amount": 200000, "annual_income": 800000, "existing_debt": 100000}'

# Check status
python cli.py status --request-id REQ-CLI-001

# View audit trail
python cli.py audit --request-id REQ-CLI-001
```

---

## Run Tests

```bash
pytest tests/ -v
```

---

## Run Decision Examples

```bash
python examples.py
```

---

## Adding a New Workflow

Just create a new YAML file in `/configs/`. No code changes needed.

```yaml
# configs/claim_processing.yaml
workflow_id: claim_processing
stages:
  - validate_input
  - external_compliance_check
  - evaluate_rules
  - make_decision

rules:
  - id: R1
    field: claim_amount
    operator: greater_than
    value: 100000
    action: manual_review
    message: Large claim requires manual review
```

Then submit: `"workflow_id": "claim_processing"`

---

## Supported Rule Operators

| Operator | Description |
|----------|-------------|
| `less_than` | field < value |
| `greater_than` | field > value |
| `equals` | field == value |
| `not_equals` | field != value |
| `greater_than_percent_of` | field > X% of compare_field |

---

## Decision States

| Decision | Status |
|----------|--------|
| APPROVED | COMPLETED |
| REJECTED | COMPLETED |
| MANUAL_REVIEW | PENDING_REVIEW |
| Error | FAILED |
