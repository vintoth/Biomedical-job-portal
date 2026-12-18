import os
import re
import hashlib
import sqlite3
import smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
import requests
import feedparser
from PyPDF2 import PdfReader
from docx import Document

app = Flask(__name__, static_folder="static")
CORS(app)

DB_PATH = "biomed_portal_v3.db"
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
    ("Fuzu", os.path.get("RSS_FUZU", "") if hasattr(os, "get") else os.environ.get("RSS_FUZU", "")),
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

STRICT_BIOMED_TERMS = [
    "biomedical", "bmet", "clinical engineer", "medical device", "medtech",
    "mri", "ct scan", "x-ray", "ultrasound", "dialysis", "ventilator",
    "patient monitor", "defibrillator", "infusion pump", "medical imaging",
    "iso 13485", "iec 60601", "iso 14971", "fda 510(k)", "eu mdr",
    "biotech", "bioprocess", "laboratory", "hematology", "diagnostic",
    "service engineer", "hospital equipment", "calibration", "preventive maintenance"
]

TODAY_STR = datetime.utcnow().strftime("%Y-%m-%d")

INITIAL_BIOMED_JOBS = [
    {
        "id": "bio-1",
        "title": "Senior Biomedical Service Engineer (Imaging & ICU)",
        "company": "Apollo MedTech Systems",
        "location": "Bengaluru, India",
        "category": "Biomedical Engineering",
        "type": "On-site",
        "experience_level": "Experienced",
        "salary": "$75,000 - $95,000 / yr",
        "skills": "IEC 60601, Medical Imaging, MRI, Ultrasound, Calibration",
        "posted_at": TODAY_STR,
        "deadline": (datetime.utcnow() + timedelta(days=25)).strftime("%Y-%m-%d"),
        "source_website": "BioMedJobs Verified",
        "source_url": "#apply-bio-1",
        "description": "Perform installation, preventive maintenance, electrical safety testing (IEC 60601), fault diagnostics, and calibration on MRI, CT, Ultrasound, and ICU ventilators/monitors across hospital units.",
        "responsibilities": "Execute scheduled PM and emergency breakdowns on imaging and life-support devices; coordinate with OEM engineers and clinical teams; maintain calibration logs and compliance records."
    },
    {
        "id": "bio-2",
        "title": "Junior Biomedical Engineer (Fresher / Trainee)",
        "company": "Norvik Clinical HealthCare",
        "location": "Kampala, Uganda",
        "category": "Biomedical Engineering",
        "type": "On-site",
        "experience_level": "Fresher",
        "salary": "$18,000 - $24,000 / yr",
        "skills": "Patient Monitors, Infusion Pumps, Preventive Maintenance, Troubleshooting",
        "posted_at": TODAY_STR,
        "deadline": (datetime.utcnow() + timedelta(days=20)).strftime("%Y-%m-%d"),
        "source_website": "BioMedJobs Verified",
        "source_url": "#apply-bio-2",
        "description": "Entry-level clinical engineering role supporting department-wise equipment inventory, preventive maintenance checks, basic repairs, and user orientation in hospital wards and ICU.",
        "responsibilities": "Assist senior biomedical engineers with PM checklists, equipment tagging, breakdown logging, and routine safety checks on monitors, syringe pumps, and laboratory units."
    },
    {
        "id": "bio-3",
        "title": "Medical Device R&D Engineer",
        "company": "CardioPulse Innovations",
        "location": "Boston, MA",
        "category": "Medical Devices",
        "type": "Hybrid",
        "experience_level": "Experienced",
        "salary": "$95,000 - $120,000 / yr",
        "skills": "SolidWorks, ISO 13485, Design Verification, Class III Devices",
        "posted_at": TODAY_STR,
        "deadline": (datetime.utcnow() + timedelta(days=30)).strftime("%Y-%m-%d"),
        "source_website": "BioMedJobs Verified",
        "source_url": "#apply-bio-3",
        "description": "Lead mechanical and system prototyping, design verification/validation (V&V), and documentation for next-generation cardiovascular and surgical devices under ISO 13485.",
        "responsibilities": "Develop CAD assemblies and test protocols; execute verification builds; partner with QA and clinical teams on risk controls and design transfer."
    },
    {
        "id": "bio-4",
        "title": "Regulatory Affairs Specialist (FDA / EU MDR)",
        "company": "BioVanguard Diagnostics",
        "location": "Remote",
        "category": "Quality & Regulatory",
        "type": "Remote",
        "experience_level": "Experienced",
        "salary": "$90,000 - $115,000 / yr",
        "skills": "FDA 510(k), EU MDR, CAPA, Risk Management ISO 14971",
        "posted_at": (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d"),
        "deadline": (datetime.utcnow() + timedelta(days=22)).strftime("%Y-%m-%d"),
        "source_website": "BioMedJobs Verified",
        "source_url": "#apply-bio-4",
        "description": "Prepare and review technical documentation, FDA 510(k) / EU MDR submissions, ISO 14971 risk files, and post-market surveillance reports for diagnostic medical devices.",
        "responsibilities": "Compile regulatory dossiers; review labeling and design changes for regulatory impact; support notified body audits and CAPA evaluations."
    },
    {
        "id": "bio-5",
        "title": "Biomedical & Clinical Lab Associate (Fresher)",
        "company": "Genomix Diagnostics",
        "location": "Hyderabad, India",
        "category": "Biotech Research",
        "type": "On-site",
        "experience_level": "Fresher",
        "salary": "$14,000 - $19,000 / yr",
        "skills": "Laboratory Equipment, Hematology, Calibration, Quality Control",
        "posted_at": (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d"),
        "deadline": (datetime.utcnow() + timedelta(days=18)).strftime("%Y-%m-%d"),
        "source_website": "BioMedJobs Verified",
        "source_url": "#apply-bio-5",
        "description": "Support diagnostic laboratory instrument maintenance, daily quality control checks, sample workflow readiness, and assay documentation.",
        "responsibilities": "Perform daily QC and instrument readiness checks; log maintenance tickets; maintain cleanroom and lab safety standards."
    },
    {
        "id": "bio-6",
        "title": "Quality Assurance Lead - Medical Robotics",
        "company": "NeuroNav Robotics",
        "location": "San Jose, CA",
        "category": "Quality & Regulatory",
        "type": "Hybrid",
        "experience_level": "Experienced",
        "salary": "$115,000 - $140,000 / yr",
        "skills": "QMS, ISO 13485, Audit Management, Root Cause Analysis",
        "posted_at": (datetime.utcnow() - timedelta(days=2)).strftime("%Y-%m-%d"),
        "deadline": (datetime.utcnow() + timedelta(days=28)).strftime("%Y-%m-%d"),
        "source_website": "BioMedJobs Verified",
        "source_url": "#apply-bio-6",
        "description": "Own Quality Management System (QMS) governance, internal/supplier audits, non-conformance investigations, and root cause analysis for robotic medical systems.",
        "responsibilities": "Lead CAPA and complaint investigations; host regulatory and customer audits; drive continuous improvement across manufacturing."
    }
]

last_sync_time = "Not run yet"

def is_strict_biomed(title, company="", description="", skills=""):
    text = f"{title} {company} {description} {skills}".lower()
    excluded = ["wordpress", "rails", "copywriter", "freelance writer", "inside sales", "tiktok", "shopify"]
    if any(ex in text for ex in excluded) and not any(k in text for k in ["biomedical", "clinical", "medical device", "hospital", "mri", "dialysis", "ventilator"]):
        return False
    return any(term in text for term in STRICT_BIOMED_TERMS)

def infer_experience_level(title, description=""):
    t = f"{title} {description}".lower()
    if any(w in t for w in ["fresher", "junior", "trainee", "intern", "entry level", "entry-level", "associate"]):
        return "Fresher"
    return "Experienced"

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
            experience_level TEXT,
            salary TEXT,
            skills TEXT,
            posted_at TEXT,
            deadline TEXT,
            source_website TEXT,
            source_url TEXT,
            description TEXT,
            responsibilities TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS profiles (
            email TEXT PRIMARY KEY,
            full_name TEXT,
            age TEXT,
            phone TEXT,
            location TEXT,
            education TEXT,
            experience_status TEXT,
            experience_years TEXT,
            work_experience TEXT,
            skills TEXT,
            resume_filename TEXT,
            resume_path TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT,
            job_title TEXT,
            company TEXT,
            source_website TEXT,
            applicant_name TEXT,
            applicant_email TEXT,
            qualification TEXT,
            cover_note TEXT,
            applied_at TEXT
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
    # Purge any old non-biomedical jobs
    rows = c.execute("SELECT id, title, company, description, skills FROM jobs").fetchall()
    for jid, t, comp, desc, sk in rows:
        if not str(jid).startswith("bio-") and not is_strict_biomed(t or "", comp or "", desc or "", sk or ""):
            c.execute("DELETE FROM jobs WHERE id=?", (jid,))
    conn.commit()
    conn.close()

def extract_resume_text(filepath):
    text = ""
    try:
        lower = filepath.lower()
        if lower.endswith(".pdf"):
            reader = PdfReader(filepath)
            for page in reader.pages[:15]:
                text += (page.extract_text() or "") + " "
        elif lower.endswith(".docx"):
            doc = Document(filepath)
            for p in doc.paragraphs:
                text += p.text + " "
        else:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
    except Exception as e:
        print(f"Resume parse note: {e}")
    return text.lower()

def extract_skills_from_text(text, filename=""):
    combined = f"{text} {filename}".lower()
    found = [kw for kw in STRICT_BIOMED_TERMS if kw in combined]
    return sorted(list(set(found))) if found else ["biomedical", "service engineer", "medical device", "calibration"]

def send_email_alert(to_email, candidate_name, job):
    if not SMTP_PASSWORD:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = f"[BioMed Job Match] {job['title']} ({job['source_website']})"
        msg["From"] = SMTP_EMAIL
        msg["To"] = to_email
        msg.set_content(
            f"Hello {candidate_name},\n\n"
            f"A new biomedical job matching your profile/resume was posted!\n\n"
            f"Role: {job['title']}\n"
            f"Company: {job['company']}\n"
            f"Location: {job['location']} ({job['type']} | {job['experience_level']})\n"
            f"Salary: {job['salary']}\n"
            f"Posted Date: {job['posted_at']} | Deadline: {job['deadline']}\n"
            f"Source Portal: {job['source_website']}\n"
            f"Link: {job['source_url']}\n\n"
            f"-- BioMedJobs Portal"
        )
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(SMTP_EMAIL, SMTP_PASSWORD)
            smtp.send_message(msg)
        return True
    except Exception as e:
        print(f"Email alert error: {e}")
        return False

def match_and_notify(new_jobs):
    if not new_jobs:
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    profiles = c.execute("SELECT full_name, email, skills FROM profiles").fetchall()
    for name, email, skills_str in profiles:
        if not email:
            continue
        user_kws = [k.strip().lower() for k in (skills_str or "").split(",") if k.strip()]
        for job in new_jobs:
            haystack = f"{job['title']} {job['company']} {job['category']} {job['skills']} {job['description']}".lower()
            if not user_kws or any(k in haystack for k in user_kws):
                already = c.execute(
                    "SELECT 1 FROM notifications WHERE candidate_email=? AND job_id=?",
                    (email, job["id"])
                ).fetchone()
                if not already:
                    send_email_alert(email, name or "Candidate", job)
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
        if not str(job.get("id", "")).startswith("bio-") and not is_strict_biomed(
            job.get("title", ""), job.get("company", ""), job.get("description", ""), job.get("skills", "")
        ):
            continue
        exists = c.execute("SELECT 1 FROM jobs WHERE id=?", (job["id"],)).fetchone()
        if not exists:
            c.execute("""
                INSERT INTO jobs (id, title, company, location, category, type, experience_level, salary, skills, posted_at, deadline, source_website, source_url, description, responsibilities)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                job["id"], job["title"], job["company"], job["location"],
                job["category"], job["type"], job["experience_level"], job["salary"],
                job["skills"], job["posted_at"], job["deadline"], job["source_website"],
                job["source_url"], job["description"], job["responsibilities"]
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
    default_deadline = (datetime.utcnow() + timedelta(days=21)).strftime("%Y-%m-%d")

    try:
        r = requests.get("https://www.arbeitnow.com/api/job-board-api", timeout=8)
        if r.status_code == 200:
            for item in r.json().get("data", []):
                title = item.get("title", "")
                desc = re.sub(r"<[^>]+>", " ", item.get("description", "")).strip()
                if is_strict_biomed(title, item.get("company_name", ""), desc):
                    collected.append({
                        "id": f"an-{item.get('slug')}",
                        "title": title,
                        "company": item.get("company_name", "Healthcare Organization"),
                        "location": item.get("location", "Europe"),
                        "category": "Biomedical Engineering",
                        "type": "Remote" if item.get("remote") else "On-site",
                        "experience_level": infer_experience_level(title, desc),
                        "salary": "As Listed on Portal (Competitive)",
                        "skills": "Biomedical, Clinical Engineering, Healthcare Systems",
                        "posted_at": today,
                        "deadline": default_deadline,
                        "source_website": "Arbeitnow",
                        "source_url": item.get("url", "#"),
                        "description": desc[:420] if desc else "Biomedical & clinical engineering role sourced via Arbeitnow.",
                        "responsibilities": "Support clinical/biomedical operations, equipment reliability, and technical compliance as specified by the employer."
                    })
    except Exception as e:
        print(f"Arbeitnow sync note: {e}")

    try:
        r = requests.get("https://remotive.com/api/remote-jobs?search=biomedical", timeout=8)
        if r.status_code == 200:
            for item in r.json().get("jobs", []):
                title = item.get("title", "")
                desc = re.sub(r"<[^>]+>", " ", item.get("description", "")).strip()
                if is_strict_biomed(title, item.get("company_name", ""), desc):
                    collected.append({
                        "id": f"rm-{item.get('id')}",
                        "title": title,
                        "company": item.get("company_name", "MedTech Company"),
                        "location": item.get("candidate_required_location", "Remote"),
                        "category": "Medical Devices",
                        "type": "Remote",
                        "experience_level": infer_experience_level(title, desc),
                        "salary": item.get("salary") or "As Listed on Portal",
                        "skills": "Medical Devices, Clinical, HealthTech",
                        "posted_at": str(item.get("publication_date", today))[:10],
                        "deadline": default_deadline,
                        "source_website": "Remotive",
                        "source_url": item.get("url", "#"),
                        "description": desc[:420] if desc else "Biomedical & medical technology role sourced via Remotive.",
                        "responsibilities": "Execute technical, clinical, or regulatory deliverables per employer guidelines."
                    })
    except Exception as e:
        print(f"Remotive sync note: {e}")

    if ADZUNA_APP_ID and ADZUNA_APP_KEY:
        for country in ["gb", "us", "in"]:
            try:
                r = requests.get(
                    f"https://api.adzuna.com/v1/api/jobs/{country}/search/1",
                    params={"app_id": ADZUNA_APP_ID, "app_key": ADZUNA_APP_KEY, "results_per_page": 20, "what": "biomedical engineer"},
                    timeout=8
                )
                if r.status_code == 200:
                    for item in r.json().get("results", []):
                        title = item.get("title", "Biomedical Engineer")
                        desc = re.sub(r"<[^>]+>", " ", item.get("description", "")).strip()
                        if is_strict_biomed(title, item.get("company", {}).get("display_name", ""), desc):
                            collected.append({
                                "id": f"adz-{country}-{item.get('id')}",
                                "title": title,
                                "company": item.get("company", {}).get("display_name", "Healthcare Org"),
                                "location": item.get("location", {}).get("display_name", country.upper()),
                                "category": "Biomedical Engineering",
                                "type": "On-site",
                                "experience_level": infer_experience_level(title, desc),
                                "salary": "As Listed on Adzuna",
                                "skills": "Biomedical Engineering, Clinical Maintenance",
                                "posted_at": str(item.get("created", today))[:10],
                                "deadline": default_deadline,
                                "source_website": f"Adzuna ({country.upper()})",
                                "source_url": item.get("redirect_url", "#"),
                                "description": desc[:420] if desc else "Biomedical engineering opportunity via Adzuna.",
                                "responsibilities": "Maintain, calibrate, and support medical/clinical equipment."
                            })
            except Exception as e:
                print(f"Adzuna note: {e}")

    if JOOBLE_API_KEY:
        try:
            r = requests.post(
                f"https://jooble.org/api/{JOOBLE_API_KEY}",
                json={"keywords": "biomedical engineer", "location": ""},
                timeout=8
            )
            if r.status_code == 200:
                for item in r.json().get("jobs", []):
                    title = item.get("title", "Biomedical Engineer")
                    desc = re.sub(r"<[^>]+>", " ", item.get("snippet", "")).strip()
                    if is_strict_biomed(title, item.get("company", ""), desc):
                        jid = hashlib.md5(item.get("link", "").encode()).hexdigest()[:12]
                        collected.append({
                            "id": f"jbl-{jid}",
                            "title": title,
                            "company": item.get("company", "Healthcare Org"),
                            "location": item.get("location", "Global"),
                            "category": "Biomedical Engineering",
                            "type": "On-site",
                            "experience_level": infer_experience_level(title, desc),
                            "salary": item.get("salary") or "As Listed on Jooble",
                            "skills": "Biomedical Engineering",
                            "posted_at": str(item.get("updated", today))[:10],
                            "deadline": default_deadline,
                            "source_website": "Jooble",
                            "source_url": item.get("link", "#"),
                            "description": desc[:420] if desc else "Biomedical engineering role via Jooble.",
                            "responsibilities": "Support medical equipment service, calibration, and clinical engineering tasks."
                        })
        except Exception as e:
            print(f"Jooble note: {e}")

    added = save_jobs(collected)
    last_sync_time = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    print(f"[{last_sync_time}] Sync complete. +{added} new biomedical jobs.")

def fetch_daily_rss_feeds():
    collected = []
    today = datetime.utcnow().strftime("%Y-%m-%d")
    default_deadline = (datetime.utcnow() + timedelta(days=21)).strftime("%Y-%m-%d")
    for source_name, rss_url in DAILY_RSS_FEEDS:
        if not rss_url or not rss_url.startswith("http"):
            continue
        try:
            feed = feedparser.parse(rss_url)
            for entry in feed.entries:
                link = getattr(entry, "link", "")
                title = re.sub(r"<[^>]+>", "", getattr(entry, "title", "")).strip()
                desc = re.sub(r"<[^>]+>", " ", getattr(entry, "summary", "")).strip()
                if not link or not is_strict_biomed(title, source_name, desc):
                    continue
                jid = "rss-" + hashlib.md5(link.encode()).hexdigest()[:12]
                collected.append({
                    "id": jid,
                    "title": title,
                    "company": source_name,
                    "location": "Global / Regional",
                    "category": "Biomedical Engineering",
                    "type": "On-site",
                    "experience_level": infer_experience_level(title, desc),
                    "salary": "As Listed on Portal",
                    "skills": "Biomedical, Clinical, Medical Equipment",
                    "posted_at": today,
                    "deadline": default_deadline,
                    "source_website": source_name,
                    "source_url": link,
                    "description": desc[:420] if desc else f"Biomedical opening fetched from {source_name}.",
                    "responsibilities": "Biomedical maintenance, clinical support, or medical device compliance."
                })
        except Exception as e:
            print(f"RSS warning ({source_name}): {e}")
    save_jobs(collected)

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
    exp_level = request.args.get("experience", "ALL")
    today_only = request.args.get("today_only", "false").lower() == "true"

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM jobs ORDER BY posted_at DESC, created_at DESC LIMIT 300").fetchall()
    conn.close()

    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    all_jobs = [dict(r) for r in rows if is_strict_biomed(r["title"] or "", r["company"] or "", r["description"] or "", r["skills"] or "")]
    today_count = sum(1 for j in all_jobs if str(j.get("posted_at", ""))[:10] == today_str)

    jobs = all_jobs
    if today_only:
        jobs = [j for j in jobs if str(j.get("posted_at", ""))[:10] == today_str]
    if category != "ALL":
        jobs = [j for j in jobs if j["category"] == category]
    if work_type != "ALL":
        jobs = [j for j in jobs if j["type"] == work_type]
    if exp_level != "ALL":
        jobs = [j for j in jobs if (j.get("experience_level") or "Experienced").lower() == exp_level.lower()]
    if q:
        jobs = [
            j for j in jobs
            if q in f"{j['title']} {j['company']} {j['location']} {j['skills']} {j['source_website']} {j['description']}".lower()
        ]

    return jsonify({
        "jobs": jobs,
        "today_str": today_str,
        "today_new_count": today_count,
        "last_sync": last_sync_time,
        "active_rss_sources": sum(1 for _, u in DAILY_RSS_FEEDS if u.startswith("http"))
    })

@app.route("/api/jobs", methods=["POST"])
def api_post_job():
    data = request.get_json(force=True) or {}
    today = datetime.utcnow().strftime("%Y-%m-%d")
    deadline = (str(data.get("deadline") or "")).strip() or (datetime.utcnow() + timedelta(days=21)).strftime("%Y-%m-%d")
    title = str(data.get("title", "")).strip()
    company = str(data.get("company", "")).strip()
    skills = str(data.get("skills", "")).strip()
    desc = str(data.get("description", "")).strip() or "Biomedical engineering position."

    if not title or not company:
        return jsonify({"error": "Title and Company are required"}), 400
    if not is_strict_biomed(title, company, desc, skills):
        return jsonify({"error": "Only biomedical engineering / clinical / medical device / life sciences roles are allowed."}), 400

    job = {
        "id": f"bio-custom-{int(datetime.utcnow().timestamp() * 1000)}",
        "title": title,
        "company": company,
        "location": str(data.get("location", "")).strip() or "Global",
        "category": str(data.get("category", "Biomedical Engineering")).strip(),
        "type": str(data.get("type", "On-site")).strip(),
        "experience_level": str(data.get("experience_level") or infer_experience_level(title, desc)).strip(),
        "salary": str(data.get("salary", "")).strip() or "Salary Not Disclosed",
        "skills": skills or "Biomedical Engineering",
        "posted_at": today,
        "deadline": deadline,
        "source_website": str(data.get("source_website") or "BioMedJobs Verified").strip(),
        "source_url": str(data.get("source_url") or "#").strip(),
        "description": desc,
        "responsibilities": str(data.get("responsibilities") or "Execute biomedical technical, maintenance, and quality tasks.").strip()
    }
    save_jobs([job])
    return jsonify({"status": "ok", "job": job}), 201

@app.route("/api/profile", methods=["GET"])
def api_get_profile():
    email = (request.args.get("email") or "").strip().lower()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    if email:
        row = conn.execute("SELECT * FROM profiles WHERE lower(email)=?", (email,)).fetchone()
    else:
        row = conn.execute("SELECT * FROM profiles ORDER BY updated_at DESC LIMIT 1").fetchone()
    conn.close()
    return jsonify({"profile": dict(row) if row else None})

@app.route("/api/profile", methods=["POST"])
def api_save_profile():
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    age = (request.form.get("age") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    location = (request.form.get("location") or "").strip()
    education = (request.form.get("education") or "").strip()
    experience_status = (request.form.get("experience_status") or "Experienced").strip()
    experience_years = (request.form.get("experience_years") or "").strip()
    work_experience = (request.form.get("work_experience") or "").strip()
    skills_input = (request.form.get("skills") or "").strip()

    if not email or not full_name:
        return jsonify({"error": "Full Name and Email are required."}), 400

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    existing = conn.execute("SELECT * FROM profiles WHERE lower(email)=?", (email,)).fetchone()

    resume_filename = existing["resume_filename"] if existing else ""
    resume_path = existing["resume_path"] if existing else ""
    extracted_skills = []

    file = request.files.get("resume")
    if file and file.filename:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", file.filename)
        stored_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{safe_name}"
        filepath = os.path.join(UPLOAD_FOLDER, stored_name)
        file.save(filepath)
        resume_filename = file.filename
        resume_path = filepath
        text = extract_resume_text(filepath)
        extracted_skills = extract_skills_from_text(text, file.filename)

    combined_skills = [s.strip() for s in (skills_input + "," + ", ".join(extracted_skills)).split(",") if s.strip()]
    if not combined_skills and existing and existing["skills"]:
        combined_skills = [s.strip() for s in existing["skills"].split(",") if s.strip()]
    final_skills = ", ".join(sorted(list(set(combined_skills))))

    c = conn.cursor()
    c.execute("""
        INSERT INTO profiles (email, full_name, age, phone, location, education, experience_status, experience_years, work_experience, skills, resume_filename, resume_path, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(email) DO UPDATE SET
            full_name=excluded.full_name,
            age=excluded.age,
            phone=excluded.phone,
            location=excluded.location,
            education=excluded.education,
            experience_status=excluded.experience_status,
            experience_years=excluded.experience_years,
            work_experience=excluded.work_experience,
            skills=excluded.skills,
            resume_filename=excluded.resume_filename,
            resume_path=excluded.resume_path,
            updated_at=CURRENT_TIMESTAMP
    """, (
        email, full_name, age, phone, location, education,
        experience_status, experience_years, work_experience,
        final_skills, resume_filename, resume_path
    ))
    conn.commit()
    saved = dict(conn.execute("SELECT * FROM profiles WHERE lower(email)=?", (email,)).fetchone())
    conn.close()

    return jsonify({
        "status": "ok",
        "message": f"Profile & resume saved for {full_name}! Instant email alerts enabled.",
        "profile": saved
    })

@app.route("/api/applications", methods=["GET"])
def api_get_applications():
    email = (request.args.get("email") or "").strip().lower()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    if email:
        rows = conn.execute(
            "SELECT * FROM applications WHERE lower(applicant_email)=? ORDER BY id DESC",
            (email,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM applications ORDER BY id DESC LIMIT 100").fetchall()
    conn.close()
    return jsonify({"applications": [dict(r) for r in rows]})

@app.route("/api/apply", methods=["POST"])
def api_apply():
    data = request.get_json(force=True) or {}
    today = datetime.utcnow().strftime("%Y-%m-%d")
    job_id = str(data.get("job_id", ""))

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    job = conn.execute("SELECT title, company, source_website FROM jobs WHERE id=?", (job_id,)).fetchone()
    job_title = str(data.get("job_title") or (job["title"] if job else "Biomedical Role")).strip()
    company = str(data.get("company") or (job["company"] if job else "Healthcare Org")).strip()
    source_website = str(data.get("source_website") or (job["source_website"] if job else "BioMedJobs Verified")).strip()

    c = conn.cursor()
    c.execute("""
        INSERT INTO applications (job_id, job_title, company, source_website, applicant_name, applicant_email, qualification, cover_note, applied_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        job_id,
        job_title,
        company,
        source_website,
        str(data.get("applicant_name", "")).strip(),
        str(data.get("applicant_email", "")).strip().lower(),
        str(data.get("qualification", "")).strip(),
        str(data.get("cover_note", "")).strip(),
        today
    ))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "applied_at": today})

@app.route("/api/sync-now", methods=["POST"])
def api_sync_now():
    fetch_api_jobs()
    fetch_daily_rss_feeds()
    return jsonify({"status": "ok", "last_sync": last_sync_time})

init_db()
save_jobs(INITIAL_BIOMED_JOBS)

scheduler = BackgroundScheduler()
scheduler.add_job(func=fetch_api_jobs, trigger="interval", minutes=5, id="api_sync_v3")
scheduler.add_job(func=fetch_daily_rss_feeds, trigger="interval", hours=24, id="rss_sync_v3")
scheduler.start()

if __name__ == "__main__":
    fetch_api_jobs()
    fetch_daily_rss_feeds()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
