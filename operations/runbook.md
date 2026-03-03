# CivicBridge AI — Operations Runbook

Quick recovery steps for demo failures. All commands assume `AWS_REGION` is set and `aws` CLI is configured.

---

## 1. API Not Responding

### Symptoms
- `curl` to API Gateway returns 5xx or times out
- Swagger UI (`/docs`) not loading

### Diagnosis
```bash
# Check Lambda errors in last 15 minutes
aws logs filter-log-events \
  --log-group-name "/aws/lambda/civicbridge-backend-dev" \
  --start-time $(date -d '15 min ago' +%s000) \
  --filter-pattern "ERROR" \
  --query 'events[*].message' \
  --output text

# Check Lambda invocation errors
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Errors \
  --dimensions Name=FunctionName,Value=civicbridge-backend-dev \
  --start-time $(date -u -d '30 min ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Sum
```

### Recovery
1. **Check Lambda exists**: `aws lambda get-function --function-name civicbridge-backend-dev`
2. **Check cold start**: Wait 10 seconds, retry — Lambda cold starts can take 5–8s
3. **Check memory**: If OOM, increase in `infra/template.yaml` → `MemorySize: 1024`
4. **Redeploy**: `cd infra && bash deploy.sh`
5. **Local fallback**: Run locally with `uvicorn app.main:app --port 8000`

### CloudWatch Insights Query — Lambda Errors
```
fields @timestamp, @message
| filter @message like /ERROR|Traceback|Exception/
| sort @timestamp desc
| limit 20
```

---

## 2. Bedrock Rate Limits / Throttling

### Symptoms
- `/translate` or `/check-eligibility` returns fallback deterministic messages
- Logs show `ThrottlingException` or `TooManyRequestsException`

### Diagnosis
```bash
# Check Bedrock throttling in logs
aws logs filter-log-events \
  --log-group-name "/aws/lambda/civicbridge-backend-dev" \
  --start-time $(date -d '15 min ago' +%s000) \
  --filter-pattern "ThrottlingException" \
  --query 'events[*].message' \
  --output text
```

### Recovery
1. **Wait 30 seconds**: Bedrock throttles are temporary, usually 429 with Retry-After
2. **Check model access**: Go to Bedrock Console → Model Access → Verify Claude 3 Sonnet is "Access granted"
3. **Reduce concurrency**: If hammering the API, add `--max-concurrent-requests 1` to demo
4. **Fallback is okay**: The API returns deterministic messages when Bedrock fails — demo still works
5. **Switch region**: If persistent, redeploy to `us-west-2` where Bedrock capacity may be higher

### CloudWatch Insights Query — Bedrock Calls
```
fields @timestamp, @message
| filter @message like /bedrock|Bedrock|ThrottlingException|invoke_model/
| sort @timestamp desc
| limit 20
```

---

## 3. Transcribe / Polly Failures

### Symptoms
- Voice endpoints return fallback "browser mode" instructions
- Logs show `AccessDeniedException` or `ServiceUnavailableException`

### Diagnosis
```bash
# Check Transcribe/Polly errors
aws logs filter-log-events \
  --log-group-name "/aws/lambda/civicbridge-backend-dev" \
  --start-time $(date -d '15 min ago' +%s000) \
  --filter-pattern "?Transcribe ?Polly ?AccessDenied" \
  --query 'events[*].message' \
  --output text
```

### Recovery
1. **Check IAM**: Verify Lambda role has `polly:SynthesizeSpeech` and `transcribe:StartTranscriptionJob`
2. **Check region**: Transcribe/Polly must be available in the deployment region
3. **Skip for demo**: Voice stubs fall back to browser Web Speech API instructions — mention this in the demo narration
4. **Test Polly directly**: `aws polly synthesize-speech --text "Hello" --output-format mp3 --voice-id Aditi test.mp3`

### CloudWatch Insights Query — Voice Services
```
fields @timestamp, @message
| filter @message like /polly|transcribe|speech|voice/i
| sort @timestamp desc
| limit 20
```

---

## 4. DynamoDB Errors

### Symptoms
- `/apply` or `/status` returns 500
- Logs show `ResourceNotFoundException` or `ValidationException`

### Diagnosis
```bash
# Check table exists
aws dynamodb describe-table --table-name CivicBridgeTable

# Check DynamoDB errors
aws logs filter-log-events \
  --log-group-name "/aws/lambda/civicbridge-backend-dev" \
  --start-time $(date -d '15 min ago' +%s000) \
  --filter-pattern "?dynamodb ?DynamoDB ?ResourceNotFound" \
  --query 'events[*].message' \
  --output text
```

### Recovery
1. **Table missing**: Redeploy: `cd infra && bash deploy.sh`
2. **Wrong table name**: Check `DYNAMODB_TABLE` env var in Lambda config
3. **Switch to SQLite**: Set `DB_MODE=sqlite` in Lambda env vars — works without DynamoDB
4. **Local fallback**: Run locally with `DB_MODE=sqlite` (default)

---

## 5. General "Everything is Broken" Checklist

1. ✅ AWS credentials valid: `aws sts get-caller-identity`
2. ✅ Stack deployed: `aws cloudformation describe-stacks --stack-name civicbridge-dev`
3. ✅ Lambda exists: `aws lambda get-function --function-name civicbridge-backend-dev`
4. ✅ API Gateway URL: Check stack outputs for the URL
5. ✅ DynamoDB table: `aws dynamodb describe-table --table-name CivicBridgeTable`
6. ✅ Bedrock access: Check Bedrock Console → Model Access
7. 🔄 Full redeploy: `cd infra && bash deploy.sh`
8. 🔄 Nuclear option: Run locally: `DB_MODE=sqlite uvicorn app.main:app --port 8000`

---

## CloudWatch Dashboard Query — All Errors (Last Hour)

```
fields @timestamp, @message, @logStream
| filter @message like /ERROR|Exception|Traceback|CRITICAL/
| sort @timestamp desc
| limit 50
```

Paste this into **CloudWatch → Logs Insights**, select log group `/aws/lambda/civicbridge-backend-dev`, set time range to "Last 1 hour".
