# CivicBridge AI — Design Document

## Overview

CivicBridge AI is a modular, serverless platform that bridges complex government services and citizens through AI-powered policy translation, voice-first interfaces, and offline-capable functionality. It leverages India's DPI (Aadhaar, UPI, DigiLocker) via mock/sandbox adapters and is built entirely on AWS.

**Primary language**: Python · **Framework**: FastAPI · **Deployment**: AWS Lambda via Mangum

---

## Layered Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   USER INTERFACE LAYER                       │
│   Voice (Transcribe/Polly)  │  Web  │  SMS  │  IVR (stub)  │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                   API GATEWAY LAYER                          │
│   Amazon API Gateway  →  AWS Lambda (Mangum + FastAPI)      │
│                                                              │
│   POST /check-eligibility    POST /suggest-opportunities     │
│   POST /apply                GET  /status/{application_id}   │
│   POST /activate-crisis      POST /translate                 │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                APPLICATION SERVICES LAYER                    │
│   EligibilityService  │  OpportunityService                  │
│   ApplicationService  │  TranslationService                  │
│   CrisisService       │  IdentityService (mock OTP)          │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                   DOMAIN ENGINES LAYER                        │
│   EligibilityEngine    →  Deterministic rule evaluation      │
│   OpportunityRadar     →  Gap scoring & ranking              │
│   StateMachine         →  Application state transitions      │
│   CrisisManager        →  Emergency scheme prioritization    │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                  INFRASTRUCTURE LAYER                         │
│   AI:       llm_client.py  →  Amazon Bedrock (Claude)        │
│   Voice:    speech.py      →  Transcribe / Polly / fallback  │
│   Data:     SQLite (local) │  DynamoDB (AWS) via Repository  │
│   Events:   event_bus.py   →  In-process pub/sub             │
│   Identity: otp_service.py │  consent_logger.py              │
└─────────────────────────────────────────────────────────────┘
```

### Layer responsibilities

| Layer | Role | Key files |
|-------|------|-----------|
| API | HTTP routing, request validation, Mangum Lambda handler | `app/api/routes.py`, `app/main.py` |
| Services | Orchestration — combines domain logic with AI enrichment | `app/services/*.py` |
| Domain | Pure business logic — no I/O, no AWS calls | `app/domain/*.py` |
| Infrastructure | External integrations, DB, AI, voice, events | `app/infrastructure/**/*.py` |

---

## Component Responsibilities

### 1. Policy Translator
- **What it does**: Converts complex government policy text into plain-language explanations using Bedrock Claude ("Explain Like I'm 10" mode)
- **Endpoint**: `POST /translate` → returns `{simplified_text, key_points[], reading_level}`
- **AI**: Bedrock Claude with low temperature (0.2) for deterministic, accurate simplification
- **Fallback**: If Bedrock unreachable, return original text with a "simplification unavailable" note
- **Personas served**: P1 (citizen), P2 (student)

### 2. Eligibility Engine
- **What it does**: Deterministic rule evaluator that matches user profile fields against scheme criteria defined in `data/schemes.json`
- **Endpoint**: `POST /check-eligibility` → returns `{eligible, scheme_name, matched[], missing[], explanation{}}`
- **Rule operators**: `eq`, `gt`, `lt`, `in` — applied to fields like income, age, category, education, employment
- **AI enrichment**: Bedrock generates structured JSON explanation (`summary`, `missing_criteria`, `actionable_steps`)
- **Fallback**: If Bedrock fails, return deterministic `"You meet X of Y criteria"` message
- **Personas served**: P1, P2

### 3. Action Engine
- **What it does**: Creates applications, drives the state machine, handles appeal generation
- **Endpoint**: `POST /apply` → creates application in `draft` status, fires `APPLICATION_CREATED` event
- **Endpoint**: `GET /status/{application_id}` → returns current application state + timeline
- **State machine transitions**: `draft → submitted → under_review → approved | rejected → appealed`
- **Appeals**: Bedrock generates personalized appeal letter from rejection reason + user context
- **Personas served**: P1, P2, P4 (field agent for escalations)

### 4. Opportunity Radar
- **What it does**: Scores all schemes against a user profile, returns eligible and near-eligible opportunities with gap scores
- **Endpoint**: `POST /suggest-opportunities` → returns `{eligible[], near_eligible[{scheme, gap_score, missing[]}]}`
- **Scoring**: `gap_score = criteria_met / total_criteria` — schemes above 0.5 threshold shown as near-eligible
- **Personas served**: P1, P2

### 5. Crisis Mode
- **What it does**: Toggles system into emergency mode — filters schemes to `emergency`/`welfare` categories and prioritizes them
- **Endpoint**: `POST /activate-crisis` → returns `{crisis_active, priority_schemes[], region}`
- **Behavior**: When active, all eligibility and opportunity endpoints prioritize crisis-relevant schemes
- **Personas served**: P1, P3 (admin activates)

---

## Data Model — DynamoDB Single-Table Pattern

All entities share one DynamoDB table (`CivicBridgeTable`) using a single-table design:

```
┌─────────────────────────────────────────────────────────────┐
│  PK                  │  SK           │  Data                │
│──────────────────────│───────────────│──────────────────────│
│  APP#<app_id>        │  META         │  {status, scheme_id, │
│                      │               │   user_id, form_data,│
│                      │               │   created_at}        │
│──────────────────────│───────────────│──────────────────────│
│  APP#<app_id>        │  TIMELINE#<t> │  {status, timestamp, │
│                      │               │   notes}             │
│──────────────────────│───────────────│──────────────────────│
│  USER#<user_id>      │  PROFILE      │  {name, age, income, │
│                      │               │   category, state,   │
│                      │               │   education}         │
│──────────────────────│───────────────│──────────────────────│
│  USER#<user_id>      │  CONSENT#<t>  │  {purpose, granted,  │
│                      │               │   timestamp}         │
│──────────────────────│───────────────│──────────────────────│
│  AUDIT#<entity_id>   │  EVENT#<t>    │  {event_type, data,  │
│                      │               │   timestamp}         │
└─────────────────────────────────────────────────────────────┘
```

**Local dev**: SQLite with equivalent tables (`applications`, `consent_records`, `audit_log`) storing JSON blobs.
**Mode switch**: Set `DB_MODE=sqlite` (default) or `DB_MODE=dynamodb` in environment.

### Scheme Data — `data/schemes.json`
Static file with 3 pilot schemes (scholarship, skill training, emergency relief). Each scheme has:
- `schemeId`, `name`, `description`, `category`
- `eligibilityCriteria[]` with `{field, operator, value, required}`
- `documents[]`, `applicationProcess`

---

## Event Flows

### Application Creation Flow
```
User POST /apply
  → ApplicationService.create()
    → StateMachine.create(draft)
    → Repository.save_application()
    → EventBus.publish(APPLICATION_CREATED)
      → Handler: NotificationHandler.on_created()  [log + notify]
      → Handler: AuditHandler.on_created()          [write audit record]
  → Return {application_id, status: "draft"}
```

### Eligibility Check Flow
```
User POST /check-eligibility
  → EligibilityService.check()
    → EligibilityEngine.evaluate(user_profile, scheme)   [deterministic]
    → LLMClient.explain_eligibility(result)              [AI enrichment]
      ↳ On failure: return fallback deterministic message
  → Return {eligible, explanation{summary, missing_criteria, actionable_steps}}
```

### Crisis Activation Flow
```
Admin POST /activate-crisis
  → CrisisService.activate(region, crisis_type)
    → CrisisManager.toggle(active=True)
    → Filter schemes to emergency/welfare category
    → EventBus.publish(CRISIS_ACTIVATED)
  → Return {crisis_active: true, priority_schemes[]}
```

---

## AWS Service Mapping

| Component | AWS Service | Purpose |
|-----------|------------|---------|
| API routing | **API Gateway** | HTTP entry point, rate limiting, auth |
| Compute | **Lambda** (Python 3.11 + Mangum) | Serverless FastAPI execution |
| LLM reasoning | **Amazon Bedrock** (Claude 3 Sonnet) | Policy simplification, eligibility explanation, appeal drafts |
| Speech-to-text | **Amazon Transcribe** | Voice input processing (Hindi, English) |
| Text-to-speech | **Amazon Polly** | Voice output in local languages |
| Primary data store | **DynamoDB** | Applications, profiles, consent, audit |
| Local dev store | **SQLite** | Offline / local development |
| Document storage | **S3** | Audio files, cached policies, documents |
| Workflow orchestration | **Step Functions** | Application submission workflows (next phase) |
| IVR / calls | **Amazon Connect** | Feature phone IVR flows (next phase) |
| Notifications | **Amazon Pinpoint** | SMS and voice notifications (next phase) |
| Monitoring | **CloudWatch** | Logs, metrics, alerts |
| Security | **IAM + KMS** | Access control, encryption at rest |

---

## Privacy & Consent

### Mock Identity Flow
- **OTP Service** (`infrastructure/identity/otp_service.py`): Simulates Aadhaar-linked OTP verification
  - `send_otp(phone)` → always returns mock OTP `"123456"`
  - `verify_otp(phone, code)` → returns `True` when code matches
- No real Aadhaar, DigiLocker, or eKYC calls are made — all government identity integrations use mock/sandbox adapters

### Consent Logging
- **Consent Logger** (`infrastructure/identity/consent_logger.py`): Records every data access consent to the database
  - Fields: `user_id`, `purpose`, `granted` (bool), `timestamp`
  - Consent is required before: eligibility check, application creation, data access
- Consent records stored with `PK=USER#<id>, SK=CONSENT#<timestamp>` in DynamoDB (or `consent_records` table in SQLite)
- 30-day default data retention per NFR3.2

### Audit Trail
- Every state change (application status, crisis activation, appeal filing) writes an audit event
- Audit records: `{event_type, entity_id, data, timestamp, actor}`
- Tamper-evident: records are append-only with immutable timestamps

---

## Error Handling Strategy

| Error type | Strategy | User experience |
|-----------|----------|-----------------|
| Bedrock unreachable | Return deterministic fallback message, log error | Degraded but functional — user still gets a result |
| Network failure | Queue operations, retry with backoff | "Your request is saved, will process when connected" |
| Voice recognition failure | Fallback to text input / SMS | Seamless mode switch |
| Invalid state transition | Reject with clear error message | "This action is not available for your application status" |
| Government API failure | Mock/sandbox adapter absorbs, log warning | Transparent — sandbox always succeeds |

---

## Directory Structure

```
app/
├── api/
│   ├── routes.py              # FastAPI endpoint definitions
│   └── __init__.py
├── domain/
│   ├── models.py              # Pydantic data models
│   ├── eligibility_engine.py  # Deterministic rule evaluator
│   ├── opportunity_radar.py   # Gap scoring engine
│   ├── state_machine.py       # Application state transitions
│   ├── crisis.py              # Crisis mode manager
│   └── __init__.py
├── infrastructure/
│   ├── ai/
│   │   └── llm_client.py      # Bedrock Claude wrapper
│   ├── db/
│   │   ├── repository.py      # Abstract repository interface
│   │   ├── sqlite_repository.py
│   │   └── dynamodb_repository.py
│   ├── events/
│   │   └── event_bus.py       # In-process pub/sub
│   ├── identity/
│   │   ├── otp_service.py     # Mock OTP
│   │   └── consent_logger.py  # Consent record writer
│   └── voice/
│       └── speech.py          # Transcribe/Polly stubs
├── services/
│   ├── eligibility_service.py
│   ├── opportunity_service.py
│   ├── application_service.py
│   ├── translation_service.py
│   └── crisis_service.py
└── main.py                    # FastAPI app + Mangum handler
data/
└── schemes.json               # Pilot scheme definitions
tests/
├── test_eligibility_engine.py
├── test_opportunity_radar.py
└── test_state_machine.py
deploy/
├── template.yaml              # SAM template
└── README.md
```
