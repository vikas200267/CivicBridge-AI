# CivicBridge AI — Kiro Input Prompt

> **Usage**: Copy the text below into Kiro's Spec prompt field to generate a full Spec → Design flow.

---

Build **CivicBridge AI**, an end-to-end, AI-powered civic access platform for India that translates complex government policies into clear, actionable workflows for citizens in rural and semi-urban regions. The platform uses a voice-first, offline-capable, multilingual approach built entirely on AWS.

## Core Features (MVP)

### 1. Policy Translator
Accept policy text via `POST /translate` and return a simplified, plain-language explanation using Amazon Bedrock (Claude). Output structured JSON with `simplified_text`, `key_points[]`, and `reading_level`. Support "Explain Like I'm 10" mode. If Bedrock is unreachable, return a fallback message and log the error.

### 2. Eligibility Engine
Accept a user profile via `POST /check-eligibility` and run deterministic rule-based evaluation against scheme criteria stored in `data/schemes.json`. Each criterion has a `field`, `operator` (eq, gt, lt, in), and `value`. Return `{eligible, matched[], missing[]}`. Enrich the result with an AI-generated explanation from Bedrock Claude in structured JSON format: `{summary, missing_criteria, actionable_steps}`. Fall back to a deterministic message if Bedrock fails.

### 3. Opportunity Radar
Accept a user profile via `POST /suggest-opportunities` and score all schemes. Return two lists: `eligible[]` (100% criteria match) and `near_eligible[]` (with `gap_score = criteria_met / total_criteria` and `missing[]` fields). Sort near-eligible by gap_score descending.

### 4. Action Engine (Apply + Track + Appeal)
- `POST /apply`: Create an application in `draft` status. Fire an `APPLICATION_CREATED` event that triggers notification and audit handlers.
- `GET /status/{application_id}`: Return current status and timeline.
- Application state machine: `draft → submitted → under_review → approved | rejected → appealed`. Reject invalid transitions with clear errors.
- Appeal generation: Use Bedrock Claude to draft a personalized appeal letter from rejection reason + user context.

### 5. Crisis Mode
`POST /activate-crisis`: Toggle crisis mode for a region. Filter all schemes to `emergency`/`welfare` categories and prioritize them. Return `{crisis_active, priority_schemes[]}`.

### 6. Voice-First Interface (Stubs)
Implement `speech_to_text()` and `text_to_speech()` in `infrastructure/voice/speech.py`. When AWS credentials are set, call Amazon Transcribe and Polly. Otherwise, return instructions for browser Web Speech API fallback.

## Architecture

Use a four-layer architecture in Python with FastAPI:

1. **API Layer** (`app/api/`): FastAPI routes + Mangum handler for Lambda deployment
2. **Application Services** (`app/services/`): Orchestration — combines domain logic with AI enrichment
3. **Domain Engines** (`app/domain/`): Pure business logic — no I/O, no AWS calls. Includes EligibilityEngine, OpportunityRadar, StateMachine, CrisisManager
4. **Infrastructure** (`app/infrastructure/`): External integrations — LLM client (Bedrock), voice (Transcribe/Polly), DB (SQLite + DynamoDB), event bus, mock OTP identity, consent logger

## Data

- **Schemes**: Static `data/schemes.json` with 3 pilot schemes (scholarship, skill training, emergency relief) using the eligibility criteria format `{field, operator, value, required}`
- **Storage**: SQLite for local dev (default), DynamoDB for AWS. Switch via `DB_MODE` env var. DynamoDB uses single-table pattern with PK/SK: `APP#<id>/META`, `USER#<id>/PROFILE`, `USER#<id>/CONSENT#<ts>`, `AUDIT#<id>/EVENT#<ts>`
- **Event bus**: In-process pub/sub. `APPLICATION_CREATED` event triggers notification + audit write handlers

## Identity & Consent

- Mock OTP service: `send_otp(phone)` → `"123456"`, `verify_otp(phone, code)` → True if matches
- Consent logger: Records `{user_id, purpose, granted, timestamp}` to DB before every data operation
- No real Aadhaar/DigiLocker calls — use mock/sandbox adapters

## Non-Functional Requirements

- Eligibility checks within 5 seconds
- Voice latency under 2 seconds
- Consent-first data usage, 30-day retention, encrypted at rest (KMS) and in transit (TLS)
- Tamper-evident audit logs for all state changes
- New schemes addable without code changes (data-driven)
- 99.5% uptime target, graceful degradation under load

## AWS Services Used

Amazon Bedrock (Claude 3 Sonnet), Lambda, API Gateway, DynamoDB, S3, Amazon Transcribe, Amazon Polly, Step Functions (next phase), Amazon Connect (next phase), Amazon Pinpoint (next phase), CloudWatch, IAM, KMS

## Deployment

Provide an AWS SAM template (`deploy/template.yaml`) that packages the FastAPI app as a Lambda function via Mangum and creates API Gateway + IAM role with Bedrock permission placeholders.

## Testing

At least 5 unit tests covering:
- Eligibility engine: user meets all criteria → eligible; user misses income → not eligible with correct missing list
- Opportunity radar: near-eligible scheme has correct gap score
- State machine: valid transition succeeds; invalid transition raises error

## Constraints

- Python 3.11+, FastAPI, Pydantic, Boto3
- No real government API calls — all mocked/sandboxed
- Structured JSON responses for all AI-powered endpoints
- If Bedrock unreachable, always fall back to deterministic message and log error
- Target users: rural citizens with limited literacy, feature phone users, students
- Pilot: 2–3 high-impact schemes, Hindi + English
