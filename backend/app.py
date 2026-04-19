from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
import uuid
import threading
import webbrowser
import os
import json
from datetime import datetime
from database import save_report, get_all_reports, get_report_by_id, get_stats
from intelligence import radar

app = Flask(__name__, static_folder='../frontend', static_url_path='')
CORS(app)

tasks = {}
reports_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'reports')
os.makedirs(reports_dir, exist_ok=True)

@app.route('/')
def serve_frontend():
    return send_from_directory('../frontend', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('../frontend', path)

@app.route('/api/advanced_search', methods=['POST'])
def advanced_search():
    data = request.json
    industry = data.get('industry', '').strip()
    location = data.get('location', '').strip()
    
    if not industry or not location:
        return jsonify({"error": "Industry and location required"}), 400
    
    companies = radar.advanced_search(industry, location)
    return jsonify({"companies": companies, "industry": industry, "location": location})

@app.route('/api/analyze', methods=['POST'])
def analyze():
    data = request.json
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

@app.route('/api/reports/<report_id>', methods=['GET'])
def report_detail(report_id):
    report = get_report_by_id(report_id)
    if not report:
        return jsonify({"error": "Not found"}), 404
    return jsonify(report)

@app.route('/api/export/<report_id>/json', methods=['GET'])
def export_json(report_id):
    report = get_report_by_id(report_id)
    if not report:
        return jsonify({"error": "Not found"}), 404
    filename = f"{report['company']}_{report_id[:8]}.json"
    filepath = os.path.join(reports_dir, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    return send_file(filepath, as_attachment=True, download_name=filename)

@app.route('/api/export/<report_id>/txt', methods=['GET'])
def export_txt(report_id):
    report = get_report_by_id(report_id)
    if not report:
        return jsonify({"error": "Not found"}), 404
    filename = f"{report['company']}_{report_id[:8]}.txt"
    filepath = os.path.join(reports_dir, filename)
    analysis = report.get('result', {}).get('analysis', report.get('result', {}))
    content = f"""IntelliRadar Report
Company: {report['company']}
Objective: {report['objective']}
Generated: {report['timestamp']}
Language: {report.get('language', 'en')}

KEY FINDINGS:
{analysis.get('key_findings', 'N/A')}

SENTIMENT:
{analysis.get('sentiment', 'neutral')} (Confidence: {analysis.get('confidence_level', 50)}%)

RECOMMENDATIONS:
{analysis.get('recommendations', 'N/A')}

SOURCES:
{chr(10).join(report.get('sources', ['No sources']))}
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
        
        filename = f"{report['company']}_{report_id[:8]}.pdf"
        filepath = os.path.join(reports_dir, filename)
        analysis = report.get('result', {}).get('analysis', report.get('result', {}))
        
        doc = SimpleDocTemplate(filepath, pagesize=letter)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=20, textColor=colors.HexColor('#667eea'))
        story = []
        story.append(Paragraph(f"IntelliRadar Report", title_style))
        story.append(Spacer(1, 20))
        story.append(Paragraph(f"<b>Company:</b> {report['company']}", styles['Normal']))
        story.append(Paragraph(f"<b>Objective:</b> {report['objective']}", styles['Normal']))
        story.append(Paragraph(f"<b>Generated:</b> {report['timestamp']}", styles['Normal']))
        story.append(Spacer(1, 20))
        story.append(Paragraph("<b>Key Findings:</b>", styles['Heading2']))
        story.append(Paragraph(analysis.get('key_findings', 'N/A'), styles['Normal']))
        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>Sentiment:</b>", styles['Heading2']))
        story.append(Paragraph(f"{analysis.get('sentiment', 'neutral')} (Confidence: {analysis.get('confidence_level', 50)}%)", styles['Normal']))
        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>Recommendations:</b>", styles['Heading2']))
        story.append(Paragraph(analysis.get('recommendations', 'N/A'), styles['Normal']))
        doc.build(story)
        return send_file(filepath, as_attachment=True, download_name=filename)
    except ImportError:
        return jsonify({"error": "ReportLab not installed"}), 500

@app.route('/api/stats', methods=['GET'])
def stats():
    return jsonify(get_stats())

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"})

@app.route('/api/search_companies', methods=['POST'])
def search_companies():
    """Search for companies with pagination - returns ONLY names"""
    data = request.json
    industry = data.get('industry', '').strip()
    location = data.get('location', '').strip()
    limit = data.get('limit', 10)
    start = data.get('start', 0)
    
    if not industry or not location:
        return jsonify({"error": "Industry and location required"}), 400
    
    companies = radar.search_all_companies(industry, location, limit, start)
    return jsonify({
        "companies": companies,
        "industry": industry,
        "location": location,
        "limit": limit,
        "start": start,
        "has_more": len(companies) == limit  # If we got exactly 'limit' results, there might be more
    })
    
if __name__ == '__main__':
    webbrowser.open('http://localhost:5000')
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║     🚀 IntelliRadar - Running on http://localhost:5000      ║
    ║     Press CTRL+C to stop                                    ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    app.run(host='0.0.0.0', port=5000, debug=False)