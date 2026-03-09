"""
CivicBridge AI — Performance Benchmark Tests
Load testing to validate performance targets.

Targets:
- Eligibility check: <150ms
- Opportunity suggestion: <250ms
- Application creation: <150ms
- AI explanation: <2s
- Voice pipeline: <4s
"""
import asyncio
import time
from typing import List, Dict, Any

import pytest


@pytest.mark.asyncio
async def test_eligibility_performance_benchmark():
    """
    Benchmark eligibility checks.
    
    Target: <150ms per check (without AI enrichment)
    Load: 50 concurrent requests
    """
    from app.services.eligibility_service import EligibilityService
    from app.infrastructure.ai.secure_llm_client import SecureLLMClient
    
    service = EligibilityService(llm_client=SecureLLMClient())
    
    # Test profile
    profile = {
        "age": 25,
        "income": 50000,
        "state": "Karnataka",
        "category": "General",
        "gender": "Female",
    }
    
    # Warm up cache (skip AI enrichment for speed)
    await service.check_async(
        profile,
        scheme_id="PM_SCHOLARSHIP_2024",
        skip_ai_enrichment=True
    )
    
    # Run benchmark
    latencies: List[float] = []
    
    async def single_check():
        start = time.time()
        await service.check_async(
            profile,
            scheme_id="PM_SCHOLARSHIP_2024",
            skip_ai_enrichment=True  # Skip AI for performance test
        )
        latency = (time.time() - start) * 1000
        latencies.append(latency)
    
    # Run 50 concurrent checks
    tasks = [single_check() for _ in range(50)]
    await asyncio.gather(*tasks)
    
    # Calculate stats
    avg_latency = sum(latencies) / len(latencies)
    p95_latency = sorted(latencies)[int(len(latencies) * 0.95)]
    p99_latency = sorted(latencies)[int(len(latencies) * 0.99)]
    
    print(f"\n📊 Eligibility Check Performance:")
    print(f"   Average: {avg_latency:.1f}ms")
    print(f"   P95: {p95_latency:.1f}ms")
    print(f"   P99: {p99_latency:.1f}ms")
    print(f"   Target: <150ms")
    
    # Assert performance target (P95 should be under 150ms)
    assert p95_latency < 150, f"P95 latency {p95_latency:.1f}ms exceeds 150ms target"


@pytest.mark.asyncio
async def test_opportunity_performance_benchmark():
    """
    Benchmark opportunity suggestions.
    
    Target: <250ms per suggestion
    Load: 30 concurrent requests
    """
    from app.services.opportunity_service import OpportunityService
    from app.infrastructure.db.sqlite_repository import SQLiteRepository
    from app.infrastructure.events.event_bus import get_event_bus
    from app.infrastructure.ai.secure_llm_client import SecureLLMClient
    
    service = OpportunityService(
        repository=SQLiteRepository(),
        event_bus=get_event_bus(),
        llm_client=SecureLLMClient(),
    )
    
    # Test profile
    profile = {
        "age": 25,
        "income": 50000,
        "state": "Karnataka",
        "category": "General",
        "gender": "Female",
    }
    
    # Warm up cache
    await service.suggest_async(profile, user_id="test_user")
    
    # Run benchmark
    latencies: List[float] = []
    
    async def single_suggest():
        start = time.time()
        await service.suggest_async(profile, user_id="test_user")
        latency = (time.time() - start) * 1000
        latencies.append(latency)
    
    # Run 30 concurrent suggestions
    tasks = [single_suggest() for _ in range(30)]
    await asyncio.gather(*tasks)
    
    # Calculate stats
    avg_latency = sum(latencies) / len(latencies)
    p95_latency = sorted(latencies)[int(len(latencies) * 0.95)]
    p99_latency = sorted(latencies)[int(len(latencies) * 0.99)]
    
    print(f"\n📊 Opportunity Suggestion Performance:")
    print(f"   Average: {avg_latency:.1f}ms")
    print(f"   P95: {p95_latency:.1f}ms")
    print(f"   P99: {p99_latency:.1f}ms")
    print(f"   Target: <250ms")
    
    # Assert performance target (P95 should be under 250ms)
    assert p95_latency < 250, f"P95 latency {p95_latency:.1f}ms exceeds 250ms target"


@pytest.mark.asyncio
async def test_cache_hit_performance():
    """
    Test cache hit performance.
    
    Cache hits should be <10ms.
    """
    from app.infrastructure.cache import get_cache
    
    cache = get_cache()
    
    # Set test data
    test_data = {"result": "eligible", "score": 95}
    cache.set_eligibility("test_hash", test_data)
    
    # Benchmark cache hits
    latencies: List[float] = []
    
    for _ in range(100):
        start = time.time()
        result = cache.get_eligibility("test_hash")
        latency = (time.time() - start) * 1000
        latencies.append(latency)
        assert result == test_data
    
    avg_latency = sum(latencies) / len(latencies)
    p95_latency = sorted(latencies)[int(len(latencies) * 0.95)]
    
    print(f"\n📊 Cache Hit Performance:")
    print(f"   Average: {avg_latency:.2f}ms")
    print(f"   P95: {p95_latency:.2f}ms")
    print(f"   Backend: {cache.get_stats()['backend']}")
    
    # Cache hits should be very fast
    assert p95_latency < 10, f"Cache P95 latency {p95_latency:.2f}ms exceeds 10ms"


def test_cache_stats():
    """Test cache statistics reporting."""
    from app.infrastructure.cache import get_cache
    
    cache = get_cache()
    stats = cache.get_stats()
    
    print(f"\n📊 Cache Statistics:")
    print(f"   Backend: {stats['backend']}")
    print(f"   Memory entries: {stats.get('memory_entries', 0)}")
    
    if stats['backend'] == 'redis':
        print(f"   Hit rate: {stats.get('hit_rate', 0):.2%}")
    
    assert stats['backend'] in ['redis', 'dynamodb', 'memory']


@pytest.mark.asyncio
async def test_rate_limiter_performance():
    """
    Test rate limiter performance.
    
    Rate limit checks should be <5ms.
    """
    from app.infrastructure.throttle import get_rate_limiter
    
    limiter = get_rate_limiter()
    
    # Benchmark rate limit checks
    latencies: List[float] = []
    
    for i in range(100):
        start = time.time()
        allowed, info = limiter.check_rate_limit(f"user_{i}")
        latency = (time.time() - start) * 1000
        latencies.append(latency)
        assert allowed  # First request should always be allowed
    
    avg_latency = sum(latencies) / len(latencies)
    p95_latency = sorted(latencies)[int(len(latencies) * 0.95)]
    
    print(f"\n📊 Rate Limiter Performance:")
    print(f"   Average: {avg_latency:.2f}ms")
    print(f"   P95: {p95_latency:.2f}ms")
    
    # Rate limit checks should be very fast
    assert p95_latency < 5, f"Rate limiter P95 latency {p95_latency:.2f}ms exceeds 5ms"


def test_rate_limiter_enforcement():
    """Test rate limiter correctly enforces limits."""
    from app.infrastructure.throttle import get_rate_limiter
    
    limiter = get_rate_limiter()
    user_id = "test_rate_limit_user"
    
    # Exhaust burst capacity (20 requests)
    for i in range(20):
        allowed, info = limiter.check_rate_limit(user_id)
        assert allowed, f"Request {i+1} should be allowed"
    
    # Next request should be rate limited
    allowed, info = limiter.check_rate_limit(user_id)
    assert not allowed, "Request should be rate limited"
    assert info["retry_after"] > 0
    
    print(f"\n📊 Rate Limiter Enforcement:")
    print(f"   Burst capacity: 20 requests")
    print(f"   21st request blocked: ✅")
    print(f"   Retry after: {info['retry_after']}s")


@pytest.mark.asyncio
async def test_background_worker():
    """Test background worker task processing."""
    from app.infrastructure.tasks import get_worker
    
    worker = get_worker()
    await worker.start()
    
    # Submit test task
    results = []
    
    def test_task(value: int):
        results.append(value * 2)
    
    # Submit tasks
    for i in range(10):
        worker.submit(test_task, i)
    
    # Wait for processing
    await asyncio.sleep(0.5)
    
    # Check results
    assert len(results) == 10
    assert results == [i * 2 for i in range(10)]
    
    # Get stats
    stats = worker.get_stats()
    print(f"\n📊 Background Worker:")
    print(f"   Running: {stats['running']}")
    print(f"   Queue size: {stats['queue_size']}")
    print(f"   Tasks processed: 10 ✅")
    
    await worker.stop()


@pytest.mark.asyncio
async def test_full_workflow_performance():
    """
    Test complete workflow performance.
    
    Workflow:
    1. Check eligibility (skip AI enrichment for speed)
    2. Suggest opportunities
    3. Create application
    4. Check status
    
    Target: <1s total
    """
    from app.services.eligibility_service import EligibilityService
    from app.services.opportunity_service import OpportunityService
    from app.services.application_service import ApplicationService
    from app.infrastructure.db.sqlite_repository import SQLiteRepository
    from app.infrastructure.events.event_bus import get_event_bus
    from app.infrastructure.ai.secure_llm_client import SecureLLMClient
    
    repo = SQLiteRepository()
    llm = SecureLLMClient()
    event_bus = get_event_bus()
    
    eligibility_svc = EligibilityService(llm_client=llm)
    opportunity_svc = OpportunityService(
        repository=repo,
        event_bus=event_bus,
        llm_client=llm,
    )
    application_svc = ApplicationService(repo, llm)
    
    profile = {
        "age": 25,
        "income": 50000,
        "state": "Karnataka",
        "category": "General",
        "gender": "Female",
    }
    
    start = time.time()
    
    # 1. Check eligibility (skip AI enrichment for speed)
    # Use a scheme that exists in the test data
    eligibility = await eligibility_svc.check_async(
        profile,
        scheme_id=None,  # Check all schemes
        skip_ai_enrichment=True
    )
    assert "results" in eligibility or "eligible" in eligibility
    
    # 2. Suggest opportunities
    opportunities = await opportunity_svc.suggest_async(profile, user_id="test_workflow")
    assert "eligible" in opportunities or "near_eligible" in opportunities
    
    # 3. Create application (use first eligible scheme if any)
    # For testing, just use a generic scheme ID
    application = application_svc.create(
        user_id="test_workflow",
        scheme_id="TEST_SCHEME",
        form_data={"name": "Test User"},
    )
    assert application["application_id"]
    
    # 4. Check status
    status = application_svc.get_status(application["application_id"])
    assert status is not None
    
    total_time = (time.time() - start) * 1000
    
    print(f"\n📊 Full Workflow Performance:")
    print(f"   Total time: {total_time:.1f}ms")
    print(f"   Target: <1000ms")
    print(f"   ✅ Workflow completed successfully")
    
    # Assert performance target
    assert total_time < 1000, f"Workflow took {total_time:.1f}ms, exceeds 1s target"


if __name__ == "__main__":
    # Run benchmarks
    pytest.main([__file__, "-v", "-s"])
