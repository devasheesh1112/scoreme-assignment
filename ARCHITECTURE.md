# Architecture Document — Configurable Workflow Decision Platform

## 1. Overview

This system is a generic, rule-driven decision engine that processes business workflow requests
(loan approvals, vendor approvals, onboarding, etc.) by evaluating configurable rules,
calling external services, maintaining full state, and producing explainable audit trails.

---

## 2. System Components

```
┌────────────────────────────────────────────────────────────────┐
│                        Client Layer                            │
│              REST API (FastAPI)  /  CLI (cli.py)              │
└─────────────────────────┬──────────────────────────────────────┘
                          │
┌─────────────────────────▼──────────────────────────────────────┐
│                    Workflow Engine                              │
│  • Loads config  • Orchestrates stages  • Manages lifecycle    │
└──────┬──────────────────┬─────────────────────┬───────────────┘
       │                  │                     │
┌──────▼──────┐  ┌────────▼────────┐  ┌────────▼────────────┐
│ Rules Engine│  │ External Service│  │   State Manager +   │
│             │  │   (Simulated)   │  │   Audit Logger      │
└──────┬──────┘  └────────┬────────┘  └────────┬────────────┘
       │                  │                     │
┌──────▼──────────────────▼─────────────────────▼────────────┐
│                       SQLite Database                        │
│         requests | audit_logs | state_history               │
└─────────────────────────────────────────────────────────────┘
       ▲
┌──────┴──────────────────────────────────┐
│      Config Files (YAML)                │
│  loan_approval.yaml / vendor_approval   │
└─────────────────────────────────────────┘
```

---

## 3. Component Descriptions

### 3.1 API Layer (app/main.py)
- Built with FastAPI
- Endpoints: POST /request, GET /request/{id}, GET /audit/{id}
- Validates input schema via Pydantic models
- Delegates to Workflow Engine

### 3.2 Workflow Engine (app/workflow_engine.py)
- Core orchestrator
- Loads workflow config from YAML
- Runs stages sequentially: validate_input → external_check → evaluate_rules → make_decision
- Handles idempotency check before any processing
- Updates state and writes audit logs at each stage

### 3.3 Rules Engine (app/rules_engine.py)
- Stateless evaluator
- Reads rules list from config
- Supports operators: less_than, greater_than, equals, not_equals, greater_than_percent_of
- Returns action (approve / reject / manual_review) + full rule trace
- Priority: reject > manual_review > approve

### 3.4 External Service Simulator (app/external_service.py)
- Simulates external API calls (credit bureau, compliance check)
- Configurable failure rate to test retry logic
- Retry with exponential backoff (max attempts + backoff seconds from config)

### 3.5 State Manager + Audit Logger (app/database.py)
- SQLite-backed persistence
- Three tables: requests, audit_logs, state_history
- Full lifecycle transitions recorded with timestamps
- Every stage start/end/decision logged with data reference

### 3.6 Config Loader (app/config_loader.py)
- Loads YAML workflow configs from /configs directory
- Adding a new workflow = add a new YAML file. Zero code changes.

---

## 4. Data Flow

```
1.  Client sends POST /request with {request_id, workflow_id, applicant_id, data}
2.  Idempotency check — if request_id exists, return cached result immediately
3.  Record created in DB with status = PENDING
4.  Workflow config loaded from YAML
5.  Status updated to IN_PROGRESS
6.  For each stage in config:
      a. validate_input  → schema checks
      b. external_*      → call simulated service with retry
      c. evaluate_rules  → run each rule, build trace
      d. make_decision   → determine final outcome
7.  DB updated with final status + decision + explanation
8.  State transition and audit log written
9.  Response returned with decision + full rule trace + explanation
```

---

## 5. Database Schema

### requests
| Column       | Type | Description                          |
|-------------|------|--------------------------------------|
| request_id  | TEXT | Primary key (idempotency key)        |
| workflow_id | TEXT | Which workflow was run               |
| applicant_id| TEXT | Who submitted the request            |
| status      | TEXT | PENDING / IN_PROGRESS / COMPLETED etc|
| decision    | TEXT | APPROVED / REJECTED / MANUAL_REVIEW  |
| data        | TEXT | JSON of input payload                |
| explanation | TEXT | JSON of full decision explanation    |
| created_at  | TEXT | ISO timestamp                        |
| updated_at  | TEXT | ISO timestamp                        |

### audit_logs
| Column     | Type    | Description                    |
|-----------|---------|--------------------------------|
| id        | INTEGER | Auto PK                        |
| request_id| TEXT    | FK to requests                 |
| stage     | TEXT    | Which stage generated this log |
| event     | TEXT    | Event name                     |
| details   | TEXT    | JSON details                   |
| timestamp | TEXT    | ISO timestamp                  |

### state_history
| Column      | Type    | Description                    |
|------------|---------|--------------------------------|
| id         | INTEGER | Auto PK                        |
| request_id | TEXT    | FK to requests                 |
| from_status| TEXT    | Previous state                 |
| to_status  | TEXT    | New state                      |
| reason     | TEXT    | Why the transition happened    |
| timestamp  | TEXT    | ISO timestamp                  |

---

## 6. Configuration Model

Workflows and rules are fully driven by YAML files in /configs/.

```yaml
workflow_id: loan_approval
stages:
  - validate_input
  - external_credit_check
  - evaluate_rules
  - make_decision

rules:
  - id: R1
    field: credit_score
    operator: less_than
    value: 600
    action: reject
    message: Credit score below minimum

retry:
  max_attempts: 3
  backoff_seconds: 2

external_dependencies:
  - name: credit_bureau
    type: credit_check
    simulate_failure_rate: 0.2
```

To change a rule threshold: edit the YAML. No code change needed.
To add a new workflow: create a new YAML file. No code change needed.

---

## 7. Trade-offs and Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Database | SQLite | Simple, zero-setup, portable. Swap to PostgreSQL for production. |
| Config format | YAML | Human-readable, widely understood, easy to edit without code knowledge. |
| Rule priority | reject > manual_review > approve | Safer default — more restrictive wins. |
| Retry strategy | Exponential backoff | Avoids thundering-herd on external services. |
| Idempotency | request_id as primary key | Simple and reliable — prevents double processing. |
| Sync processing | Synchronous | Sufficient for hackathon scope. Production would use async queues (Celery/RQ). |

---

## 8. Scaling Considerations

1. **Database**: Replace SQLite with PostgreSQL + connection pooling (e.g., SQLAlchemy + asyncpg)
2. **Async processing**: Use a task queue (Celery + Redis) for long-running workflows
3. **Horizontal scaling**: The workflow engine is stateless — multiple instances can run behind a load balancer
4. **Config hot-reload**: Watch the /configs directory for changes and reload without restart
5. **Rule versioning**: Store rule versions in DB so old decisions are explainable even after rule changes
6. **Rate limiting**: Add API rate limiting (e.g., slowapi) to prevent abuse
7. **Observability**: Add structured logging + metrics (Prometheus) + tracing (OpenTelemetry)

---

## 9. Assumptions

- Each request is associated with exactly one workflow
- Rules are evaluated independently (no chaining between rules — can be added)
- External services are simulated; in production these would be real HTTP calls
- The system is single-tenant (multi-tenancy would require workflow isolation per tenant)
- Retry is applied per external dependency, not at the workflow level
