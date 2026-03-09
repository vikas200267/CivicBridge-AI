@echo off
echo Starting CivicBridge AI Backend Server...
echo.
echo Server will be available at: http://localhost:8000
echo Frontend (Rural UI): http://localhost:8000/rural
echo API Documentation: http://localhost:8000/docs
echo.
echo Press CTRL+C to stop the server
echo.

python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
