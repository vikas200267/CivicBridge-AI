# Demo Recording Checklist

Complete every item before hitting Record.

## Environment
- [ ] Python 3.11+ installed and on PATH
- [ ] Dependencies installed: `pip install fastapi uvicorn pydantic boto3 mangum httpx`
- [ ] `DB_MODE=sqlite` set in environment (default)
- [ ] `data/schemes.json` exists with 3 pilot schemes

## AWS (Optional — for Bedrock/Voice)
- [ ] AWS CLI configured: `aws sts get-caller-identity` returns your account
- [ ] `AWS_REGION` set (e.g., `us-east-1`)
- [ ] Bedrock model access enabled in console for `anthropic.claude-3-sonnet-20240229-v1:0`
- [ ] `BEDROCK_MODEL_ID=anthropic.claude-3-sonnet-20240229-v1:0` in env
- [ ] If skipping Bedrock: confirm fallback messages work (they will)

## API Server
- [ ] Start server: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
- [ ] Verify health: `curl http://localhost:8000/docs` returns Swagger UI
- [ ] All 6 endpoints visible in Swagger

## Recording Setup
- [ ] Mic check — record 5 seconds, play back, confirm clarity
- [ ] Screen resolution set to 1920×1080 or 1280×720
- [ ] Font size in terminal increased to ≥14pt for readability
- [ ] Close unnecessary apps and notifications
- [ ] Timer visible (aim for 5 minutes total)

## Demo Commands Ready
- [ ] `demo/demo_commands.sh` open in a second terminal tab
- [ ] All 6 curl commands tested and returning valid JSON
- [ ] Note the `application_id` from Step 4 for use in Step 5

## Post-Recording
- [ ] Trim dead air from start/end
- [ ] Verify audio sync with screen capture
- [ ] Export as MP4, ≤100MB
