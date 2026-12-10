# OpportunityIQ - Pre-construction Intelligence Prototype

OpportunityIQ is an early-access preconstruction research workspace. This implementation includes a provider profile, research brief, organization discovery, AI-assisted company analysis, saved pipeline, source library, report exports, and a local human-review checkpoint. The attached system map remains the broader product vision. Weighted opportunity scoring, evidence-backed solution matching, and automated business-signal detection are not implemented yet.

## Features

- **Provider profile**: Store services, strengths, target markets, and ideal project context in the local browser
- **Research brief**: Search organizations by sector and geography, then analyze selected candidates against a question
- **Intelligence workspace**: Review findings, source links, confidence, recommended next steps, and analysis status
- **Pipeline and evidence library**: Search saved reports, filter by source mode, and revisit available evidence
- **Review checkpoint**: Mark reports reviewed in the current browser
- **Exports**: Download reports in PDF, TXT, or JSON

## Project Structure

```
OpportunityIQ/
├── index.html              # Main interface served by Flask
├── backend/
│   ├── app.py              # Flask application server
│   ├── database.py         # Database operations for reports
│   ├── intelligence.py     # AI-powered search and analysis logic
│   └── requirements.txt    # Python dependencies
├── frontend/
│   ├── index.html          # Matching interface copy
│   ├── app.js              # Workspace interactions
│   ├── script.js           # Previous interface script, retained for reference
│   └── style.css           # Workspace design system and responsive layout
├── reports/                # Directory for exported reports
└── diagrams/               # Directory for project diagrams
```

## Diagrams

The `diagrams/` directory contains visual representations of the project architecture and data flow:

- `architecture.md`: High-level architecture diagram showing the components and their interactions.
- `data_flow.md`: Data flow diagram illustrating how data moves through the application from user input to report generation.

These diagrams are created using Mermaid syntax and can be viewed in any Markdown viewer that supports Mermaid.

## Prerequisites

- Python 3.8 or higher
- API Keys for:
  - DeepSeek AI (for company search and analysis)
  - SERPAPI (for web search)
  - Firecrawl (for web scraping)

## Installation

1. Clone or download the project to your local machine.


2. Create and activate a virtual environment from the project root:
   ```
   python -m venv venv
   # On Windows, if activation fails, run this first in PowerShell:
   # Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
   # On macOS/Linux: source venv/bin/activate
   ```

3. Install the required Python packages:
   ```
   pip install -r backend/requirements.txt
   ```

4. Copy `backend/.env.example` to `backend/.env` and add your API keys:
   ```
   SERPAPI_KEY=your_serpapi_key_here
   FIRECRAWL_API_KEY=your_firecrawl_key_here
   DEEPSEEK_API_KEY=your_deepseek_key_here
   ```

## Running the Application on Windows

Double-click `تشغيل_الماسح.bat` in the project folder. On first launch it creates the virtual environment if needed, installs dependencies when missing, and starts the web application. The browser opens automatically. Close the command window to stop the server.

Source-assisted analysis requires all three API keys in `backend/.env`:

```
DEEPSEEK_API_KEY=your_deepseek_key_here
SERPAPI_KEY=your_serpapi_key_here
FIRECRAWL_API_KEY=your_firecrawl_key_here
```

Without the required keys, the app still runs locally, but company search falls back to demo entries and analysis is clearly labelled as a placeholder. Do not treat demo output as market research.

## Running the Application Manually

1. From the backend directory, run the Flask application:
   ```
   python app.py
   ```

2. Open your web browser and navigate to `http://127.0.0.1:5000`

3. The application will automatically open in your default browser.

## Usage

1. **Provider profile**: Add your services, target markets, and ideal project profile in Workspace Settings.

2. **Opportunity finder**: Enter a sector, geography, and research question. Add provider context if it is relevant.

3. **Company intelligence**: Select a candidate to generate an analysis. Review its mode, findings, available sources, and confidence.

4. **Pipeline and evidence**: Reopen saved analysis, mark your review checkpoint, and export reports in PDF, TXT, or JSON.

## API Endpoints

- `POST /api/advanced_search`: Search for companies by industry and location
- `POST /api/analyze`: Analyze a specific company
- `GET /api/status/<task_id>`: Check analysis status
- `GET /api/reports`: Get all saved reports
- `GET /api/reports/<report_id>`: Get specific report details
- `GET /api/export/<report_id>/json`: Export report as JSON
- `GET /api/export/<report_id>/txt`: Export report as TXT

## Technologies Used

- **Backend**: Flask (Python web framework)
- **Frontend**: HTML, CSS, JavaScript
- **AI Integration**: DeepSeek AI, SERPAPI, Firecrawl
- **Database**: SQLite (via Python's built-in `sqlite3` module)
- **Styling**: Custom CSS with responsive design

## Potential Issues

- **API Key Errors**: Ensure all required API keys (DeepSeek, SERPAPI, Firecrawl) are correctly set in the `.env` file. Missing or invalid keys will cause search and analysis to fail.  
  **Solution**: Check and update the `.env` file with valid API keys. Refer to the API documentation for key generation.

- **Network Connectivity**: The application requires internet access for AI queries and web scraping. Poor connection may lead to timeouts or incomplete results.  
  **Solution**: Ensure stable internet connection. Retry the operation or check network settings.

- **Rate Limits**: API services may have rate limits. Excessive requests could result in temporary blocks or errors.  
  **Solution**: Wait for the rate limit to reset or reduce the frequency of requests. Consider upgrading API plans if needed.

- **Data Accuracy**: AI-generated results are based on available data and may not always be 100% accurate. Verify information from multiple sources.  
  **Solution**: Cross-verify information with official sources or run additional analyses.

- **Browser Compatibility**: The web interface is optimized for modern browsers. Older browsers may have display issues.  
  **Solution**: Use a modern browser like Chrome, Firefox, or Edge. Update your browser to the latest version.

- **Large Reports**: Generating reports for complex companies may take time and consume significant API resources.  
  **Solution**: Be patient during processing. For large reports, consider breaking down the analysis into smaller parts.



# OpportunityIQ

## Live market map discovery

The Opportunity Finder searches Google Maps through SerpApi. It plots only returned business listings that include a stable Maps identifier and valid latitude and longitude. It does not invent fallback companies. Select a listing to view its available profile fields, images, contact information, and source links. Searches can be saved to the local SQLite database and reopened later.

Configure `SERPAPI_KEY` in `backend/.env` to enable live map search and place details. A Google Maps search is sent only when the user selects Find, and opening a business profile sends a separate place-details request. SerpApi usage may be billable under the account plan. Without the key, search returns an explicit configuration error rather than example results.

The map uses Leaflet with the OpenStreetMap tile service and includes required map attribution. Map tiles load for the visible map area as users pan or zoom.
