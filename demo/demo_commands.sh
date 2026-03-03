#!/usr/bin/env bash
# CivicBridge AI — 6 Automated Demo Commands
# Run: bash demo/demo_commands.sh
# Requires: API running on localhost:8000

set -euo pipefail

BASE_URL="${API_URL:-http://localhost:8000}"

echo "============================================"
echo "  CivicBridge AI — Demo Commands"
echo "============================================"
echo ""

# --- Step 1: Policy Translation ---
echo ">>> Step 1: POST /translate"
TRANSLATE=$(curl -s -X POST "$BASE_URL/translate" \
  -H "Content-Type: application/json" \
  -d '{
    "policy_text": "The beneficiary must submit Form 16A along with attested copies of educational certificates and income proof not exceeding Rs. 2,50,000 per annum from all sources, verified by a gazetted officer, within 30 days of the notification date.",
    "target_language": "hi"
  }')
echo "$TRANSLATE" | python -m json.tool
echo ""

# --- Step 2: Eligibility Check ---
echo ">>> Step 2: POST /check-eligibility"
ELIG=$(curl -s -X POST "$BASE_URL/check-eligibility" \
  -H "Content-Type: application/json" \
  -d '{
    "user_profile": {
      "income": 180000,
      "age": 20,
      "education": "12th_pass",
      "category": "OBC",
      "employment": "unemployed",
      "state": "Bihar"
    },
    "scheme_id": "SCH001"
  }')
echo "$ELIG" | python -m json.tool
echo ""

# --- Step 3: Opportunity Radar ---
echo ">>> Step 3: POST /suggest-opportunities"
OPPS=$(curl -s -X POST "$BASE_URL/suggest-opportunities" \
  -H "Content-Type: application/json" \
  -d '{
    "user_profile": {
      "income": 180000,
      "age": 20,
      "education": "12th_pass",
      "category": "OBC",
      "employment": "unemployed",
      "state": "Bihar"
    }
  }')
echo "$OPPS" | python -m json.tool
echo ""

# --- Step 4: Apply ---
echo ">>> Step 4: POST /apply"
APPLY=$(curl -s -X POST "$BASE_URL/apply" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "USR001",
    "scheme_id": "SCH001",
    "form_data": {"name": "Priya Sharma", "phone": "9876543210"},
    "consent": true
  }')
echo "$APPLY" | python -m json.tool
APP_ID=$(echo "$APPLY" | python -c "import sys,json; print(json.load(sys.stdin)['application_id'])" 2>/dev/null || echo "unknown")
echo "  → Application ID: $APP_ID"
echo ""

# --- Step 5: Status Check ---
echo ">>> Step 5: GET /status/$APP_ID"
STATUS=$(curl -s "$BASE_URL/status/$APP_ID")
echo "$STATUS" | python -m json.tool
echo ""

# --- Step 6: Crisis Mode ---
echo ">>> Step 6: POST /activate-crisis"
CRISIS=$(curl -s -X POST "$BASE_URL/activate-crisis" \
  -H "Content-Type: application/json" \
  -d '{
    "region": "Bihar",
    "crisis_type": "flood"
  }')
echo "$CRISIS" | python -m json.tool
echo ""

echo "============================================"
echo "  All 6 demo steps completed successfully"
echo "============================================"
