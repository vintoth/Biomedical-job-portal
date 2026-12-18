import os
import re
import hashlib
import sqlite3
import smtplib
from email.message import EmailMessage
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
import requests
import feedparser
from PyPDF2 import PdfReader
from docx import Document

app = Flask(__name__, static_folder="static")
CORS(app)

DB_PATH = "biomed_portal_v2.db"
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

SMTP_EMAIL = os.environ.get("SMTP_EMAIL", "vinoth502575@gmail.com")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")

ADZUNA_APP_ID = os.environ.get("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.environ.get("ADZUNA_APP_KEY", "")
JOOBLE_API_KEY = os.environ.get("JOOBLE_API_KEY", "")

DAILY_RSS_FEEDS = [
    ("LinkedIn", os.environ.get("RSS_LINKEDIN", "")),
    ("Indeed", os.environ.get("RSS_INDEED", "")),
    ("Glassdoor", os.environ.get("RSS_GLASSDOOR", "")),
    ("Monster", os.environ.get("RSS_MONSTER", "")),
    ("ZipRecruiter", os.environ.get("RSS_ZIPRECRUITER", "")),
    ("Naukri", os.environ.get("RSS_NAUKRI", "")),
    ("Foundit", os.environ.get("RSS_FOUNDIT", "")),
    ("Shine", os.environ.get("RSS_SHINE", "")),
    ("Bayt", os.environ.get("RSS_BAYT", "")),
    ("GulfTalent", os.environ.get("RSS_GULFTALENT", "")),
    ("NaukriGulf", os.environ.get("RSS_NAUKRIGULF", "")),
    ("BrighterMonday", os.environ.get("RSS_BRIGHTERMONDAY", "")),
    ("Fuzu", os.environ.get("RSS_FUZU", "")),
    ("NHS Jobs UK", os.environ.get("RSS_NHS_UK", "")),
    ("Reed UK", os.environ.get("RSS_REED", "")),
    ("BioSpace", os.environ.get("RSS_BIOSPACE", "")),
    ("AAMI Careers", os.environ.get("RSS_AAMI", "")),
    ("Siemens Healthineers", os.environ.get("RSS_SIEMENS", "")),
    ("GE HealthCare", os.environ.get("RSS_GE", "")),
    ("Philips Healthcare", os.environ.get("RSS_PHILIPS", "")),
    ("Medtronic", os.environ.get("RSS_MEDTRONIC", "")),
    ("Boston Scientific", os.environ.get("RSS_BOSTON", "")),
    ("Roche Diagnostics", os.environ.get("RSS_ROCHE", "")),
    ("Abbott", os.environ.get("RSS_ABBOTT", "")),
]

BIOMED_KEYWORDS = [
    "biomedical", "clinical engineer", "bmet", "mri", "ct", "x-ray", "ultrasound",
    "dialysis", "ventilator", "patient monitor", "iso 13485", "iec 60601",
    "calibration", "preventive maintenance", "medical device", "imaging",
    "laboratory", "hematology", "defibrillator", "infusion pump", "field service",
    "regulatory", "fda", "eu mdr", "biotech", "r&d"
]

INITIAL_SEED_JOBS = [
    {
        "id": "seed-1",
        "title": "Senior Biomedical Engineer",
        "company": "Apollo MedTech Systems",
        "location": "Bengaluru, India",
        "category": "Biomedical Engineering",
        "type": "On-site",
        "salary": "$75,000 - $95,000 / yr",
        "skills": "IEC 60601, Medical Imaging, Clinical Maintenance, Calibration",
        "posted_at": "2026-12-18",
        "source_website": "BioMedJobs Direct",
        "source_url": "#job-1"
    },
    {
        "id": "seed-2",
        "title": "Medical Device R&D Engineer",
        "company": "CardioPulse Innovations",
        "location": "Boston, MA",
        "category": "Medical Devices",
        "type": "Hybrid",
        "salary": "$95,000 - $120,000 / yr",
        "skills": "SolidWorks, ISO 13485, Design Verification, Class III Devices",
        "posted_at": "2026-12-18",
        "source_website": "BioMedJobs Direct",
        "source_url": "#job-2"
    },
    {
        "id": "seed-3",
        "title": "Regulatory Affairs Specialist (FDA / EU MDR)",
        "company": "BioVanguard Diagnostics",
        "location": "Remote",
        "category": "Quality & Regulatory",
        "type": "Remote",
        "salary": "$90,000 - $115,000 / yr",
        "skills": "FDA 510(k), EU MDR, CAPA, Risk Management ISO 14971",
        "posted_at": "2026-12-17",
        "source_website": "BioMedJobs Direct",
        "source_url": "#job-3"
    },
    {
        "id": "seed-4",
        "title": "Clinical Research & Biotech Associate",
        "company": "Genomix Therapeutics",
        "location": "Hyderabad, India",
        "category": "Biotech Research",
        "type": "On-site",
        "salary": "$65,000 - $82,000 / yr",
        "skills": "HPLC, Molecular Diagnostics, GCP, Clinical Trials",
        "posted_at": "2026-12-17",
        "source_website": "BioMedJobs Direct",
        "source_url": "#job-4"
    },
    {
        "id": "seed-5",
        "title": "Quality Assurance Lead - Surgical Robotics",
        "company": "NeuroNav Robotics",
        "location": "San Jose, CA",
        "category": "Quality & Regulatory",
        "type": "Hybrid",
        "salary": "$115,000 - $140,000 / yr",
        "skills": "QMS, ISO 13485, Audit Management, Root Cause Analysis",
        "posted_at": "2026-12-16",
        "source_website": "BioMedJobs Direct",
        "source_url": "#job-5"
    },
    {
        "id": "seed-6",
        "title": "Bioprocess Development Scientist",
        "company": "NovaCell Biologics",
        "location": "Cambridge, UK",
        "category": "Biotech Research",
        "type": "On-site",
        "salary": "$80,000 - $105,000 / yr",
        "skills": "Upstream Bioprocessing, Cell Culture, GMP, Assay Validation",
        "posted_at": "2026-12-16",
        "source_website": "BioMedJobs Direct",
        "source_url": "#job-6"
    }
]

last_sync_time = "Not run yet"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            title TEXT,
            company TEXT,
            location TEXT,
            category TEXT,
            type TEXT,
            salary TEXT,
            skills TEXT,
            posted_at TEXT,
            source_website TEXT,
            source_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            domain TEXT,
            keywords TEXT,
            resume_filename TEXT,
            resume_path TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT,
            applicant_name TEXT,
            applicant_email TEXT,
            qualification TEXT,
            cover_note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            candidate_email TEXT,
            job_id TEXT,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (candidate_email, job_id)
        )
    """)
    conn.commit()
    conn.close()

def extract_resume_text(filepath):
    text = ""
    try:
        lower = filepath.lower()
        if lower.endswith(".pdf"):
            reader = PdfReader(filepath)
            for page in reader.pages:
                text += (page.extract_text() or "") + " "
        elif lower.endswith(".docx"):
            doc = Document(filepath)
            for p in doc.paragraphs:
                text += p.text + " "
        else:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
    except Exception as e:
        print(f"Resume text extraction error: {e}")
    return text.lower()

def extract_keywords(text):
    found = [kw for kw in BIOMED_KEYWORDS if kw in text]
    return sorted(list(set(found))) if found else ["biomedical", "clinical engineer"]

def send_email_alert(to_email, candidate_name, job):
    if not SMTP_PASSWORD:
        print(f"[DRY RUN EMAIL] To: {to_email} | Job: {job['title']} | Source: {job['source_website']} | Posted: {job['posted_at']}")
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = f"[BioMed Job Match] {job['title']} ({job['source_website']})"
        msg["From"] = SMTP_EMAIL
        msg["To"] = to_email
        msg.set_content(
            f"Hello {candidate_name},\n\n"
            f"A new biomedical job matching your uploaded resume was found!\n\n"
            f"Job Role: {job['title']}\n"
            f"Company: {job['company']}\n"
            f"Location: {job['location']} ({job['type']})\n"
            f"Posted Date: {job['posted_at']}\n"
            f"Source Website: {job['source_website']}\n"
            f"Apply Link: {job['source_url']}\n\n"
            f"-- BioMedJobs 24/7 Portal"
        )
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(SMTP_EMAIL, SMTP_PASSWORD)
            smtp.send_message(msg)
        return True
    except Exception as e:
        print(f"SMTP error: {e}")
        return False

def match_and_notify(new_jobs):
    if not new_jobs:
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    candidates = c.execute("SELECT name, email, keywords FROM candidates").fetchall()
    for name, email, kw_str in candidates:
        kws = [k.strip().lower() for k in (kw_str or "").split(",") if k.strip()]
        for job in new_jobs:
            haystack = f"{job['title']} {job['company']} {job['category']} {job['skills']} {job['location']}".lower()
            if any(k in haystack for k in kws):
                already = c.execute(
                    "SELECT 1 FROM notifications WHERE candidate_email=? AND job_id=?",
                    (email, job["id"])
                ).fetchone()
                if not already:
                    send_email_alert(email, name, job)
                    c.execute(
                        "INSERT OR IGNORE INTO notifications (candidate_email, job_id) VALUES (?, ?)",
                        (email, job["id"])
                    )
    conn.commit()
    conn.close()

def save_jobs(job_list):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    new_jobs = []
    for job in job_list:
        exists = c.execute("SELECT 1 FROM jobs WHERE id=?", (job["id"],)).fetchone()
        if not exists:
            c.execute("""
                INSERT INTO jobs (id, title, company, location, category, type, salary, skills, posted_at, source_website, source_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                job["id"], job["title"], job["company"], job["location"],
                job["category"], job["type"], job["salary"], job["skills"],
                job["posted_at"], job["source_website"], job["source_url"]
            ))
            new_jobs.append(job)
    conn.commit()
    conn.close()
    if new_jobs:
        match_and_notify(new_jobs)
    return len(new_jobs)

def fetch_api_jobs():
    global last_sync_time
    collected = []
    today = datetime.utcnow().strftime("%Y-%m-%d")

    try:
        r = requests.get("https://www.arbeitnow.com/api/job-board-api", timeout=10)
        if r.status_code == 200:
            for item in r.json().get("data", []):
                title = item.get("title", "")
                if any(w in title.lower() for w in ["biomedical", "clinical", "medical device", "imaging", "hospital", "health"]):
                    collected.append({
                        "id": f"an-{item.get('slug')}",
                        "title": title,
                        "company": item.get("company_name", "Healthcare Organization"),
                        "location": item.get("location", "Europe"),
                        "category": "Biomedical Engineering",
                        "type": "Remote" if item.get("remote") else "On-site",
                        "salary": "Competitive / As Listed",
                        "skills": "Biomedical, Clinical, Healthcare Systems",
                        "posted_at": today,
                        "source_website": "Arbeitnow",
                        "source_url": item.get("url", "#")
                    })
    except Exception as e:
        print(f"Arbeitnow fetch warning: {e}")

    try:
        r = requests.get("https://remotive.com/api/remote-jobs?search=biomedical", timeout=10)
        if r.status_code == 200:
            for item in r.json().get("jobs", []):
                collected.append({
                    "id": f"rm-{item.get('id')}",
                    "title": item.get("title", ""),
                    "company": item.get("company_name", "MedTech Company"),
                    "location": item.get("candidate_required_location", "Remote"),
                    "category": "Medical Devices",
                    "type": "Remote",
                    "salary": item.get("salary") or "Competitive / As Listed",
                    "skills": item.get("category") or "Biomedical, Remote HealthTech",
                    "posted_at": str(item.get("publication_date", today))[:10],
                    "source_website": "Remotive",
                    "source_url": item.get("url", "#")
                })
    except Exception as e:
        print(f"Remotive fetch warning: {e}")

    if ADZUNA_APP_ID and ADZUNA_APP_KEY:
        for country in ["gb", "us", "in"]:
            try:
                r = requests.get(
                    f"https://api.adzuna.com/v1/api/jobs/{country}/search/1",
                    params={
                        "app_id": ADZUNA_APP_ID,
                        "app_key": ADZUNA_APP_KEY,
                        "results_per_page": 20,
                        "what": "biomedical engineer"
                    },
                    timeout=10
                )
                if r.status_code == 200:
                    for item in r.json().get("results", []):
                        collected.append({
                            "id": f"adz-{country}-{item.get('id')}",
                            "title": item.get("title", "Biomedical Engineer"),
                            "company": item.get("company", {}).get("display_name", "Healthcare Org"),
                            "location": item.get("location", {}).get("display_name", country.upper()),
                            "category": "Biomedical Engineering",
                            "type": "On-site",
                            "salary": "Competitive / As Listed",
                            "skills": "Biomedical Engineering, Clinical",
                            "posted_at": str(item.get("created", today))[:10],
                            "source_website": f"Adzuna ({country.upper()})",
                            "source_url": item.get("redirect_url", "#")
                        })
            except Exception as e:
                print(f"Adzuna ({country}) warning: {e}")

    if JOOBLE_API_KEY:
        try:
            r = requests.post(
                f"https://jooble.org/api/{JOOBLE_API_KEY}",
                json={"keywords": "biomedical engineer", "location": ""},
                timeout=10
            )
            if r.status_code == 200:
                for item in r.json().get("jobs", []):
                    jid = hashlib.md5(item.get("link", "").encode()).hexdigest()[:12]
                    collected.append({
                        "id": f"jbl-{jid}",
                        "title": item.get("title", "Biomedical Engineer"),
                        "company": item.get("company", "Healthcare Org"),
                        "location": item.get("location", "Global"),
                        "category": "Biomedical Engineering",
                        "type": "On-site",
                        "salary": item.get("salary") or "Competitive / As Listed",
                        "skills": "Biomedical Engineering",
                        "posted_at": str(item.get("updated", today))[:10],
                        "source_website": "Jooble",
                        "source_url": item.get("link", "#")
                    })
        except Exception as e:
            print(f"Jooble warning: {e}")

    added = save_jobs(collected)
    last_sync_time = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    print(f"[{last_sync_time}] API sync finished. +{added} new jobs.")

def fetch_daily_rss_feeds():
    collected = []
    today = datetime.utcnow().strftime("%Y-%m-%d")

    for source_name, rss_url in DAILY_RSS_FEEDS:
        if not rss_url or not rss_url.startswith("http"):
            continue
        try:
            feed = feedparser.parse(rss_url)
            for entry in feed.entries:
                link = getattr(entry, "link", "")
                if not link:
                    continue
                jid = "rss-" + hashlib.md5(link.encode()).hexdigest()[:12]
                pub_date = getattr(entry, "published", "") or today
                collected.append({
                    "id": jid,
                    "title": re.sub(r"<[^>]+>", "", getattr(entry, "title", "Biomedical Role")),
                    "company": source_name,
                    "location": "Global / Regional",
                    "category": "Biomedical Engineering",
                    "type": "On-site",
                    "salary": "As Listed on Portal",
                    "skills": "Biomedical, Clinical, Medical Equipment",
                    "posted_at": str(pub_date)[:16],
                    "source_website": source_name,
                    "source_url": link
                })
        except Exception as e:
            print(f"RSS warning ({source_name}): {e}")

    added = save_jobs(collected)
    print(f"Daily 20+ RSS sync finished. +{added} new jobs.")

@app.route("/")
def serve_index():
    return send_from_directory("static", "index.html")

@app.route("/health")
def health():
    return jsonify({"status": "ok", "last_sync": last_sync_time})

@app.route("/api/jobs", methods=["GET"])
def api_get_jobs():
    q = request.args.get("q", "").lower().strip()
    category = request.args.get("category", "ALL")
    work_type = request.args.get("type", "ALL")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM jobs ORDER BY posted_at DESC, created_at DESC LIMIT 300").fetchall()
    conn.close()

    jobs = [dict(r) for r in rows]
    if category != "ALL":
        jobs = [j for j in jobs if j["category"] == category]
    if work_type != "ALL":
        jobs = [j for j in jobs if j["type"] == work_type]
    if q:
        jobs = [
            j for j in jobs
            if q in f"{j['title']} {j['company']} {j['location']} {j['skills']} {j['source_website']}".lower()
        ]

    return jsonify({
        "jobs": jobs,
        "last_sync": last_sync_time,
        "active_rss_sources": sum(1 for _, u in DAILY_RSS_FEEDS if u.startswith("http"))
    })

@app.route("/api/jobs", methods=["POST"])
def api_post_job():
    data = request.get_json(force=True) or {}
    today = datetime.utcnow().strftime("%Y-%m-%d")
    job = {
        "id": f"custom-{int(datetime.utcnow().timestamp() * 1000)}",
        "title": str(data.get("title", "")).strip(),
        "company": str(data.get("company", "")).strip(),
        "location": str(data.get("location", "")).strip(),
        "category": str(data.get("category", "Biomedical Engineering")).strip(),
        "type": str(data.get("type", "On-site")).strip(),
        "salary": str(data.get("salary", "Competitive")).strip(),
        "skills": str(data.get("skills", "")).strip(),
        "posted_at": today,
        "source_website": "BioMedJobs Portal",
        "source_url": str(data.get("source_url") or "#")
    }
    if not job["title"] or not job["company"]:
        return jsonify({"error": "Title and Company are required"}), 400
    save_jobs([job])
    return jsonify({"status": "ok", "job": job}), 201

@app.route("/api/upload-resume", methods=["POST"])
def api_upload_resume():
    name = request.form.get("name", "Biomedical Engineer").strip()
    email = request.form.get("email", "").strip()
    domain = request.form.get("domain", "All Domains").strip()
    file = request.files.get("resume")

    if not email or not file:
        return jsonify({"error": "Email and Resume (PDF/DOCX) are required."}), 400

    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", file.filename)
    stored_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{safe_name}"
    filepath = os.path.join(UPLOAD_FOLDER, stored_name)
    file.save(filepath)

    text = extract_resume_text(filepath)
    keywords = extract_keywords(text)
    kw_str = ", ".join(keywords)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO candidates (name, email, domain, keywords, resume_filename, resume_path)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(email) DO UPDATE SET
            name=excluded.name,
            domain=excluded.domain,
            keywords=excluded.keywords,
            resume_filename=excluded.resume_filename,
            resume_path=excluded.resume_path
    """, (name, email, domain, kw_str, file.filename, filepath))
    conn.commit()
    conn.close()

    return jsonify({
        "message": f"Resume '{file.filename}' uploaded for {email}! You will receive email alerts when matching jobs are posted.",
        "keywords": keywords
    })

@app.route("/api/apply", methods=["POST"])
def api_apply():
    data = request.get_json(force=True) or {}
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO applications (job_id, applicant_name, applicant_email, qualification, cover_note)
        VALUES (?, ?, ?, ?, ?)
    """, (
        str(data.get("job_id", "")),
        str(data.get("applicant_name", "")).strip(),
        str(data.get("applicant_email", "")).strip(),
        str(data.get("qualification", "")).strip(),
        str(data.get("cover_note", "")).strip()
    ))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route("/api/sync-now", methods=["POST"])
def api_sync_now():
    fetch_api_jobs()
    fetch_daily_rss_feeds()
    return jsonify({"status": "ok", "last_sync": last_sync_time})

init_db()
save_jobs(INITIAL_SEED_JOBS)

scheduler = BackgroundScheduler()
scheduler.add_job(func=fetch_api_jobs, trigger="interval", minutes=5, id="api_sync_v2")
scheduler.add_job(func=fetch_daily_rss_feeds, trigger="interval", hours=24, id="rss_sync_v2")
scheduler.start()

if __name__ == "__main__":
    fetch_api_jobs()
    fetch_daily_rss_feeds()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
