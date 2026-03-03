#!/usr/bin/env bash
# ============================================================================
# CivicBridge AI — Deploy Script
# Creates Lambda, API Gateway, DynamoDB, S3, and IAM via SAM.
# Does NOT auto-provision Bedrock (requires console enable).
# ============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# --- Configuration ---
STACK_NAME="${STACK_NAME:-civicbridge-dev}"
ENVIRONMENT="${ENVIRONMENT:-dev}"
AWS_REGION="${AWS_REGION:-us-east-1}"
BEDROCK_MODEL_ID="${BEDROCK_MODEL_ID:-anthropic.claude-3-sonnet-20240229-v1:0}"
S3_DEPLOY_BUCKET="${S3_DEPLOY_BUCKET:-}"

echo "============================================"
echo "  CivicBridge AI — Deployment"
echo "============================================"
echo "  Stack:       $STACK_NAME"
echo "  Environment: $ENVIRONMENT"
echo "  Region:      $AWS_REGION"
echo "  Bedrock:     $BEDROCK_MODEL_ID"
echo "============================================"
echo ""

# --- Pre-flight checks ---
echo ">>> Pre-flight checks..."

if ! command -v sam &>/dev/null; then
    echo "ERROR: AWS SAM CLI is not installed."
    echo "Install: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html"
    exit 1
fi

if ! command -v aws &>/dev/null; then
    echo "ERROR: AWS CLI is not installed."
    exit 1
fi

# Verify AWS credentials
echo "  Checking AWS credentials..."
aws sts get-caller-identity --region "$AWS_REGION" > /dev/null 2>&1 || {
    echo "ERROR: AWS credentials not configured. Run 'aws configure'."
    exit 1
}
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text --region "$AWS_REGION")
echo "  Account: $ACCOUNT_ID"
echo "  Region:  $AWS_REGION"
echo ""

# --- Build ---
echo ">>> Building SAM application..."
cd "$SCRIPT_DIR"
sam build \
    --template-file template.yaml \
    --region "$AWS_REGION" \
    --use-container 2>/dev/null || sam build --template-file template.yaml --region "$AWS_REGION"
echo ""

# --- Deploy ---
echo ">>> Deploying SAM stack..."
DEPLOY_ARGS=(
    --stack-name "$STACK_NAME"
    --region "$AWS_REGION"
    --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM
    --parameter-overrides
        "Environment=$ENVIRONMENT"
        "BedrockModelId=$BEDROCK_MODEL_ID"
    --no-confirm-changeset
    --no-fail-on-empty-changeset
)

if [ -n "$S3_DEPLOY_BUCKET" ]; then
    DEPLOY_ARGS+=(--s3-bucket "$S3_DEPLOY_BUCKET")
else
    DEPLOY_ARGS+=(--resolve-s3)
fi

sam deploy "${DEPLOY_ARGS[@]}"
echo ""

# --- Outputs ---
echo ">>> Stack Outputs:"
aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$AWS_REGION" \
    --query 'Stacks[0].Outputs' \
    --output table
echo ""

# --- Bedrock Manual Steps ---
echo "============================================"
echo "  ⚠  MANUAL STEPS REQUIRED FOR BEDROCK"
echo "============================================"
echo ""
echo "  Bedrock model access is NOT auto-provisioned."
echo "  You must enable it manually in the AWS Console:"
echo ""
echo "  1. Go to: https://$AWS_REGION.console.aws.amazon.com/bedrock/home#/modelaccess"
echo "  2. Click 'Manage model access'"
echo "  3. Enable: Anthropic → Claude 3 Sonnet"
echo "  4. Wait for status to show 'Access granted' (usually < 1 minute)"
echo ""
echo "  Once enabled, the Lambda function will automatically"
echo "  use the model via the IAM policy already deployed."
echo ""
echo "  Without Bedrock access, the API will still work —"
echo "  /translate and /check-eligibility will return"
echo "  deterministic fallback messages instead of AI output."
echo ""
echo "============================================"
echo "  Deployment complete!"
echo "============================================"
