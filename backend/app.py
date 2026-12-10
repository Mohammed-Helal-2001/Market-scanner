from flask import Flask, request, jsonify, send_from_directory, send_file
from werkzeug.utils import secure_filename
import uuid
import threading
import webbrowser
import os
import json
from xml.sax.saxutils import escape
from datetime import datetime
from database import save_report, get_all_reports, get_report_by_id, get_stats, save_search, get_saved_searches, get_saved_search, delete_report, delete_saved_search
from intelligence import radar

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(PROJECT_ROOT, 'frontend')
app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path='')
tasks = {}
reports_dir = os.path.join(PROJECT_ROOT, 'reports')
os.makedirs(reports_dir, exist_ok=True)

def pdf_text(value):
    text = str(value)
    if not any('\u0600' <= char <= '\u06ff' for char in text):
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        return text

@app.route('/')
def serve_frontend():
    return send_from_directory(PROJECT_ROOT, 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory(FRONTEND_DIR, path)

@app.route('/api/advanced_search', methods=['POST'])
def advanced_search():
    return maps_search()

def maps_search():
    data = request.get_json(silent=True) or {}
    industry, location = str(data.get('industry', '')).strip(), str(data.get('location', '')).strip()
    try:
        limit, start = min(20, max(1, int(data.get('limit', 20)))), max(0, int(data.get('start', 0)))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid pagination values."}), 400
    if not industry or not location:
        return jsonify({"error": "Industry and location are required."}), 400
    try:
        result = radar.search_map_places(industry, location, limit, start)
        return jsonify({**result, "industry": industry, "location": location, "start": start, "limit": limit})
    except RuntimeError as error:
        return jsonify({"error": str(error)}), 503
    except Exception as error:
        app.logger.exception("Google Maps discovery failed")
        return jsonify({"error": f"Google Maps search failed: {error}"}), 502

@app.route('/api/maps/search', methods=['POST'])
@app.route('/api/search_companies', methods=['POST'])
def search_companies():
    return maps_search()

@app.route('/api/maps/place/<path:place_id>', methods=['GET'])
def map_place_detail(place_id):
    try:
        return jsonify({"place": radar.get_map_place(place_id)})
    except LookupError as error:
        return jsonify({"error": str(error)}), 404
    except RuntimeError as error:
        return jsonify({"error": str(error)}), 503
    except Exception as error:
        app.logger.exception("Google Maps place detail failed")
        return jsonify({"error": f"Could not load Google Maps profile: {error}"}), 502

@app.route('/api/saved-searches', methods=['GET', 'POST'])
def saved_search_collection():
    if request.method == 'GET':
        return jsonify({"searches": get_saved_searches()})
    data = request.get_json(silent=True) or {}
    name = str(data.get('name', '')).strip()
    industry, location = str(data.get('industry', '')).strip(), str(data.get('location', '')).strip()
    results = data.get('results') if isinstance(data.get('results'), list) else []
    if not name or not industry or not location:
        return jsonify({"error": "Name, industry, and location are required."}), 400
    if any(not x.get('place_id') or not isinstance(x.get('latitude'), (int, float)) or not isinstance(x.get('longitude'), (int, float)) for x in results):
        return jsonify({"error": "Search contains an invalid place and cannot be saved."}), 400
    search_id = str(uuid.uuid4())
    save_search(search_id, name[:120], industry, location, results, data.get('map_center'))
    return jsonify({"id": search_id, "name": name[:120], "result_count": len(results)}), 201

@app.route('/api/saved-searches/<search_id>', methods=['GET', 'DELETE'])
def saved_search_detail(search_id):
    if request.method == 'DELETE':
        return (jsonify({"deleted": True}), 200) if delete_saved_search(search_id) else (jsonify({"error": "Saved search not found."}), 404)
    result = get_saved_search(search_id)
    return (jsonify(result), 200) if result else (jsonify({"error": "Saved search not found."}), 404)

@app.route('/api/analyze', methods=['POST'])
def analyze():
    data = request.get_json(silent=True) or {}
    company = data.get('company', '').strip()
    objective = data.get('objective', '').strip()
    language = data.get('language', 'en')
    
    if not company or not objective:
        return jsonify({"error": "Company and objective required"}), 400
    
    task_id = str(uuid.uuid4())
    tasks[task_id] = {"status": "processing", "company": company, "objective": objective}
    
    def do_work():
        try:
            result = radar.analyze(company, objective, language)
            tasks[task_id] = {"status": "completed", "result": result, "company": company, "objective": objective, "language": language}
            save_report(task_id, company, objective, result, language)
        except Exception as e:
            tasks[task_id] = {"status": "failed", "error": str(e)}
    
    threading.Thread(target=do_work).start()
    return jsonify({"task_id": task_id, "status": "processing"})

@app.route('/api/status/<task_id>', methods=['GET'])
def status(task_id):
    if task_id not in tasks:
        return jsonify({"error": "Not found"}), 404
    return jsonify(tasks[task_id])

@app.route('/api/reports', methods=['GET'])
def reports():
    return jsonify({"reports": get_all_reports()})

@app.route('/api/reports/<report_id>', methods=['GET', 'DELETE'])
def report_detail(report_id):
    if request.method == 'DELETE':
        return (jsonify({"deleted": True}), 200) if delete_report(report_id) else (jsonify({"error": "Report not found."}), 404)
    report = get_report_by_id(report_id)
    if not report:
        return jsonify({"error": "Not found"}), 404
    return jsonify(strip_legacy_qualification(report))

def report_value_text(value, key='text'):
    if isinstance(value, dict):
        text = str(value.get(key, ''))
        refs = value.get('source_ids', [])
        return f"{text} [{', '.join(refs)}]" if refs else text
    return str(value or '')

def strip_legacy_qualification(report):
    cleaned = dict(report)
    result = dict(cleaned.get('result', {}))
    legacy_fields = ('fit_assessment', 'fit_rationale', 'need_signals', 'public_contacts', 'recommended_next_step')
    if isinstance(result.get('analysis'), dict):
        analysis = dict(result['analysis'])
        for field in legacy_fields:
            analysis.pop(field, None)
        result['analysis'] = analysis
    else:
        for field in legacy_fields:
            result.pop(field, None)
    cleaned['result'] = result
    return cleaned

@app.route('/api/export/<report_id>/json', methods=['GET'])
def export_json(report_id):
    report = get_report_by_id(report_id)
    if not report:
        return jsonify({"error": "Not found"}), 404
    filename = f"{secure_filename(report['company']) or 'company'}_{report_id[:8]}.json"
    filepath = os.path.join(reports_dir, filename)
    report = strip_legacy_qualification(report)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    return send_file(filepath, as_attachment=True, download_name=filename)

@app.route('/api/export/<report_id>/txt', methods=['GET'])
def export_txt(report_id):
    report = get_report_by_id(report_id)
    if not report:
        return jsonify({"error": "Not found"}), 404
    filename = f"{secure_filename(report['company']) or 'company'}_{report_id[:8]}.txt"
    filepath = os.path.join(reports_dir, filename)
    result = report.get('result', {})
    analysis = result.get('analysis', result)
    sources = result.get('sources', report.get('sources', []))
    content = f"""OpportunityIQ Company Research Report
Company: {report['company']}
Research question: {report['objective']}
Generated: {report['timestamp']}
Language: {report.get('language', 'en')}
Mode: {result.get('mode', 'unknown')}

ANSWER TO THE RESEARCH QUESTION:
{report_value_text(analysis.get('research_answer')) or 'No source-backed answer was returned.'}

COMPANY OVERVIEW:
{report_value_text(analysis.get('company_summary'), 'text') or 'No source-backed summary available.'}

COMPANY HISTORY:
{report_value_text(analysis.get('company_history'), 'text') or 'Not found in the available sources.'}

EMPLOYEE COUNT:
{report_value_text(analysis.get('employee_count'), 'value') or 'Not found in the available sources.'}

DEPARTMENTS:
{json.dumps(analysis.get('departments', []), indent=2, ensure_ascii=False)}

SOCIAL AND LINKEDIN PROFILES:
{json.dumps(analysis.get('social_profiles', []), indent=2, ensure_ascii=False)}

OTHER PROFILE FACTS:
{json.dumps(analysis.get('profile_facts', analysis.get('evidence_facts', [])), indent=2, ensure_ascii=False)}

NOT FOUND IN AVAILABLE SOURCES:
{json.dumps(analysis.get('unknowns', []), indent=2, ensure_ascii=False)}

SOURCE CONFIDENCE: {analysis.get('confidence_level', 0)}%

SOURCES:
{chr(10).join([f'[S{index}] {source}' for index, source in enumerate(sources, start=1)] or ['No sources retrieved'])}
"""
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    return send_file(filepath, as_attachment=True, download_name=filename)

@app.route('/api/export/<report_id>/pdf', methods=['GET'])
def export_pdf(report_id):
    report = get_report_by_id(report_id)
    if not report:
        return jsonify({"error": "Not found"}), 404
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        
        filename = f"{secure_filename(report['company']) or 'company'}_{report_id[:8]}.pdf"
        filepath = os.path.join(reports_dir, filename)
        analysis = report.get('result', {}).get('analysis', report.get('result', {}))
        
        regular_font, bold_font = 'Helvetica', 'Helvetica-Bold'
        regular_path, bold_path = r'C:\Windows\Fonts\arial.ttf', r'C:\Windows\Fonts\arialbd.ttf'
        if os.path.exists(regular_path) and os.path.exists(bold_path):
            pdfmetrics.registerFont(TTFont('OpportunityArial', regular_path))
            pdfmetrics.registerFont(TTFont('OpportunityArial-Bold', bold_path))
            pdfmetrics.registerFontFamily('OpportunityArial', normal='OpportunityArial', bold='OpportunityArial-Bold', italic='OpportunityArial', boldItalic='OpportunityArial-Bold')
            regular_font, bold_font = 'OpportunityArial', 'OpportunityArial-Bold'
        doc = SimpleDocTemplate(filepath, pagesize=letter, leftMargin=42, rightMargin=42, topMargin=38, bottomMargin=38)
        styles = getSampleStyleSheet()
        styles['Normal'].fontName = regular_font
        styles['Normal'].fontSize = 9
        styles['Normal'].leading = 11
        styles['Heading2'].fontName = bold_font
        styles['Heading2'].fontSize = 11
        styles['Heading2'].leading = 13
        styles['Heading2'].spaceBefore = 6
        styles['Heading2'].spaceAfter = 3
        title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontName=bold_font, fontSize=18, leading=21, textColor=colors.HexColor('#246a9b'), spaceAfter=2)
        story = []
        story.append(Paragraph("OpportunityIQ Company Research Report", title_style))
        story.append(Spacer(1, 5))
        story.append(Paragraph(f"<b>Company:</b> {escape(pdf_text(report['company']))}", styles['Normal']))
        story.append(Paragraph(f"<b>Research question:</b> {escape(pdf_text(report['objective']))}", styles['Normal']))
        story.append(Paragraph(f"<b>Generated:</b> {report['timestamp']}", styles['Normal']))
        story.append(Spacer(1, 8))
        story.append(Paragraph("<b>Answer to the research question:</b>", styles['Heading2']))
        story.append(Paragraph(escape(pdf_text(report_value_text(analysis.get('research_answer')) or 'No source-backed answer was returned.')).replace('\n', '<br/>'), styles['Normal']))
        story.append(Paragraph("<b>Company Overview:</b>", styles['Heading2']))
        story.append(Paragraph(escape(pdf_text(report_value_text(analysis.get('company_summary')) or 'No source-backed summary available.')).replace('\n', '<br/>'), styles['Normal']))
        for heading, value in [("Company History", report_value_text(analysis.get('company_history')) or 'Not found in the available sources.'), ("Employee Count", report_value_text(analysis.get('employee_count', {}), 'value') or 'Not found in the available sources.')]:
            story.append(Paragraph(f"<b>{heading}:</b>", styles['Heading2']))
            story.append(Paragraph(escape(pdf_text(value)), styles['Normal']))
        profile_groups = [
            ("Departments", analysis.get('departments', []), "department"),
            ("Social and LinkedIn Profiles", analysis.get('social_profiles', []), "social"),
            ("Other Profile Facts", analysis.get('profile_facts', analysis.get('evidence_facts', [])), "fact"),
            ("Not Found in Available Sources", analysis.get('unknowns', []), "unknown")
        ]
        for heading, values, kind in profile_groups:
            story.append(Paragraph(f"<b>{heading}:</b>", styles['Heading2']))
            if not values:
                story.append(Paragraph("None identified from the available sources.", styles['Normal']))
            for item in values:
                if isinstance(item, dict):
                    if kind == "department":
                        text = item.get("name", "")
                        if item.get("description"):
                            text += f". {item['description']}"
                    elif kind == "social":
                        text = f"{item.get('platform', 'Profile')}: {item.get('url', '')}"
                    else:
                        text = item.get("fact", "")
                    if item.get("source_ids"):
                        text += f" [{', '.join(item['source_ids'])}]"
                else:
                    text = str(item)
                story.append(Paragraph(escape(pdf_text(text)), styles['Normal']))
            story.append(Spacer(1, 3))
        story.append(Paragraph("<b>Source confidence:</b> " + escape(str(analysis.get('confidence_level', 0))) + "%", styles['Normal']))
        source_links = report.get('result', {}).get('sources', [])
        if source_links:
            story.append(Spacer(1, 4))
            story.append(Paragraph("Sources", styles['Heading2']))
            for index, source in enumerate(source_links, start=1):
                story.append(Paragraph(escape(f"[S{index}] {source}"), styles['Normal']))
        doc.build(story)
        return send_file(filepath, as_attachment=True, download_name=filename)
    except ImportError:
        return jsonify({"error": "ReportLab not installed"}), 500

@app.route('/api/stats', methods=['GET'])
def stats():
    return jsonify(get_stats())

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({
        "status": "ok",
        "integrations": {
            "deepseek": bool(radar.deepseek_key),
            "serpapi": bool(radar.serpapi_key),
            "firecrawl": bool(radar.firecrawl_key)
        }
    })

if __name__ == '__main__':
    threading.Timer(1.0, lambda: webbrowser.open('http://127.0.0.1:5000')).start()
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║     🚀 OpportunityIQ - Running on http://127.0.0.1:5000      ║
    ║     Press CTRL+C to stop                                     ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    app.run(host='127.0.0.1', port=5000, debug=False)
