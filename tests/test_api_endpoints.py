#!/usr/bin/env python3
"""
Comprehensive API Endpoint Test
Tests all CivicBridge AI endpoints with real requests
"""
import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def test_health():
    """Test health endpoint"""
    print("\n=== Testing /health ===")
    try:
        response = requests.get(f"{BASE_URL}/health")
        print(f"✅ Status: {response.status_code}")
        print(f"✅ Response: {response.json()}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_auth():
    """Test authentication endpoints"""
    print("\n=== Testing /auth/token ===")
    try:
        response = requests.post(
            f"{BASE_URL}/auth/token",
            json={"user_id": "test_user", "role": "citizen"}
        )
        print(f"✅ Status: {response.status_code}")
        data = response.json()
        print(f"✅ Access Token: {data['access_token'][:50]}...")
        return response.status_code == 200, data['access_token']
    except Exception as e:
        print(f"❌ Error: {e}")
        return False, None

def test_schemes(token):
    """Test schemes listing"""
    print("\n=== Testing /api/schemes ===")
    try:
        response = requests.get(f"{BASE_URL}/api/schemes")
        print(f"✅ Status: {response.status_code}")
        schemes = response.json()
        print(f"✅ Schemes Found: {len(schemes)}")
        for scheme in schemes:
            print(f"   - {scheme['name']}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_eligibility(token):
    """Test eligibility check"""
    print("\n=== Testing /check-eligibility ===")
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(
            f"{BASE_URL}/check-eligibility",
            headers=headers,
            json={
                "user_profile": {
                    "age": 20,
                    "income": 50000,
                    "education": "12th_pass",
                    "category": "SC",
                    "state": "Maharashtra"
                },
                "scheme_id": "SCH001"
            }
        )
        print(f"✅ Status: {response.status_code}")
        result = response.json()
        print(f"✅ Eligible: {result.get('eligible')}")
        print(f"✅ Matched: {result.get('matched')}")
        print(f"✅ Missing: {result.get('missing')}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_opportunities(token):
    """Test opportunity radar"""
    print("\n=== Testing /suggest-opportunities ===")
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(
            f"{BASE_URL}/suggest-opportunities",
            headers=headers,
            json={
                "user_profile": {
                    "age": 22,
                    "income": 100000,
                    "education": "graduate",
                    "state": "Karnataka"
                }
            }
        )
        print(f"✅ Status: {response.status_code}")
        result = response.json()
        print(f"✅ Eligible: {len(result.get('eligible', []))}")
        print(f"✅ Near Eligible: {len(result.get('near_eligible', []))}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_apply(token):
    """Test application submission"""
    print("\n=== Testing /apply ===")
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(
            f"{BASE_URL}/apply",
            headers=headers,
            json={
                "user_id": "test_user",
                "scheme_id": "SCH001",
                "form_data": {"name": "Test User", "phone": "1234567890"},
                "consent": True
            }
        )
        print(f"✅ Status: {response.status_code}")
        result = response.json()
        print(f"✅ Application ID: {result.get('application_id')}")
        print(f"✅ Status: {result.get('status')}")
        return response.status_code == 200, result.get('application_id')
    except Exception as e:
        print(f"❌ Error: {e}")
        return False, None

def test_status(token, app_id):
    """Test application status tracking"""
    print("\n=== Testing /status/{id} ===")
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(
            f"{BASE_URL}/status/{app_id}",
            headers=headers
        )
        print(f"✅ Status: {response.status_code}")
        result = response.json()
        print(f"✅ Application Status: {result.get('status')}")
        print(f"✅ Timeline Entries: {len(result.get('timeline', []))}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_translate(token):
    """Test policy translation"""
    print("\n=== Testing /translate ===")
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(
            f"{BASE_URL}/translate",
            headers=headers,
            json={
                "policy_text": "The Government hereby mandates compliance with Section 12(1)(c).",
                "target_language": "en"
            }
        )
        print(f"✅ Status: {response.status_code}")
        result = response.json()
        print(f"✅ Simplified: {result.get('simplified_text', '')[:100]}...")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_sync_status(token):
    """Test sync status"""
    print("\n=== Testing /sync/status ===")
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(
            f"{BASE_URL}/sync/status",
            headers=headers
        )
        print(f"✅ Status: {response.status_code}")
        result = response.json()
        print(f"✅ Pending: {result.get('pending_count')}")
        print(f"✅ Failed: {result.get('failed_count')}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("CivicBridge AI - API Endpoint Test")
    print("=" * 60)
    
    results = {}
    
    # Test health
    results["Health"] = test_health()
    
    # Test auth and get token
    auth_result, token = test_auth()
    results["Authentication"] = auth_result
    
    if token:
        # Test protected endpoints
        results["Schemes"] = test_schemes(token)
        results["Eligibility"] = test_eligibility(token)
        results["Opportunities"] = test_opportunities(token)
        
        apply_result, app_id = test_apply(token)
        results["Apply"] = apply_result
        
        if app_id:
            results["Status"] = test_status(token, app_id)
        
        results["Translate"] = test_translate(token)
        results["Sync Status"] = test_sync_status(token)
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    for endpoint, status in results.items():
        status_icon = "✅" if status else "❌"
        print(f"{status_icon} {endpoint}: {'PASS' if status else 'FAIL'}")
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    
    print(f"\nTotal: {passed}/{total} endpoints operational")
    
    if passed == total:
        print("\n✅ ALL API ENDPOINTS OPERATIONAL")
    else:
        print(f"\n⚠️  {total - passed} endpoint(s) need attention")
