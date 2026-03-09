"""Quick backend connectivity test"""
import sys
import os

# Add app to path
sys.path.insert(0, os.path.dirname(__file__))

try:
    print("Testing imports...")
    from app.main import app
    from app.api.routes import router
    from app.domain.eligibility_engine import load_schemes
    
    print("✓ All imports successful")
    
    print("\nTesting schemes loading...")
    schemes = load_schemes()
    print(f"✓ Loaded {len(schemes)} schemes")
    
    print("\nTesting FastAPI app...")
    print(f"✓ App title: {app.title}")
    print(f"✓ App version: {app.version}")
    
    print("\n✅ Backend is ready!")
    print("\nAvailable endpoints:")
    for route in app.routes:
        if hasattr(route, 'methods') and hasattr(route, 'path'):
            methods = ', '.join(route.methods)
            print(f"  {methods:10} {route.path}")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
