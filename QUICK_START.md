# 🚀 CivicBridge AI - Quick Start Guide

## ✅ System is Running!

Your CivicBridge AI application is now live and fully operational.

---

## 🌐 Access the Application

### 🎯 Main Interfaces

**Rural-Friendly Interface (Recommended)**
```
http://localhost:8000/rural
```
- Voice-first design
- Multilingual support (5 languages)
- Simple, intuitive UI
- Optimized for low-bandwidth

**Developer Interface**
```
http://localhost:8000/
```
- Full-featured web app
- Advanced controls
- Admin features

**API Documentation**
```
http://localhost:8000/docs
```
- Interactive Swagger UI
- Test endpoints directly
- View request/response schemas

---

## 🎨 Features to Try

### 1. Language Switching
- Click any language button at the top
- Supports: Hindi, English, Tamil, Kannada, Telugu
- UI updates instantly

### 2. Check Eligibility
1. Click "पात्रता जांचें" (Check Eligibility)
2. Enter your age
3. Select income level
4. Select education level
5. Select state
6. View eligible schemes!

### 3. Browse Schemes
- Click "योजनाएं खोजें" (Find Schemes)
- View all available government schemes
- See descriptions in your language

### 4. Apply for Schemes
1. Click "आवेदन करें" (Apply)
2. Select a scheme
3. Fill in personal details
4. Provide consent
5. Submit application
6. Get application ID

### 5. Track Application
1. Click "आवेदन ट्रैक करें" (Track Application)
2. Enter your application ID
3. View status

---

## 🧪 Test the API

### Using curl (Command Line)

**Health Check:**
```bash
curl http://localhost:8000/health
```

**List All Schemes:**
```bash
curl http://localhost:8000/api/schemes
```

**Check Eligibility:**
```bash
curl -X POST http://localhost:8000/check-eligibility \
  -H "Content-Type: application/json" \
  -d '{
    "user_profile": {
      "age": 25,
      "income": "low",
      "education": "graduate",
      "state": "Karnataka"
    }
  }'
```

**Create Application:**
```bash
curl -X POST http://localhost:8000/apply \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test_user_123",
    "scheme_id": "SCH001",
    "form_data": {
      "name": "Test User",
      "phone": "9876543210"
    },
    "consent": true
  }'
```

### Using Python

```python
import requests

# Check eligibility
response = requests.post(
    "http://localhost:8000/check-eligibility",
    json={
        "user_profile": {
            "age": 25,
            "income": "low",
            "education": "graduate"
        }
    }
)
print(response.json())
```

---

## 🛠️ Server Management

### Check Server Status
The server is currently running in the background.

### View Server Logs
Check the terminal/console where you started the server.

### Stop the Server
Press `CTRL+C` in the terminal where the server is running.

### Restart the Server
```bash
# Windows
run_server.bat

# Or using Python directly
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 📊 Available Schemes

Currently loaded schemes:

1. **SCH001 - National Merit Scholarship**
   - For meritorious students from economically weaker sections
   - Category: Scholarship

2. **SCH002 - Skill India Training Program**
   - Free skill training for unemployed youth
   - Category: Skill Development

3. **SCH003 - Emergency Flood Relief**
   - Aid for flood-affected families
   - Category: Crisis Relief

---

## 🎯 Sample Test Data

### Test User Profile 1 (Eligible for Scholarship)
```json
{
  "age": 20,
  "income": "low",
  "education": "graduate",
  "state": "Karnataka"
}
```

### Test User Profile 2 (Eligible for Skill Training)
```json
{
  "age": 25,
  "income": "medium",
  "education": "10th",
  "state": "Tamil Nadu"
}
```

### Test User Profile 3 (Crisis Relief)
```json
{
  "age": 35,
  "income": "low",
  "education": "8th",
  "state": "Kerala",
  "crisis_affected": true
}
```

---

## 🔍 Troubleshooting

### Server Not Responding
1. Check if server is running: `curl http://localhost:8000/health`
2. Check for port conflicts (port 8000)
3. Restart the server

### Frontend Not Loading
1. Clear browser cache
2. Try incognito/private mode
3. Check browser console for errors

### API Errors
1. Check request format matches documentation
2. Verify Content-Type header is set
3. Check server logs for details

---

## 📱 Mobile Testing

The rural interface is optimized for mobile devices:

1. Open http://localhost:8000/rural on your phone
2. Or use browser dev tools to simulate mobile
3. Test touch interactions and responsive design

---

## 🎉 Success Indicators

✅ Server running on port 8000  
✅ All 10 system tests passed  
✅ Frontend files serving correctly  
✅ API endpoints responding  
✅ Database connected  
✅ Schemes loaded  

---

## 📞 Support

For issues or questions:
- Check SYSTEM_STATUS.md for detailed status
- Review server logs for errors
- Check API documentation at /docs

---

**Enjoy using CivicBridge AI! 🏛️**
