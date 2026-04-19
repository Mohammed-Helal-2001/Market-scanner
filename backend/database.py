import sqlite3
import json
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent / "reports.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            company TEXT NOT NULL,
            objective TEXT NOT NULL,
            result TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            language TEXT DEFAULT 'en'
        )
    ''')
    conn.commit()
    conn.close()
    print("✅ Database initialized")

def save_report(report_id, company, objective, result, language='en'):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO reports (id, company, objective, result, timestamp, language)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (report_id, company, objective, json.dumps(result, ensure_ascii=False), datetime.now().isoformat(), language))
    conn.commit()
    conn.close()

def get_all_reports():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT id, company, objective, timestamp, language FROM reports ORDER BY timestamp DESC')
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "company": r[1], "objective": r[2], "timestamp": r[3], "language": r[4]} for r in rows]

def get_report_by_id(report_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT id, company, objective, result, timestamp, language FROM reports WHERE id = ?', (report_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"id": row[0], "company": row[1], "objective": row[2], "result": json.loads(row[3]), "timestamp": row[4], "language": row[5]}
    return None

def get_stats():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM reports')
    total = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(DISTINCT company) FROM reports')
    unique = cursor.fetchone()[0]
    conn.close()
    return {"total_reports": total, "unique_companies": unique}

init_db()