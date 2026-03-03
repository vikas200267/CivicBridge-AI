# CivicBridge AI

**AI-powered civic access platform** that translates complex government policies into clear, actionable workflows for citizens in rural and semi-urban India.

Built for the **AWS AI for Bharat Hackathon** — voice-first, offline-capable, multilingual.

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run locally (SQLite mode)
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 3. Open API docs
# http://localhost:8000/docs
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/check-eligibility` | Check user eligibility against scheme criteria |
| POST | `/suggest-opportunities` | Find eligible & near-eligible schemes |
| POST | `/apply` | Create application (requires consent) |
| GET | `/status/{application_id}` | Get application status + timeline |
| POST | `/activate-crisis` | Toggle crisis mode for a region |
| POST | `/translate` | Simplify policy text using AI |
| GET | `/health` | Health check |

## Run Tests

```bash
python -m pytest tests/ -v
```

## Deploy to AWS

```bash
cd infra
bash deploy.sh
```

> **Note**: Bedrock model access must be enabled manually in the AWS Console. See `infra/deploy.sh` output for instructions.

## Project Structure

```
app/
├── api/routes.py              # FastAPI endpoints
├── domain/                    # Pure business logic
│   ├── models.py              # Pydantic data models
│   ├── eligibility_engine.py  # Deterministic rule evaluator
│   ├── opportunity_radar.py   # Gap scoring engine
│   ├── state_machine.py       # Application state transitions
│   └── crisis.py              # Crisis mode manager
├── infrastructure/            # External integrations
│   ├── ai/llm_client.py       # Bedrock Claude wrapper
│   ├── db/                    # SQLite + DynamoDB repositories
│   ├── events/event_bus.py    # In-process pub/sub
│   ├── identity/              # Mock OTP + consent logger
│   └── voice/speech.py        # Transcribe/Polly stubs
├── services/                  # Orchestration layer
└── main.py                    # FastAPI app + Mangum handler

tests/                         # 23 unit + integration tests
demo/                          # 5-min demo script + commands
infra/                         # SAM template + deploy script + IAM policies
operations/                    # Runbook for demo failures
docs/kiro/                     # Kiro-ready requirements + design
```

## AWS Services Used

Amazon Bedrock (Claude) · Lambda · API Gateway · DynamoDB · S3 · Transcribe · Polly · CloudWatch

## License

MIT
