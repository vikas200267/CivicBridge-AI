"""Start the CivicBridge backend server"""
import uvicorn
import os

if __name__ == "__main__":
    print("🚀 Starting CivicBridge AI Backend Server...")
    print("📍 Server will be available at: http://localhost:8000")
    print("📱 Frontend (Rural UI): http://localhost:8000/rural")
    print("🔧 API Documentation: http://localhost:8000/docs")
    print("\n⏹️  Press CTRL+C to stop the server\n")
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
