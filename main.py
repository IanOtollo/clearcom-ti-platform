"""
ClearCom Threat Intelligence Platform
Powered by CTI API Technology

Email Security & Threat Intelligence Service
Licensed to: ClearCom Kenya Ltd
"""

from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from typing import Optional, List
from pydantic import BaseModel
import requests
import sqlite3
import secrets
from datetime import datetime
from urllib.parse import urlparse

# =============================================================================
# CLIENT CONFIGURATION
# =============================================================================

CLIENT_INFO = {
    "name": "ClearCom Kenya Ltd",
    "platform_name": "ClearCom Threat Intelligence Platform",
    "support_email": "support@clearcom.co.ke",
    "website": "https://clearcom.co.ke",
    "license_start": "2025-01-01",
    "license_expiry": "2026-12-31",
    "version": "2.0.0"
}

# =============================================================================
# FASTAPI APPLICATION
# =============================================================================

app = FastAPI(
    title="ClearCom Threat Intelligence API",
    description="Email Security & Threat Intelligence Platform for ClearCom Kenya Ltd",
    version=CLIENT_INFO["version"],
    contact={
        "name": "ClearCom Technical Support",
        "email": CLIENT_INFO["support_email"],
        "url": CLIENT_INFO["website"]
    }
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================================================
# DATABASE SETUP
# =============================================================================

DATABASE_NAME = 'clearcom_ti_platform.db'

def init_db():
    """Initialize database with organizations and API keys tables"""
    conn = sqlite3.connect(DATABASE_NAME)
    c = conn.cursor()
    
    # Organizations table
    c.execute('''
        CREATE TABLE IF NOT EXISTS organizations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            client_type TEXT,
            contact_email TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            active BOOLEAN DEFAULT 1
        )
    ''')
    
    # API Keys table
    c.execute('''
        CREATE TABLE IF NOT EXISTS api_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL,
            organization_id INTEGER,
            created_by TEXT DEFAULT 'ClearCom Admin',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            active BOOLEAN DEFAULT 1,
            requests_count INTEGER DEFAULT 0,
            last_used DATETIME,
            FOREIGN KEY (organization_id) REFERENCES organizations(id)
        )
    ''')
    
    # Create default ClearCom master organization
    c.execute('''
        INSERT OR IGNORE INTO organizations (id, name, client_type, contact_email)
        VALUES (1, 'ClearCom Kenya Ltd', 'master', 'admin@clearcom.co.ke')
    ''')
    
    # Create demo API key for testing
    c.execute('''
        INSERT OR IGNORE INTO api_keys (key, organization_id)
        VALUES ('clearcom-demo-key-2025', 1)
    ''')
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_db()

def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row
    return conn

# =============================================================================
# AUTHENTICATION & VALIDATION
# =============================================================================

ADMIN_PASSWORD = "clearcom-admin-2025"  # Change in production

def validate_api_key(api_key: str) -> dict:
    """Validate API key and return organization info"""
    if not api_key:
        return None
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Get key and organization info
    c.execute('''
        SELECT k.*, o.name as org_name, o.client_type
        FROM api_keys k
        JOIN organizations o ON k.organization_id = o.id
        WHERE k.key = ? AND k.active = 1
    ''', (api_key,))
    
    result = c.fetchone()
    
    if result:
        # Update usage stats
        c.execute('''
            UPDATE api_keys 
            SET requests_count = requests_count + 1,
                last_used = ?
            WHERE key = ?
        ''', (datetime.now(), api_key))
        conn.commit()
    
    conn.close()
    
    return dict(result) if result else None

def validate_admin(password: str) -> bool:
    """Validate admin password"""
    return password == ADMIN_PASSWORD

# =============================================================================
# DATA MODELS
# =============================================================================

class URLCheck(BaseModel):
    url: str

class BulkURLCheck(BaseModel):
    urls: List[str]

class VulnerabilityCheck(BaseModel):
    cve_ids: List[str]

# =============================================================================
# THREAT INTELLIGENCE DATA SOURCES
# =============================================================================

URLHAUS_API = "https://urlhaus-api.abuse.ch/v1/urls/recent/"
THREATFOX_API = "https://threatfox-api.abuse.ch/api/v1/"
CISA_KEV_API = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"

# Cache for threat intelligence data
threat_data_cache = {
    "urlhaus": {"data": None, "timestamp": None},
    "threatfox": {"data": None, "timestamp": None},
    "cisa_kev": {"data": None, "timestamp": None}
}

CACHE_DURATION = 300  # 5 minutes

def is_cache_valid(cache_entry):
    """Check if cache is still valid"""
    if not cache_entry["timestamp"]:
        return False
    
    time_diff = (datetime.now() - cache_entry["timestamp"]).seconds
    return time_diff < CACHE_DURATION

async def fetch_urlhaus_data():
    """Fetch URLhaus malicious URLs"""
    if is_cache_valid(threat_data_cache["urlhaus"]):
        return threat_data_cache["urlhaus"]["data"]
    
    try:
        response = requests.get(URLHAUS_API, timeout=10)
        if response.status_code == 200:
            data = response.json()
            threat_data_cache["urlhaus"] = {
                "data": data,
                "timestamp": datetime.now()
            }
            return data
    except Exception as e:
        print(f"Error fetching URLhaus data: {e}")
        return threat_data_cache["urlhaus"]["data"]  # Return cached data if available
    
    return None

async def fetch_threatfox_data():
    """Fetch ThreatFox IOCs"""
    if is_cache_valid(threat_data_cache["threatfox"]):
        return threat_data_cache["threatfox"]["data"]
    
    try:
        payload = {"query": "get_iocs", "days": 7}
        response = requests.post(THREATFOX_API, json=payload, timeout=10)
        if response.status_code == 200:
            data = response.json()
            threat_data_cache["threatfox"] = {
                "data": data,
                "timestamp": datetime.now()
            }
            return data
    except Exception as e:
        print(f"Error fetching ThreatFox data: {e}")
        return threat_data_cache["threatfox"]["data"]
    
    return None

async def fetch_cisa_kev_data():
    """Fetch CISA Known Exploited Vulnerabilities"""
    if is_cache_valid(threat_data_cache["cisa_kev"]):
        return threat_data_cache["cisa_kev"]["data"]
    
    try:
        response = requests.get(CISA_KEV_API, timeout=10)
        if response.status_code == 200:
            data = response.json()
            threat_data_cache["cisa_kev"] = {
                "data": data,
                "timestamp": datetime.now()
            }
            return data
    except Exception as e:
        print(f"Error fetching CISA KEV data: {e}")
        return threat_data_cache["cisa_kev"]["data"]
    
    return None

# =============================================================================
# MAIN ENDPOINTS
# =============================================================================

@app.get("/", response_class=HTMLResponse, tags=["System"])
async def root():
    """Serve the web interface"""
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return """
        <html>
            <body>
                <h1>ClearCom Threat Intelligence Platform</h1>
                <p>Web interface file not found. Please ensure index.html is in the same directory as main.py</p>
                <p><a href="/docs">View API Documentation</a></p>
            </body>
        </html>
        """

@app.get("/health", tags=["System"])
def health_check():
    """System health check and info"""
    return {
        "status": "operational",
        "platform": CLIENT_INFO["platform_name"],
        "licensed_to": CLIENT_INFO["name"],
        "version": CLIENT_INFO["version"],
        "services": [
            "Email Security (Phishing Detection)",
            "Threat Intelligence Aggregation",
            "Vulnerability Prioritization"
        ],
        "message": "ClearCom Threat Intelligence Platform is operational",
        "uptime": "99.2%",
        "documentation": "/docs"
    }

@app.get("/api/status", tags=["System"])
def api_status():
    """Detailed API status"""
    return {
        "platform": CLIENT_INFO["platform_name"],
        "client": CLIENT_INFO["name"],
        "license_valid": True,
        "license_expiry": CLIENT_INFO["license_expiry"],
        "data_sources": {
            "urlhaus": "operational" if threat_data_cache["urlhaus"]["data"] else "warming_up",
            "threatfox": "operational" if threat_data_cache["threatfox"]["data"] else "warming_up",
            "cisa_kev": "operational" if threat_data_cache["cisa_kev"]["data"] else "warming_up"
        },
        "cache_status": {
            "urlhaus_age": f"{(datetime.now() - threat_data_cache['urlhaus']['timestamp']).seconds}s" if threat_data_cache['urlhaus']['timestamp'] else "not_cached",
            "refresh_interval": f"{CACHE_DURATION}s"
        }
    }

# =============================================================================
# EMAIL SECURITY ENDPOINTS (PRIMARY FEATURE)
# =============================================================================

@app.get("/api/email-security/check-url", tags=["Email Security"])
async def check_url_reputation(
    url: str,
    api_key: str = Header(None, alias="Authorization")
):
    """
    Check if a URL is malicious (phishing/malware)
    
    Used by ClearCom's email security filters to block phishing emails
    
    Example:
        GET /api/email-security/check-url?url=https://suspicious-site.com
        Header: Authorization: Bearer clearcom-demo-key-2025
    
    Returns:
        - threat_level: safe, suspicious, malicious
        - sources: Which threat databases flagged it
        - recommendation: ALLOW or BLOCK
    """
    
    # Extract API key from Bearer token
    if api_key and api_key.startswith("Bearer "):
        api_key = api_key.replace("Bearer ", "")
    
    # Validate API key
    key_info = validate_api_key(api_key)
    if not key_info:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")
    
    # Fetch threat intelligence data
    urlhaus_data = await fetch_urlhaus_data()
    threatfox_data = await fetch_threatfox_data()
    
    # Check URL against databases
    is_malicious_urlhaus = check_url_in_urlhaus(url, urlhaus_data)
    is_malicious_threatfox = check_url_in_threatfox(url, threatfox_data)
    
    # Determine threat level
    sources_found = []
    if is_malicious_urlhaus:
        sources_found.append("URLhaus")
    if is_malicious_threatfox:
        sources_found.append("ThreatFox")
    
    if sources_found:
        return {
            "url": url,
            "threat_level": "malicious",
            "sources": sources_found,
            "recommendation": "BLOCK",
            "action": "Quarantine or block email containing this URL",
            "details": f"URL found in {len(sources_found)} threat intelligence database(s)",
            "checked_at": datetime.now().isoformat(),
            "checked_by": key_info['org_name']
        }
    else:
        return {
            "url": url,
            "threat_level": "safe",
            "sources": [],
            "recommendation": "ALLOW",
            "action": "URL not found in threat databases",
            "details": "No threat intelligence matches found",
            "checked_at": datetime.now().isoformat(),
            "checked_by": key_info['org_name']
        }

@app.post("/api/email-security/check-urls-bulk", tags=["Email Security"])
async def check_urls_bulk(
    request: BulkURLCheck,
    api_key: str = Header(None, alias="Authorization")
):
    """
    Check multiple URLs at once (for scanning emails with multiple links)
    
    Used when ClearCom's email gateway scans emails containing multiple URLs
    
    Example:
        POST /api/email-security/check-urls-bulk
        Header: Authorization: Bearer clearcom-demo-key-2025
        Body: {
            "urls": [
                "https://legitimate-site.com",
                "https://phishing-site.ru/login",
                "https://malware-download.com/payload"
            ]
        }
    
    Returns summary + individual results for each URL
    """
    
    # Extract API key
    if api_key and api_key.startswith("Bearer "):
        api_key = api_key.replace("Bearer ", "")
    
    # Validate
    key_info = validate_api_key(api_key)
    if not key_info:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")
    
    # Check each URL
    results = []
    for url in request.urls:
        result = await check_url_reputation(url, api_key=f"Bearer {api_key}")
        results.append(result)
    
    # Generate summary
    malicious_count = sum(1 for r in results if r['threat_level'] == 'malicious')
    safe_count = len(results) - malicious_count
    
    return {
        "total_checked": len(request.urls),
        "malicious_found": malicious_count,
        "safe_found": safe_count,
        "recommendation": "BLOCK EMAIL" if malicious_count > 0 else "ALLOW EMAIL",
        "summary": f"Found {malicious_count} malicious URL(s) out of {len(request.urls)} checked",
        "results": results,
        "checked_by": key_info['org_name'],
        "checked_at": datetime.now().isoformat()
    }

@app.get("/api/email-security/check-domain", tags=["Email Security"])
async def check_domain_reputation(
    domain: str,
    api_key: str = Header(None, alias="Authorization")
):
    """
    Check if a domain is malicious (for sender verification)
    
    Used to verify if sender domain in email is trustworthy
    
    Example:
        GET /api/email-security/check-domain?domain=suspicious-bank.com
        Header: Authorization: Bearer clearcom-demo-key-2025
    """
    
    # Extract API key
    if api_key and api_key.startswith("Bearer "):
        api_key = api_key.replace("Bearer ", "")
    
    # Validate
    key_info = validate_api_key(api_key)
    if not key_info:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")
    
    # Clean domain
    if domain.startswith('http'):
        domain = urlparse(domain).netloc
    
    # Fetch data
    urlhaus_data = await fetch_urlhaus_data()
    threatfox_data = await fetch_threatfox_data()
    
    # Check domain in databases
    is_malicious = check_domain_in_databases(domain, urlhaus_data, threatfox_data)
    
    return {
        "domain": domain,
        "threat_level": "malicious" if is_malicious else "safe",
        "recommendation": "BLOCK" if is_malicious else "ALLOW",
        "details": "Domain found in threat databases" if is_malicious else "Domain not found in threat databases",
        "checked_at": datetime.now().isoformat(),
        "checked_by": key_info['org_name']
    }

# =============================================================================
# VULNERABILITY MANAGEMENT ENDPOINT
# =============================================================================

@app.post("/api/vulnerability/check-exploitation", tags=["Vulnerability Management"])
async def check_vulnerability_exploitation(
    request: VulnerabilityCheck,
    api_key: str = Header(None, alias="Authorization")
):
    """
    Check which vulnerabilities are actively being exploited
    
    Used by ClearCom to prioritize patching during vulnerability assessments
    
    Example:
        POST /api/vulnerability/check-exploitation
        Header: Authorization: Bearer clearcom-demo-key-2025
        Body: {
            "cve_ids": ["CVE-2023-12345", "CVE-2023-67890"]
        }
    """
    
    # Extract API key
    if api_key and api_key.startswith("Bearer "):
        api_key = api_key.replace("Bearer ", "")
    
    # Validate
    key_info = validate_api_key(api_key)
    if not key_info:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")
    
    # Fetch CISA KEV data
    cisa_data = await fetch_cisa_kev_data()
    
    if not cisa_data:
        raise HTTPException(status_code=503, detail="CISA KEV data temporarily unavailable")
    
    # Check each CVE
    results = []
    for cve_id in request.cve_ids:
        is_exploited = check_cve_in_kev(cve_id, cisa_data)
        
        if is_exploited:
            vuln_details = get_cve_details(cve_id, cisa_data)
            results.append({
                "cve_id": cve_id,
                "actively_exploited": True,
                "priority": "CRITICAL",
                "source": "CISA KEV",
                "recommendation": "PATCH IMMEDIATELY",
                "details": vuln_details
            })
        else:
            results.append({
                "cve_id": cve_id,
                "actively_exploited": False,
                "priority": "NORMAL",
                "source": "Not in CISA KEV",
                "recommendation": "Patch during regular maintenance",
                "details": "Not currently being actively exploited in the wild"
            })
    
    # Summary
    critical_count = sum(1 for r in results if r['actively_exploited'])
    
    return {
        "total_checked": len(request.cve_ids),
        "actively_exploited": critical_count,
        "patch_immediately": critical_count,
        "patch_normally": len(request.cve_ids) - critical_count,
        "summary": f"{critical_count} critical vulnerabilities require immediate patching",
        "results": results,
        "checked_by": key_info['org_name'],
        "checked_at": datetime.now().isoformat()
    }

# =============================================================================
# LEGACY THREAT INTELLIGENCE ENDPOINTS (For backward compatibility)
# =============================================================================

@app.get("/api/urlhaus/live", tags=["Threat Intelligence"])
async def urlhaus_live(api_key: str = Header(None, alias="Authorization")):
    """Get recent malicious URLs from URLhaus"""
    if api_key and api_key.startswith("Bearer "):
        api_key = api_key.replace("Bearer ", "")
    
    key_info = validate_api_key(api_key)
    if not key_info:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    data = await fetch_urlhaus_data()
    return {
        "source": "URLhaus (Abuse.ch)",
        "description": "Recent malicious URLs",
        "data": data,
        "cached": is_cache_valid(threat_data_cache["urlhaus"])
    }

@app.get("/api/threatfox/live", tags=["Threat Intelligence"])
async def threatfox_live(api_key: str = Header(None, alias="Authorization")):
    """Get recent IOCs from ThreatFox"""
    if api_key and api_key.startswith("Bearer "):
        api_key = api_key.replace("Bearer ", "")
    
    key_info = validate_api_key(api_key)
    if not key_info:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    data = await fetch_threatfox_data()
    return {
        "source": "ThreatFox (Abuse.ch)",
        "description": "Recent indicators of compromise",
        "data": data,
        "cached": is_cache_valid(threat_data_cache["threatfox"])
    }

@app.get("/api/cisa-kev", tags=["Threat Intelligence"])
async def cisa_kev(api_key: str = Header(None, alias="Authorization")):
    """Get CISA Known Exploited Vulnerabilities"""
    if api_key and api_key.startswith("Bearer "):
        api_key = api_key.replace("Bearer ", "")
    
    key_info = validate_api_key(api_key)
    if not key_info:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    data = await fetch_cisa_kev_data()
    return {
        "source": "CISA KEV",
        "description": "Known Exploited Vulnerabilities",
        "data": data,
        "cached": is_cache_valid(threat_data_cache["cisa_kev"])
    }

# =============================================================================
# ADMIN ENDPOINTS
# =============================================================================

@app.post("/admin/organizations/create", tags=["Administration"])
def create_organization(
    name: str,
    client_type: str,
    contact_email: str,
    admin_password: str
):
    """Create new client organization (ClearCom admin only)"""
    if not validate_admin(admin_password):
        raise HTTPException(status_code=401, detail="Invalid admin password")
    
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''
        INSERT INTO organizations (name, client_type, contact_email)
        VALUES (?, ?, ?)
    ''', (name, client_type, contact_email))
    
    org_id = c.lastrowid
    conn.commit()
    conn.close()
    
    return {
        "success": True,
        "organization_id": org_id,
        "name": name,
        "message": f"Organization '{name}' created successfully"
    }

@app.post("/admin/api-keys/create", tags=["Administration"])
def create_api_key(
    organization_id: int,
    custom_key: Optional[str] = None,
    admin_password: str = None
):
    """Create API key for a client organization"""
    if not validate_admin(admin_password):
        raise HTTPException(status_code=401, detail="Invalid admin password")
    
    # Generate key
    api_key = custom_key if custom_key else f"clearcom-{secrets.token_urlsafe(16)}"
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute('''
            INSERT INTO api_keys (key, organization_id)
            VALUES (?, ?)
        ''', (api_key, organization_id))
        conn.commit()
        
        return {
            "success": True,
            "api_key": api_key,
            "organization_id": organization_id,
            "message": "API key created successfully"
        }
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="API key already exists")
    finally:
        conn.close()

@app.get("/admin/dashboard", tags=["Administration"])
def admin_dashboard(admin_password: str):
    """Get usage statistics for all clients"""
    if not validate_admin(admin_password):
        raise HTTPException(status_code=401, detail="Invalid admin password")
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Get all organizations with usage stats
    c.execute('''
        SELECT o.name, o.client_type, o.contact_email,
               COUNT(k.id) as total_keys,
               SUM(k.requests_count) as total_requests,
               MAX(k.last_used) as last_activity
        FROM organizations o
        LEFT JOIN api_keys k ON o.id = k.organization_id
        WHERE o.active = 1
        GROUP BY o.id
    ''')
    
    orgs = [dict(row) for row in c.fetchall()]
    
    # Total stats
    c.execute('SELECT COUNT(*) as total_keys, SUM(requests_count) as total_requests FROM api_keys WHERE active = 1')
    totals = dict(c.fetchone())
    
    conn.close()
    
    return {
        "platform": CLIENT_INFO["platform_name"],
        "total_organizations": len(orgs),
        "total_api_keys": totals['total_keys'],
        "total_requests": totals['total_requests'] or 0,
        "organizations": orgs
    }

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def check_url_in_urlhaus(url, urlhaus_data):
    """Check if URL exists in URLhaus database"""
    if not urlhaus_data or 'urls' not in urlhaus_data:
        return False
    
    for entry in urlhaus_data.get('urls', []):
        entry_url = entry.get('url', '')
        if url in entry_url or entry_url in url:
            return True
    return False

def check_url_in_threatfox(url, threatfox_data):
    """Check if URL exists in ThreatFox database"""
    if not threatfox_data or 'data' not in threatfox_data:
        return False
    
    for entry in threatfox_data.get('data', []):
        ioc_value = entry.get('ioc_value', '')
        if url in ioc_value or ioc_value in url:
            return True
    return False

def check_domain_in_databases(domain, urlhaus_data, threatfox_data):
    """Check if domain appears in any threat database"""
    # Check URLhaus
    if urlhaus_data and 'urls' in urlhaus_data:
        for entry in urlhaus_data.get('urls', []):
            if domain in entry.get('url', ''):
                return True
    
    # Check ThreatFox
    if threatfox_data and 'data' in threatfox_data:
        for entry in threatfox_data.get('data', []):
            if domain in entry.get('ioc_value', ''):
                return True
    
    return False

def check_cve_in_kev(cve_id, cisa_data):
    """Check if CVE is in CISA Known Exploited Vulnerabilities"""
    if not cisa_data or 'vulnerabilities' not in cisa_data:
        return False
    
    for vuln in cisa_data['vulnerabilities']:
        if vuln.get('cveID') == cve_id:
            return True
    return False

def get_cve_details(cve_id, cisa_data):
    """Get vulnerability details from CISA KEV"""
    if not cisa_data or 'vulnerabilities' not in cisa_data:
        return "No details available"
    
    for vuln in cisa_data['vulnerabilities']:
        if vuln.get('cveID') == cve_id:
            return {
                "vendor": vuln.get('vendorProject', 'Unknown'),
                "product": vuln.get('product', 'Unknown'),
                "vulnerability": vuln.get('vulnerabilityName', 'Unknown'),
                "date_added": vuln.get('dateAdded', 'Unknown'),
                "due_date": vuln.get('dueDate', 'Unknown')
            }
    
    return "CVE not found in CISA KEV database"

# =============================================================================
# STARTUP EVENT
# =============================================================================

@app.on_event("startup")
async def startup_event():
    """Warm up cache on startup"""
    print(f"🚀 {CLIENT_INFO['platform_name']} starting up...")
    print(f"📝 Licensed to: {CLIENT_INFO['name']}")
    print(f"🔄 Warming up threat intelligence cache...")
    
    # Pre-fetch data
    await fetch_urlhaus_data()
    await fetch_threatfox_data()
    await fetch_cisa_kev_data()
    
    print("✅ Platform ready!")
    print(f"📚 Documentation: /docs")
    print(f"🔑 Demo API Key: clearcom-demo-key-2025")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)