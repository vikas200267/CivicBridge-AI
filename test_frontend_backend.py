"""Test frontend-backend connectivity"""
import requests
import json
import time

API_BASE = "http://localhost:8000"

def test_endpoint(method, path, data=None, description=""):
    """Test a single endpoint"""
    print(f"\n{'='*60}")
    print(f"Testing: {description}")
    print(f"{method} {path}")
    print(f"{'='*60}")
    
    try:
        if method == "GET":
            response = requests.get(f"{API_BASE}{path}", timeout=5)
        elif method == "POST":
            response = requests.post(
                f"{API_BASE}{path}",
                json=data,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
        
        print(f"Status: {response.status_code}")
        
        if response.status_code < 400:
            result = response.json()
            print(f"✅ SUCCESS")
            print(f"Response: {json.dumps(result, indent=2)[:500]}...")
            return True
        else:
            print(f"❌ FAILED")
            print(f"Error: {response.text[:200]}")
            return False
            
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return False

def main():
    print("\n" + "="*60)
    print("🧪 CivicBridge Frontend-Backend Integration Tests")
    print("="*60)
    
    # Wait for server to be ready
    print("\n⏳ Waiting for server to be ready...")
    time.sleep(2)
    
    results = []
    
    # Test 1: Health check
    results.append(test_endpoint(
        "GET", "/health",
        description="Health Check"
    ))
    
    # Test 2: List schemes
    results.append(test_endpoint(
        "GET", "/api/schemes",
        description="List All Schemes"
    ))
    
    # Test 3: Check eligibility
    results.append(test_endpoint(
        "POST", "/check-eligibility",
        data={
            "user_profile": {
                "age": 25,
                "income": "low",
                "education": "graduate",
                "state": "Karnataka"
            }
        },
        description="Check Eligibility"
    ))
    
    # Test 4: Suggest opportunities
    results.append(test_endpoint(
        "POST", "/suggest-opportunities",
        data={
            "user_profile": {
                "age": 30,
                "income": "medium",
                "education": "12th",
                "state": "Tamil Nadu"
            }
        },
        description="Suggest Opportunities"
    ))
    
    # Test 5: Create application
    results.append(test_endpoint(
        "POST", "/apply",
        data={
            "user_id": "test_user_123",
            "scheme_id": "SCH001",
            "form_data": {
                "name": "Test User",
                "phone": "9876543210"
            },
            "consent": True
        },
        description="Create Application"
    ))
    
    # Test 6: System health
    results.append(test_endpoint(
        "GET", "/system/health",
        description="System Health Check"
    ))
    
    # Summary
    print("\n" + "="*60)
    print("📊 TEST SUMMARY")
    print("="*60)
    passed = sum(results)
    total = len(results)
    print(f"Passed: {passed}/{total}")
    print(f"Success Rate: {(passed/total)*100:.1f}%")
    
    if passed == total:
        print("\n✅ ALL TESTS PASSED! Frontend-Backend connectivity is working perfectly!")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Check the logs above.")
    
    print("\n" + "="*60)
    print("🌐 Access Points:")
    print("="*60)
    print(f"Frontend (Rural UI): http://localhost:8000/rural")
    print(f"Frontend (Main):     http://localhost:8000/")
    print(f"API Documentation:   http://localhost:8000/docs")
    print(f"Health Check:        http://localhost:8000/health")
    print("="*60)

if __name__ == "__main__":
    main()
