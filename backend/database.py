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
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS saved_searches (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            industry TEXT NOT NULL,
            location TEXT NOT NULL,
            result_count INTEGER NOT NULL,
            results TEXT NOT NULL,
            map_center TEXT,
            created_at TEXT NOT NULL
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
    cursor.execute('SELECT id, company, objective, result, timestamp, language FROM reports ORDER BY timestamp DESC')
    rows = cursor.fetchall()
    conn.close()
    reports = []
    for row in rows:
        result = json.loads(row[3])
        analysis = result.get('analysis', result) if isinstance(result, dict) else {}
        reports.append({
            "id": row[0], "company": row[1], "objective": row[2],
            "timestamp": row[4], "language": row[5],
            "mode": result.get('mode', 'unknown') if isinstance(result, dict) else 'unknown',
            "source_count": len(result.get('sources', [])) if isinstance(result, dict) else 0,
            "confidence_level": analysis.get('confidence_level', 0) if isinstance(analysis, dict) else 0
        })
    return reports

def get_report_by_id(report_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT id, company, objective, result, timestamp, language FROM reports WHERE id = ?', (report_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"id": row[0], "company": row[1], "objective": row[2], "result": json.loads(row[3]), "timestamp": row[4], "language": row[5]}
    return None

def delete_report(report_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute('DELETE FROM reports WHERE id = ?', (report_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted

def get_stats():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM reports')
    total = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(DISTINCT company) FROM reports')
    unique = cursor.fetchone()[0]
    conn.close()
    return {"total_reports": total, "unique_companies": unique}

def save_search(search_id, name, industry, location, results, map_center):
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''
        INSERT INTO saved_searches (id, name, industry, location, result_count, results, map_center, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        search_id, name, industry, location, len(results),
        json.dumps(results, ensure_ascii=False),
        json.dumps(map_center, ensure_ascii=False) if map_center else None,
        datetime.now().isoformat()
    ))
    conn.commit()
    conn.close()

def get_saved_searches():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute('''
        SELECT id, name, industry, location, result_count, created_at
        FROM saved_searches ORDER BY created_at DESC
    ''').fetchall()
    conn.close()
    return [{
        "id": row[0], "name": row[1], "industry": row[2], "location": row[3],
        "result_count": row[4], "created_at": row[5]
    } for row in rows]

def get_saved_search(search_id):
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute('''
        SELECT id, name, industry, location, result_count, results, map_center, created_at
        FROM saved_searches WHERE id = ?
    ''', (search_id,)).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row[0], "name": row[1], "industry": row[2], "location": row[3],
        "result_count": row[4], "results": json.loads(row[5]),
        "map_center": json.loads(row[6]) if row[6] else None,
        "created_at": row[7]
    }

def delete_saved_search(search_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute('DELETE FROM saved_searches WHERE id = ?', (search_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted

init_db()
