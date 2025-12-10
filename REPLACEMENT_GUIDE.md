# 🔄 HOW TO REPLACE YOUR OLD PROJECT

## Quick Replacement (3 Steps)

### Step 1: Backup Your Old Project
```bash
cd /path/to/your/old/cti-api
cd ..
mv cti-api cti-api-backup
```

### Step 2: Extract This Project
```bash
# Unzip this file
unzip clearcom-ti-platform.zip

# Rename to your project name (if needed)
mv clearcom-ti-platform cti-api
cd cti-api
```

### Step 3: Deploy to Render
```bash
# If you have Git already set up
git add .
git commit -m "ClearCom production platform"
git push

# If starting fresh
git init
git add .
git commit -m "Initial ClearCom platform"
git remote add origin YOUR_GITHUB_REPO_URL
git push -u origin main
```

---

## What's Included in This ZIP

### Main Files:
✅ **main.py** - ClearCom backend (was main_clearcom.py)
✅ **index.html** - ClearCom web interface (was index_clearcom.html)
✅ **requirements.txt** - Python dependencies
✅ **.gitignore** - Git ignore file

### Documentation:
✅ **README.md** - Complete documentation
✅ **DEPLOYMENT_PLAN.md** - Step-by-step deployment
✅ **QUICK_START.md** - Quick reference guide
✅ **REPLACEMENT_GUIDE.md** - This file

---

## Test Locally Before Deploying

```bash
# Install dependencies
pip install -r requirements.txt --break-system-packages

# Run locally
python main.py

# Open browser
http://localhost:8000
```

Should see: "🛡️ ClearCom Threat Intelligence Platform"

---

## Deploy to Render

### Option A: Update Existing Render App
1. Push to GitHub (Step 3 above)
2. Render auto-deploys (wait 2 minutes)
3. Test: https://cti-api-9l6b.onrender.com/

### Option B: New Render App
1. Create new Web Service on Render
2. Connect to your GitHub repo
3. Settings:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port 8000`
4. Deploy!

---

## Important Notes

### Database File:
- Database file `clearcom_ti_platform.db` is created automatically on first run
- Contains organizations and API keys
- **Demo API key:** `clearcom-demo-key-2025`

### Admin Password:
- Default: `clearcom-admin-2025`
- ⚠️ **CHANGE THIS in production!**
- Edit in `main.py`, line 72

### API Base URL:
- Local: `http://localhost:8000`
- Production: `https://your-app.onrender.com`

---

## File Structure

```
clearcom-ti-platform/
├── main.py                  # Backend (FastAPI)
├── index.html               # Frontend (Web UI)
├── requirements.txt         # Dependencies
├── .gitignore              # Git ignore
├── README.md               # Full documentation
├── DEPLOYMENT_PLAN.md      # Deployment guide
├── QUICK_START.md          # Quick reference
└── REPLACEMENT_GUIDE.md    # This file
```

---

## Verify Deployment Success

### 1. Check Health Endpoint
```bash
curl https://your-app.onrender.com/
```

Should return:
```json
{
  "status": "operational",
  "platform": "ClearCom Threat Intelligence Platform",
  "licensed_to": "ClearCom Kenya Ltd",
  ...
}
```

### 2. Test Web Interface
Open browser: `https://your-app.onrender.com/`

Should see beautiful ClearCom-branded interface

### 3. Test API
```bash
curl -X GET "https://your-app.onrender.com/api/email-security/check-url?url=https://google.com" \
  -H "Authorization: Bearer clearcom-demo-key-2025"
```

---

## Troubleshooting

### "ModuleNotFoundError"
```bash
pip install -r requirements.txt --break-system-packages
```

### "Port already in use"
```bash
# Kill existing process
pkill -f uvicorn
# Or use different port
python main.py --port 8001
```

### Database Issues
```bash
# Delete and recreate database
rm clearcom_ti_platform.db
python main.py  # Will recreate automatically
```

---

## Next Steps After Deployment

1. ✅ Test all endpoints work
2. ✅ Change admin password (line 72 in main.py)
3. ✅ Practice demo with phishing URLs
4. ✅ Schedule ClearCom meeting
5. ✅ Present and get contract!

---

## Support

**Questions?**
- Check README.md for full documentation
- Check DEPLOYMENT_PLAN.md for step-by-step guide
- Check QUICK_START.md for quick reference

---

**Status: Ready to Replace and Deploy! 🚀**
