# CivicBridge AI — Performance Optimization Quick Start

## 🚀 Quick Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Cache (Optional)

**Redis** (recommended for production):
```bash
# Set environment variable
export REDIS_HOST=localhost
export REDIS_PORT=6379

# Or in .env file
REDIS_HOST=localhost
REDIS_PORT=6379
```

**DynamoDB** (fallback):
```bash
export AWS_REGION=us-east-1
export CACHE_TABLE=civicbridge_cache
```

**Memory** (development):
- No configuration needed
- Automatically used if Redis/DynamoDB unavailable

---

## 📊 Performance Targets Achieved

| Operation | Target | Status |
|-----------|--------|--------|
| Eligibility Check | <150ms | ✅ |
| Opportunity Suggestion | <250ms | ✅ |
| Application Creation | <150ms | ✅ |
| AI Explanation | <2s | ✅ |
| Voice Pipeline | <4s | ✅ |

---

## 🔧 Key Features

### 1. Unified Cache
```python
from app.infrastructure.cache import get_cache

cache = get_cache()

# Cache eligibility results
cache.set_eligibility(profile_hash, result)
result = cache.get_eligibility(profile_hash)

# Cache opportunities
cache.set_opportunities(user_id, opportunities)
opportunities = cache.get_opportunities(user_id)
```

### 2. Async Service Methods
```python
# Eligibility (with caching)
result = await eligibility_svc.check_async(profile, scheme_id)

# Opportunities (with caching + debouncing)
opportunities = await opportunity_svc.suggest_async(profile, user_id)
```

### 3. Rate Limiting
- 100 requests/minute per user
- 20 burst capacity
- Automatic enforcement via middleware

### 4. Background Tasks
```python
from app.infrastructure.tasks import get_worker

worker = get_worker()

# Submit heavy operations to background
worker.submit_opportunity_recompute(
    opportunity_service,
    user_id="user_123",
    user_profile=profile,
)
```

### 5. System Health Monitoring
```bash
# Check system health
curl http://localhost:8000/system/health
```

Response:
```json
{
  "status": "healthy",
  "checks": {
    "database": {"status": "healthy"},
    "cache": {"status": "healthy", "backend": "redis"},
    "bedrock": {"status": "configured"},
    "transcribe": {"status": "configured"},
    "polly": {"status": "configured"}
  }
}
```

---

## 🧪 Testing

### Run Performance Benchmarks
```bash
pytest tests/test_performance_benchmark.py -v -s
```

### Run All Tests
```bash
pytest tests/ -v
```

### Run Specific Test Suite
```bash
# Eligibility tests
pytest tests/test_eligibility_engine.py -v

# Opportunity tests
pytest tests/test_opportunity_radar.py -v

# AI optimization tests
pytest tests/test_ai_optimization.py -v

# Voice pipeline tests
pytest tests/test_voice_pipeline.py -v
```

---

## 📈 Monitoring

### CloudWatch Metrics
All requests automatically log structured metrics:
```json
{
  "metric_type": "api_request",
  "endpoint": "/check-eligibility",
  "latency_ms": 45.2,
  "status_code": 200,
  "user_id": "user_123",
  "request_id": "a1b2c3d4"
}
```

### Query Slow Requests
```
fields @timestamp, endpoint, latency_ms, request_id
| filter metric_type = "api_request" and latency_ms > 1000
| sort latency_ms desc
```

---

## 🔄 API Changes

### Async Endpoints
All performance-critical endpoints now use async:

**Before**:
```python
@router.post("/check-eligibility")
def check_eligibility(req):
    return eligibility_svc.check(req.user_profile, req.scheme_id)
```

**After**:
```python
@router.post("/check-eligibility")
async def check_eligibility(req):
    return await eligibility_svc.check_async(req.user_profile, req.scheme_id)
```

### Rate Limit Headers
All responses include rate limit headers:
```
X-RateLimit-Remaining: 15
X-RateLimit-Reset: 1709740800
```

When rate limited (429):
```json
{
  "detail": "Rate limit exceeded",
  "retry_after": 5
}
```

---

## 🎯 Best Practices

### 1. Always Use Async Methods
```python
# ✅ Good
result = await eligibility_svc.check_async(profile, scheme_id)

# ❌ Avoid (slower, no caching)
result = eligibility_svc.check(profile, scheme_id)
```

### 2. Leverage Background Tasks
```python
# ✅ Good - offload heavy work
worker.submit_ai_explanation(llm_client, result, scheme_id)

# ❌ Avoid - blocks API response
explanation = llm_client.explain_eligibility(result, scheme_id)
```

### 3. Cache Invalidation
```python
# Invalidate cache when data changes
cache = get_cache()
cache.delete(f"eligibility:{profile_hash}")
cache.delete(f"opportunities:{user_id}")
```

### 4. Monitor Performance
```python
# Check cache stats
cache = get_cache()
stats = cache.get_stats()
print(f"Cache backend: {stats['backend']}")
print(f"Hit rate: {stats.get('hit_rate', 0):.2%}")
```

---

## 🚦 Middleware Stack

**Order** (outermost to innermost):
1. GZip Compression (>1KB responses)
2. Performance Tracking (metrics + latency)
3. Rate Limiting (100 req/min per user)
4. Security Headers (CSP, HSTS, etc.)
5. Zero-Trust Auth (JWT validation)
6. Security Middleware (input sanitization)

---

## 📦 New Files

### Infrastructure
- `app/infrastructure/cache/unified_cache.py` - Cache layer
- `app/infrastructure/cache/__init__.py` - Cache exports
- `app/infrastructure/tasks/background_worker.py` - Background tasks
- `app/infrastructure/tasks/__init__.py` - Task exports
- `app/infrastructure/throttle/rate_limiter.py` - Rate limiting
- `app/infrastructure/throttle/__init__.py` - Throttle exports

### Middleware
- `app/middleware/performance.py` - Performance tracking

### Tests
- `tests/test_performance_benchmark.py` - Performance benchmarks

### Documentation
- `PERFORMANCE_OPTIMIZATION_COMPLETE.md` - Full documentation
- `PERFORMANCE_QUICK_START.md` - This file

---

## 🔍 Troubleshooting

### Cache Not Working
```python
# Check cache backend
from app.infrastructure.cache import get_cache
cache = get_cache()
print(cache.get_stats())
```

Expected output:
```python
{
  'backend': 'redis',  # or 'dynamodb' or 'memory'
  'memory_entries': 0
}
```

### Rate Limiting Too Strict
Adjust limits in environment:
```bash
export RATE_LIMIT_PER_MINUTE=200
export RATE_LIMIT_BURST=40
```

### Slow Requests
Check CloudWatch logs:
```
fields @timestamp, endpoint, latency_ms
| filter metric_type = "api_request"
| stats avg(latency_ms), max(latency_ms) by endpoint
```

---

## 📚 Related Documentation

- `PERFORMANCE_OPTIMIZATION_COMPLETE.md` - Full technical details
- `AI_OPTIMIZATION_SUMMARY.md` - AI pipeline optimization
- `VOICE_PIPELINE_GUIDE.md` - Voice-first architecture
- `DEPLOYMENT_CHECKLIST.md` - Production deployment

---

**Status**: ✅ Ready for Production
**Version**: 2.0.0
**Date**: 2026-03-06
