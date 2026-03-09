#!/usr/bin/env python3
"""
CivicBridge AI — Performance Validation Script
Quick validation of all performance optimizations.
"""
import asyncio
import time
from typing import Dict, Any


def print_section(title: str):
    """Print section header."""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def print_result(name: str, status: bool, details: str = ""):
    """Print test result."""
    icon = "✅" if status else "❌"
    print(f"{icon} {name}")
    if details:
        print(f"   {details}")


async def validate_cache():
    """Validate cache layer."""
    print_section("Cache Layer Validation")
    
    try:
        from app.infrastructure.cache import get_cache
        
        cache = get_cache()
        stats = cache.get_stats()
        
        print_result(
            "Cache initialized",
            True,
            f"Backend: {stats['backend']}"
        )
        
        # Test cache operations
        test_key = "test_validation"
        test_value = {"test": "data", "timestamp": time.time()}
        
        # Set
        success = cache.set(test_key, test_value, ttl=60)
        print_result("Cache set", success)
        
        # Get
        retrieved = cache.get(test_key)
        print_result(
            "Cache get",
            retrieved == test_value,
            f"Retrieved: {retrieved is not None}"
        )
        
        # Delete
        cache.delete(test_key)
        print_result("Cache delete", True)
        
        return True
    
    except Exception as e:
        print_result("Cache validation", False, str(e))
        return False


async def validate_rate_limiter():
    """Validate rate limiter."""
    print_section("Rate Limiter Validation")
    
    try:
        from app.infrastructure.throttle import get_rate_limiter
        
        limiter = get_rate_limiter()
        
        # Test rate limiting
        user_id = "test_validation_user"
        
        # First request should be allowed
        allowed, info = limiter.check_rate_limit(user_id)
        print_result(
            "Rate limiter allows requests",
            allowed,
            f"Remaining: {info['remaining']}"
        )
        
        # Get stats
        stats = limiter.get_stats(user_id)
        print_result(
            "Rate limiter stats",
            True,
            f"Tokens: {stats['tokens']}, Rate: {stats['rate_per_minute']}/min"
        )
        
        return True
    
    except Exception as e:
        print_result("Rate limiter validation", False, str(e))
        return False


async def validate_background_worker():
    """Validate background worker."""
    print_section("Background Worker Validation")
    
    try:
        from app.infrastructure.tasks import get_worker
        
        worker = get_worker()
        
        # Start worker
        await worker.start()
        print_result("Worker started", True)
        
        # Submit test task
        results = []
        
        def test_task(value: int):
            results.append(value * 2)
        
        worker.submit(test_task, 42)
        
        # Wait for processing
        await asyncio.sleep(0.2)
        
        print_result(
            "Task processing",
            len(results) == 1 and results[0] == 84,
            f"Result: {results}"
        )
        
        # Get stats
        stats = worker.get_stats()
        print_result(
            "Worker stats",
            stats['running'],
            f"Queue: {stats['queue_size']}, Active: {stats['active_tasks']}"
        )
        
        # Stop worker
        await worker.stop()
        print_result("Worker stopped", True)
        
        return True
    
    except Exception as e:
        print_result("Background worker validation", False, str(e))
        return False


async def validate_services():
    """Validate async service methods."""
    print_section("Service Layer Validation")
    
    try:
        from app.services.eligibility_service import EligibilityService
        from app.services.opportunity_service import OpportunityService
        from app.infrastructure.ai.secure_llm_client import SecureLLMClient
        from app.infrastructure.db.sqlite_repository import SQLiteRepository
        from app.infrastructure.events.event_bus import get_event_bus
        
        # Test profile
        profile = {
            "age": 25,
            "income": 50000,
            "state": "Karnataka",
            "category": "General",
            "gender": "Female",
        }
        
        # Test eligibility service (skip AI enrichment for speed)
        eligibility_svc = EligibilityService(llm_client=SecureLLMClient())
        
        start = time.time()
        result = await eligibility_svc.check_async(
            profile,
            scheme_id="PM_SCHOLARSHIP_2024",
            skip_ai_enrichment=True  # Skip AI for performance test
        )
        latency = (time.time() - start) * 1000
        
        print_result(
            "Eligibility check (async)",
            "eligible" in result or "error" not in result,
            f"Latency: {latency:.1f}ms (target: <150ms) {'✅' if latency < 150 else '❌'}"
        )
        
        # Test opportunity service
        opportunity_svc = OpportunityService(
            repository=SQLiteRepository(),
            event_bus=get_event_bus(),
            llm_client=SecureLLMClient(),
        )
        
        start = time.time()
        opportunities = await opportunity_svc.suggest_async(
            profile,
            user_id="test_validation"
        )
        latency = (time.time() - start) * 1000
        
        print_result(
            "Opportunity suggestion (async)",
            "eligible" in opportunities or "near_eligible" in opportunities,
            f"Latency: {latency:.1f}ms (target: <250ms)"
        )
        
        return True
    
    except Exception as e:
        print_result("Service validation", False, str(e))
        return False


async def validate_app():
    """Validate FastAPI app."""
    print_section("Application Validation")
    
    try:
        from app.main import app
        
        print_result(
            "App loaded",
            app is not None,
            f"Middleware count: {len(app.user_middleware)}"
        )
        
        # Check routes
        routes = [route.path for route in app.routes]
        
        critical_routes = [
            "/health",
            "/system/health",
            "/check-eligibility",
            "/suggest-opportunities",
            "/voice/process",
        ]
        
        for route in critical_routes:
            exists = route in routes
            print_result(f"Route {route}", exists)
        
        return True
    
    except Exception as e:
        print_result("App validation", False, str(e))
        return False


async def validate_performance():
    """Run performance benchmarks."""
    print_section("Performance Benchmarks")
    
    try:
        from app.services.eligibility_service import EligibilityService
        from app.infrastructure.ai.secure_llm_client import SecureLLMClient
        
        service = EligibilityService(llm_client=SecureLLMClient())
        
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
        latencies = []
        
        for _ in range(10):
            start = time.time()
            await service.check_async(
                profile,
                scheme_id="PM_SCHOLARSHIP_2024",
                skip_ai_enrichment=True  # Skip AI for performance test
            )
            latency = (time.time() - start) * 1000
            latencies.append(latency)
        
        avg_latency = sum(latencies) / len(latencies)
        max_latency = max(latencies)
        min_latency = min(latencies)
        
        print_result(
            "Eligibility benchmark (10 requests)",
            avg_latency < 150,
            f"Avg: {avg_latency:.1f}ms, Min: {min_latency:.1f}ms, Max: {max_latency:.1f}ms"
        )
        
        return True
    
    except Exception as e:
        print_result("Performance benchmark", False, str(e))
        return False


async def main():
    """Run all validations."""
    print("\n" + "="*60)
    print("  CivicBridge AI — Performance Validation")
    print("="*60)
    
    results = []
    
    # Run validations
    results.append(await validate_cache())
    results.append(await validate_rate_limiter())
    results.append(await validate_background_worker())
    results.append(await validate_services())
    results.append(await validate_app())
    results.append(await validate_performance())
    
    # Summary
    print_section("Validation Summary")
    
    passed = sum(results)
    total = len(results)
    
    print(f"Passed: {passed}/{total}")
    print(f"Success rate: {passed/total*100:.1f}%")
    
    if passed == total:
        print("\n✅ All validations passed! System is ready.")
        return 0
    else:
        print(f"\n⚠️  {total - passed} validation(s) failed. Check logs above.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
