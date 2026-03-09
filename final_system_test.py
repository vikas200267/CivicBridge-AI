"""Comprehensive system test for CivicBridge"""
import requests
import json
import time

API_BASE = "http://localhost:8000"

def print_header(text):
    print(f"\n{'='*70}")
    print(f"  {text}")
    print(f"{'='*70}")

def test_api_endpoint(name, method, path, data=None):
    """Test an API endpoint"""
    try:
        if method == "GET":
            r = requests.get(f"{API_BASE}{path}", timeout=5)
        else:
            r = requests.post(f"{API_BASE}{path}", json=data, timeout=5)
        
        success = r.status_code < 400
        status_icon = "✅" if success else "❌"
        print(f"{status_icon} {name}: {r.status_code}")
        return success
    except Exception as e:
        print(f"❌ {name}: ERROR - {str(e)[:50]}")
        return False

def test_frontend_file(name, path):
    """Test frontend file serving"""
    try:
        r = requests.get(f"{API_BASE}{path}", timeout=5)
        success = r.status_code == 200
        status_icon = "✅" if success else "❌"
        size = len(r.content) if success else 0
        print(f"{status_icon} {name}: {r.status_code} ({size} bytes)")
        return success
    except Exception as e:
        print(f"❌ {name}: ERROR")
        return False

def main():
    print_header("🧪 CIVICBRIDGE COMPLETE SYSTEM TEST")
    
    results = {"passed": 0, "failed": 0}
    
    # Backend API Tests
    print_header("📡 Backend API Endpoints")
    
    tests = [
        ("Health Check", "GET", "/health", None),
        ("List Schemes", "GET", "/api/schemes", None),
        ("Check Eligibility", "POST", "/check-eligibility", {
            "user_profile": {"age": 25, "income": "low", "education": "graduate"}
        }),
        ("Suggest Opportunities", "POST", "/suggest-opportunities", {
            "user_profile": {"age": 30, "income": "medium", "education": "12th"}
        }),
        ("Create Application", "POST", "/apply", {
            "user_id": "test_user",
            "scheme_id": "SCH001",
            "form_data": {"name": "Test", "phone": "9876543210"},
            "consent": True
        }),
    ]
    
    for name, method, path, data in tests:
        if test_api_endpoint(name, method, path, data):
            results["passed"] += 1
        else:
            results["failed"] += 1
    
    # Frontend Tests
    print_header("🎨 Frontend Files")
    
    frontend_tests = [
        ("Rural UI HTML", "/rural"),
        ("Rural UI v2 HTML", "/rural_v2.html"),
        ("Rural JavaScript", "/rural.js"),
        ("Rural CSS", "/rural.css"),
        ("Main App HTML", "/"),
    ]
    
    for name, path in frontend_tests:
        if test_frontend_file(name, path):
            results["passed"] += 1
        else:
            results["failed"] += 1
    
    # Summary
    print_header("📊 TEST RESULTS")
    total = results["passed"] + results["failed"]
    success_rate = (results["passed"] / total * 100) if total > 0 else 0
    
    print(f"\n  Total Tests:    {total}")
    print(f"  ✅ Passed:      {results['passed']}")
    print(f"  ❌ Failed:      {results['failed']}")
    print(f"  Success Rate:   {success_rate:.1f}%")
    
    if results["failed"] == 0:
        print("\n  🎉 ALL TESTS PASSED!")
    
    print_header("🌐 Access the Application")
    print(f"\n  Frontend (Rural UI):  {API_BASE}/rural")
    print(f"  Frontend (Main):      {API_BASE}/")
    print(f"  API Documentation:    {API_BASE}/docs")
    print(f"  Health Check:         {API_BASE}/health")
    print()

if __name__ == "__main__":
    main()
