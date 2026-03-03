# CivicBridge AI — 5-Minute Demo Script

> **Total time**: ~5 minutes. Each section includes the narration text and the exact command to execute.

---

## 0:00 – 0:30 | Introduction (30s)

**NARRATION**:
> "CivicBridge AI is an AI-powered civic access platform that translates complex government policies into clear, actionable workflows for citizens in rural India. It uses Amazon Bedrock for policy simplification, Amazon Transcribe and Polly for voice-first interaction, and runs entirely serverless on AWS Lambda with DynamoDB."

*Show*: Title slide or README.md on screen.

---

## 0:30 – 1:15 | Policy Translation (45s)

**NARRATION**:
> "Let's start with the Policy Translator. A citizen or field agent submits complex policy text, and Bedrock Claude simplifies it to a grade-3 reading level."

**COMMAND** (Step 1):
```bash
curl -s -X POST http://localhost:8000/translate \
  -H "Content-Type: application/json" \
  -d '{"policy_text": "The beneficiary must submit Form 16A along with attested copies of educational certificates and income proof not exceeding Rs. 2,50,000 per annum from all sources, verified by a gazetted officer, within 30 days of the notification date.", "target_language": "hi"}' | python -m json.tool
```

**EXPECTED**: JSON with `simplified_text`, `key_points[]`, `reading_level: "grade_3"`.

---

## 1:15 – 2:15 | Eligibility Check (60s)

**NARRATION**:
> "Next, the Eligibility Engine. A rural student provides basic profile information — age, income, education. The deterministic engine checks against scheme criteria stored in schemes.json, then Bedrock enriches the response with a human-readable explanation including actionable next steps."

**COMMAND** (Step 2):
```bash
curl -s -X POST http://localhost:8000/check-eligibility \
  -H "Content-Type: application/json" \
  -d '{"user_profile": {"income": 180000, "age": 20, "education": "12th_pass", "category": "OBC", "employment": "unemployed", "state": "Bihar"}, "scheme_id": "SCH001"}' | python -m json.tool
```

**EXPECTED**: `eligible: true` with matched criteria and AI explanation.

---

## 2:15 – 3:00 | Opportunity Radar (45s)

**NARRATION**:
> "The Opportunity Radar proactively matches the user's profile against all available schemes. It returns fully eligible schemes AND near-eligible ones with a gap score showing how close they are. This helps citizens discover benefits they didn't know about."

**COMMAND** (Step 3):
```bash
curl -s -X POST http://localhost:8000/suggest-opportunities \
  -H "Content-Type: application/json" \
  -d '{"user_profile": {"income": 180000, "age": 20, "education": "12th_pass", "category": "OBC", "employment": "unemployed", "state": "Bihar"}}' | python -m json.tool
```

**EXPECTED**: `eligible[]` with 3 schemes, `near_eligible[]` may be empty for this well-matched profile.

---

## 3:00 – 3:45 | Apply & Track (45s)

**NARRATION**:
> "Now the citizen applies for the scholarship. The system creates a draft application, logs consent, and fires an APPLICATION_CREATED event that triggers notification and audit handlers. We can then track the status."

**COMMAND** (Step 4 — Apply):
```bash
curl -s -X POST http://localhost:8000/apply \
  -H "Content-Type: application/json" \
  -d '{"user_id": "USR001", "scheme_id": "SCH001", "form_data": {"name": "Priya Sharma", "phone": "9876543210"}, "consent": true}' | python -m json.tool
```

**COMMAND** (Step 5 — Track Status):
```bash
# Replace <APP_ID> with the application_id from Step 4
curl -s http://localhost:8000/status/<APP_ID> | python -m json.tool
```

**EXPECTED**: Application with `status: "draft"` and timeline.

---

## 3:45 – 4:30 | Crisis Mode (45s)

**NARRATION**:
> "During a natural disaster, an administrator activates Crisis Mode. The system immediately prioritizes emergency and welfare schemes, and all endpoints shift focus to relief-related benefits. This is critical for rapid disaster response."

**COMMAND** (Step 6):
```bash
curl -s -X POST http://localhost:8000/activate-crisis \
  -H "Content-Type: application/json" \
  -d '{"region": "Bihar", "crisis_type": "flood"}' | python -m json.tool
```

**EXPECTED**: `crisis_active: true` with `priority_schemes[]` listing emergency schemes.

---

## 4:30 – 5:00 | Architecture & Closing (30s)

**NARRATION**:
> "Under the hood, CivicBridge uses a four-layer architecture: API Gateway routes to Lambda via Mangum, application services orchestrate domain engines and AI, the eligibility engine is fully deterministic with AI enrichment from Bedrock Claude, and everything stores in DynamoDB with SQLite for local dev. Voice stubs are ready for Transcribe and Polly when AWS credentials are configured. All of this runs serverless and scales from a village pilot to national deployment."
>
> "Thank you — CivicBridge AI: bridging the gap between policy and people."
