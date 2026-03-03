"""
CivicBridge AI — Event-Driven Opportunity Radar Demo
Demonstrates the proactive, event-driven opportunity recomputation system.
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.infrastructure.db.sqlite_repository import SQLiteRepository
from app.infrastructure.events.event_bus import get_event_bus
from app.services.opportunity_service import OpportunityService
import tempfile


def demo_event_driven_opportunities():
    """Demonstrate event-driven opportunity recomputation."""
    
    print("=" * 70)
    print("CivicBridge AI — Event-Driven Opportunity Radar Demo")
    print("=" * 70)
    print()
    
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        # Initialize components
        repo = SQLiteRepository(db_path)
        event_bus = get_event_bus()
        service = OpportunityService(repository=repo, event_bus=event_bus)
        
        print("✓ Initialized repository, event bus, and opportunity service")
        print()
        
        # Scenario 1: Initial profile - user is young and low income
        print("📋 Scenario 1: Initial Profile")
        print("-" * 70)
        user_id = "user_demo_123"
        initial_profile = {
            "age": 20,
            "income": 45000,
            "education": "high_school",
            "state": "Karnataka",
        }
        
        print(f"User Profile: {initial_profile}")
        print()
        
        # Trigger recomputation
        print("🔄 Triggering opportunity recomputation...")
        result = service.recompute_for_user(user_id, initial_profile)
        
        print(f"✓ Recomputation complete!")
        print(f"  - Eligible schemes: {result['eligible_count']}")
        print(f"  - Near-eligible schemes: {result['near_eligible_count']}")
        print(f"  - Ineligible schemes: {result['ineligible_count']}")
        print()
        
        # Retrieve cached results
        print("📖 Retrieving cached opportunities...")
        cached = service.get_cached_opportunities(user_id)
        
        if cached:
            print(f"✓ Found cached results (computed at: {cached.get('computed_at')})")
            print(f"  - Eligible: {len(cached['eligible'])} schemes")
            print(f"  - Near-eligible: {len(cached['near_eligible'])} schemes")
            print(f"  - Ineligible: {len(cached['ineligible'])} schemes")
            
            if cached['eligible']:
                print("\n  Eligible schemes:")
                for opp in cached['eligible']:
                    print(f"    • {opp['scheme_name']} (gap_score: {opp['gap_score']})")
            
            if cached['near_eligible']:
                print("\n  Near-eligible schemes:")
                for opp in cached['near_eligible'][:3]:  # Show top 3
                    print(f"    • {opp['scheme_name']} (gap_score: {opp['gap_score']}, missing: {opp['missing']})")
        print()
        
        # Scenario 2: Profile update - user completes bachelor's degree
        print("📋 Scenario 2: Profile Update (Education Improved)")
        print("-" * 70)
        updated_profile = {
            **initial_profile,
            "education": "bachelor",
        }
        
        print(f"Updated Profile: education changed from 'high_school' to 'bachelor'")
        print()
        
        # Simulate PROFILE_UPDATED event
        print("📢 Publishing PROFILE_UPDATED event...")
        event_bus.publish(
            "PROFILE_UPDATED",
            {
                "user_id": user_id,
                "user_profile": updated_profile,
                "_repository": repo,
                "_event_bus": event_bus,
            },
            origin="system",
        )
        
        print("✓ Event published - automatic recomputation triggered!")
        print()
        
        # Check updated cache
        print("📖 Retrieving updated cached opportunities...")
        updated_cached = service.get_cached_opportunities(user_id)
        
        if updated_cached:
            print(f"✓ Found updated results (computed at: {updated_cached.get('computed_at')})")
            print(f"  - Eligible: {len(updated_cached['eligible'])} schemes")
            print(f"  - Near-eligible: {len(updated_cached['near_eligible'])} schemes")
            
            # Show changes
            old_eligible = len(cached['eligible'])
            new_eligible = len(updated_cached['eligible'])
            if new_eligible > old_eligible:
                print(f"\n  🎉 New opportunities unlocked! (+{new_eligible - old_eligible} eligible schemes)")
        print()
        
        # Scenario 3: New scheme added
        print("📋 Scenario 3: New Scheme Added")
        print("-" * 70)
        print("📢 Publishing SCHEME_ADDED event...")
        event_bus.publish(
            "SCHEME_ADDED",
            {
                "scheme_id": "SCH_NEW_001",
                "scheme_name": "Digital Skills Training 2024",
            },
            origin="system",
        )
        
        print("✓ Event published - would trigger recomputation for all active users")
        print("  (In production: Step Functions orchestrates batch processing)")
        print()
        
        # Scenario 4: Crisis mode activation
        print("📋 Scenario 4: Crisis Mode Activation")
        print("-" * 70)
        print("📢 Publishing CRISIS_ACTIVATED event...")
        event_bus.publish(
            "CRISIS_ACTIVATED",
            {
                "region": "Karnataka",
                "crisis_type": "flood",
            },
            origin="crisis_service",
        )
        
        print("✓ Event published - would trigger priority recomputation")
        print("  (Emergency schemes prioritized, high-priority notifications sent)")
        print()
        
        # Scenario 5: Demonstrate emergency prioritization
        print("📋 Scenario 5: Emergency Scheme Prioritization")
        print("-" * 70)
        print("🔄 Recomputing with emergency prioritization...")
        
        emergency_result = service.recompute_for_user(
            user_id,
            updated_profile,
            prioritize_emergency=True
        )
        
        print(f"✓ Emergency recomputation complete!")
        print(f"  - Emergency eligible schemes: {emergency_result['eligible_count']}")
        print(f"  - Emergency near-eligible schemes: {emergency_result['near_eligible_count']}")
        print()
        
        # Summary
        print("=" * 70)
        print("✅ Demo Complete!")
        print("=" * 70)
        print()
        print("Key Features Demonstrated:")
        print("  ✓ Event-driven recomputation (PROFILE_UPDATED)")
        print("  ✓ Cached opportunity retrieval (read layer separation)")
        print("  ✓ Automatic notification triggers (OPPORTUNITY_RECOMPUTED)")
        print("  ✓ Scheme addition events (SCHEME_ADDED)")
        print("  ✓ Crisis mode activation (CRISIS_ACTIVATED)")
        print("  ✓ Emergency scheme prioritization")
        print()
        print("Architecture Benefits:")
        print("  • Proactive opportunity detection")
        print("  • Separation of compute and read layers")
        print("  • Event-driven, loosely coupled design")
        print("  • Ready for AWS Step Functions orchestration")
        print("  • Scalable to millions of users")
        print()
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)
            print(f"🧹 Cleaned up temporary database: {db_path}")


if __name__ == "__main__":
    demo_event_driven_opportunities()
