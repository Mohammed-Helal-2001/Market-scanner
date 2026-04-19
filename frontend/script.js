// script.js - IntelliRadar Full RTL Support

const API = 'http://localhost:5000';
let currentTask = null;
let interval = null;
let lang = localStorage.getItem('lang') || 'en';
let theme = localStorage.getItem('theme') || 'light';

const translations = {
    en: {
        appName: "IntelliRadar",
        analyze: "Analyze",
        history: "History",
        stats: "Statistics",
        company: "Company Name",
        objective: "What do you want to know?",
        companyPlaceholder: "e.g., Apple, Tesla",
        objectivePlaceholder: "e.g., latest products, revenue",
        start: "Start Analysis",
        clear: "Clear",
        processing: "Processing...",
        keyFindings: "Key Findings",
        sentiment: "Sentiment",
        confidence: "Confidence Level",
        recommendations: "Recommendations",
        sources: "Sources",
        positive: "Positive",
        negative: "Negative",
        neutral: "Neutral",
        totalReports: "Total Reports",
        uniqueCompanies: "Unique Companies",
        noReports: "No reports yet. Start by analyzing a company!",
        errorLoading: "Error loading data"
    },
    ar: {
        appName: "إنتيلي رادار",
        analyze: "تحليل",
        history: "التاريخ",
        stats: "الإحصائيات",
        company: "اسم الشركة",
        objective: "ماذا تريد معرفة؟",
        companyPlaceholder: "مثال: Apple, Tesla",
        objectivePlaceholder: "مثال: أحدث المنتجات، الإيرادات",
        start: "ابدأ التحليل",
        clear: "مسح",
        processing: "جاري المعالجة...",
        keyFindings: "النتائج الرئيسية",
        sentiment: "تحليل المشاعر",
        confidence: "مستوى الثقة",
        recommendations: "التوصيات",
        sources: "المصادر",
        positive: "إيجابي",
        negative: "سلبي",
        neutral: "محايد",
        totalReports: "إجمالي التقارير",
        uniqueCompanies: "شركات فريدة",
        noReports: "لا توجد تقارير بعد. ابدأ بتحليل شركة!",
        errorLoading: "خطأ في تحميل البيانات"
    }
};

function t(key) {
    return translations[lang][key] || key;
}

function applyLanguage() {
    // Logo text
    const logoText = document.querySelector('.logo span:last-child');
    if (logoText) logoText.innerText = t('appName');
    
    // Navigation buttons
    const navBtns = document.querySelectorAll('.nav-btn');
    if (navBtns[0]) navBtns[0].innerHTML = `🔍 ${t('analyze')}`;
    if (navBtns[1]) navBtns[1].innerHTML = `📜 ${t('history')}`;
    if (navBtns[2]) navBtns[2].innerHTML = `📊 ${t('stats')}`;
    
    // Main heading
    const mainHeading = document.querySelector('#analyze .card h2');
    if (mainHeading) {
        mainHeading.innerHTML = lang === 'ar' ? '🚀 ذكاء اصطناعي لتحليل الأعمال' : '🚀 AI Business Intelligence';
    }
    
    // Form labels
    const labels = document.querySelectorAll('#analyze .card .input-group label');
    if (labels[0]) labels[0].innerHTML = `🏢 ${t('company')}`;
    if (labels[1]) labels[1].innerHTML = `🎯 ${t('objective')}`;
    
    // Input placeholders
    const companyInput = document.getElementById('company');
    if (companyInput) companyInput.placeholder = t('companyPlaceholder');
    
    const objectiveInput = document.getElementById('objective');
    if (objectiveInput) objectiveInput.placeholder = t('objectivePlaceholder');
    
    // Buttons
    const analyzeBtn = document.getElementById('analyzeBtn');
    if (analyzeBtn) analyzeBtn.innerText = t('start');
    
    const clearBtn = document.getElementById('clearBtn');
    if (clearBtn) clearBtn.innerText = t('clear');
    
    // History heading
    const historyHeading = document.querySelector('#history .card h2');
    if (historyHeading) historyHeading.innerHTML = lang === 'ar' ? '📜 تاريخ التقارير' : '📜 Report History';
    
    // Stats heading
    const statsHeading = document.querySelector('#stats .card h2');
    if (statsHeading) statsHeading.innerHTML = lang === 'ar' ? '📊 إحصائيات النظام' : '📊 System Statistics';
    
    // Language buttons active state
    document.querySelectorAll('.lang-btn').forEach(btn => {
        if (btn.dataset.lang === lang) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
    
    // RTL / LTR
    if (lang === 'ar') {
        document.body.setAttribute('dir', 'rtl');
        document.body.style.textAlign = 'right';
        // Fix borders for RTL
        document.querySelectorAll('.finding').forEach(el => {
            el.style.borderLeft = 'none';
            el.style.borderRight = '4px solid #667eea';
        });
    } else {
        document.body.setAttribute('dir', 'ltr');
        document.body.style.textAlign = 'left';
        document.querySelectorAll('.finding').forEach(el => {
            el.style.borderRight = 'none';
            el.style.borderLeft = '4px solid #667eea';
        });
    }
    
    localStorage.setItem('lang', lang);
    
    // Reload data to update language
    if (document.getElementById('history') && document.getElementById('history').classList.contains('active')) {
        loadReports();
    }
    if (document.getElementById('stats') && document.getElementById('stats').classList.contains('active')) {
        loadStats();
    }
}

function switchLanguage(l) {
    lang = l;
    applyLanguage();
}

function applyTheme() {
    if (theme === 'dark') {
        document.body.classList.add('dark');
        const themeBtn = document.querySelector('#themeToggle');
        if (themeBtn) themeBtn.innerText = '☀️';
    } else {
        document.body.classList.remove('dark');
        const themeBtn = document.querySelector('#themeToggle');
        if (themeBtn) themeBtn.innerText = '🌙';
    }
    localStorage.setItem('theme', theme);
}

function toggleTheme() {
    theme = theme === 'dark' ? 'light' : 'dark';
    applyTheme();
}

function showTab(tab) {
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    const selectedTab = document.getElementById(tab);
    if (selectedTab) selectedTab.classList.add('active');
    
    document.querySelectorAll('.nav-btn').forEach(btn => {
        if (btn.dataset.tab === tab) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
    
    if (tab === 'history') loadReports();
    if (tab === 'stats') loadStats();
}

function displayResults(analysis, sources = []) {
    const sentiment = analysis.sentiment || 'neutral';
    let sentimentText = '';
    let sentimentColor = '';
    
    if (lang === 'ar') {
        if (sentiment === 'positive') sentimentText = 'إيجابي';
        else if (sentiment === 'negative') sentimentText = 'سلبي';
        else sentimentText = 'محايد';
        sentimentColor = sentiment === 'positive' ? 'green' : (sentiment === 'negative' ? 'red' : 'orange');
    } else {
        sentimentText = t(sentiment);
        sentimentColor = sentiment === 'positive' ? 'green' : (sentiment === 'negative' ? 'red' : 'orange');
    }
    
    let html = `
        <div class="finding">
            <strong>📊 ${t('keyFindings')}</strong><br>
            ${analysis.key_findings || (lang === 'ar' ? 'لا توجد نتائج' : 'No findings available')}
        </div>
        <div class="finding">
            <strong>🎭 ${t('sentiment')}</strong><br>
            <span style="color: ${sentimentColor}; font-weight: bold;">${sentimentText}</span><br>
            ${t('confidence')}: ${analysis.confidence_level || 50}%
        </div>
        <div class="finding">
            <strong>💡 ${t('recommendations')}</strong><br>
            ${analysis.recommendations || (lang === 'ar' ? 'لا توجد توصيات' : 'No recommendations available')}
        </div>
    `;
    
    if (sources && sources.length > 0) {
        html += `
            <div class="finding">
                <strong>🔗 ${t('sources')}</strong><br>
                ${sources.map(s => `<a href="${s}" target="_blank" style="color: #667eea;">${s}</a>`).join('<br>')}
            </div>
        `;
    }
    
    const resultsDiv = document.getElementById('results');
    if (resultsDiv) resultsDiv.innerHTML = html;
}

async function startAnalysis() {
    const company = document.getElementById('company').value.trim();
    const objective = document.getElementById('objective').value.trim();
    
    if (!company || !objective) {
        alert(`${t('company')} ${lang === 'ar' ? 'و' : '&'} ${t('objective')} ${lang === 'ar' ? 'مطلوبة' : 'required'}`);
        return;
    }
    
    const btn = document.getElementById('analyzeBtn');
    btn.disabled = true;
    btn.innerHTML = '<span class="loader"></span> ' + t('processing');
    
    const resultsDiv = document.getElementById('results');
    resultsDiv.classList.remove('hidden');
    resultsDiv.innerHTML = '<div class="finding">⏳ ' + t('processing') + '</div>';
    
    try {
        const response = await fetch(API + '/api/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ company, objective, language: lang })
        });
        
        const data = await response.json();
        
        if (data.task_id) {
            currentTask = data.task_id;
            if (interval) clearInterval(interval);
            
            interval = setInterval(async () => {
                try {
                    const statusRes = await fetch(API + '/api/status/' + currentTask);
                    const status = await statusRes.json();
                    
                    if (status.status === 'completed') {
                        clearInterval(interval);
                        const analysis = status.result.analysis || status.result;
                        const sources = status.result.sources || [];
                        displayResults(analysis, sources);
                        btn.disabled = false;
                        btn.innerHTML = t('start');
                        loadReports();
                        loadStats();
                    } else if (status.status === 'failed') {
                        clearInterval(interval);
                        resultsDiv.innerHTML = '<div class="finding">❌ ' + (lang === 'ar' ? 'فشل التحليل' : 'Analysis failed') + ': ' + (status.error || 'Unknown') + '</div>';
                        btn.disabled = false;
                        btn.innerHTML = t('start');
                    } else {
                        resultsDiv.innerHTML = '<div class="finding">⏳ ' + t('processing') + '...<br>' + (lang === 'ar' ? 'الشركة' : 'Company') + ': ' + status.company + '</div>';
                    }
                } catch (e) {
                    console.error('Status check error:', e);
                }
            }, 2000);
        }
    } catch (error) {
        resultsDiv.innerHTML = '<div class="finding">❌ ' + (lang === 'ar' ? 'خطأ في الاتصال' : 'Connection error') + '<br><br>' + (lang === 'ar' ? 'تأكد من تشغيل الخادم' : 'Make sure the server is running') + '</div>';
        btn.disabled = false;
        btn.innerHTML = t('start');
    }
}

async function loadReports() {
    const reportsList = document.getElementById('reportsList');
    if (!reportsList) return;
    
    reportsList.innerHTML = '<p style="text-align: center;">⏳ ' + (lang === 'ar' ? 'جاري التحميل...' : 'Loading...') + '</p>';
    
    try {
        const response = await fetch(API + '/api/reports');
        const data = await response.json();
        const reports = data.reports || [];
        
        if (reports.length === 0) {
            reportsList.innerHTML = `<p style="text-align: center; opacity: 0.7;">${t('noReports')}</p>`;
            return;
        }
        
        reportsList.innerHTML = reports.map(r => `
            <div class="report-item" onclick="viewReport('${r.id}')">
                <strong>🏢 ${r.company}</strong><br>
                🎯 ${r.objective}<br>
                📅 ${new Date(r.timestamp).toLocaleString(lang === 'ar' ? 'ar-SA' : 'en-US')}
            </div>
        `).join('');
    } catch (error) {
        reportsList.innerHTML = `<p style="text-align: center; color: red;">❌ ${t('errorLoading')}</p>`;
    }
}

async function viewReport(id) {
    try {
        const response = await fetch(API + '/api/reports/' + id);
        const report = await response.json();
        
        showTab('analyze');
        document.getElementById('company').value = report.company;
        document.getElementById('objective').value = report.objective;
        
        const analysis = report.result.analysis || report.result;
        const sources = report.result.sources || [];
        displayResults(analysis, sources);
        document.getElementById('results').classList.remove('hidden');
    } catch (error) {
        alert(lang === 'ar' ? 'خطأ في تحميل التقرير' : 'Error loading report');
    }
}

async function loadStats() {
    const statsList = document.getElementById('statsList');
    if (!statsList) return;
    
    statsList.innerHTML = '<p style="text-align: center;">⏳ ' + (lang === 'ar' ? 'جاري التحميل...' : 'Loading...') + '</p>';
    
    try {
        const response = await fetch(API + '/api/stats');
        const stats = await response.json();
        
        statsList.innerHTML = `
            <div class="stat-grid">
                <div class="stat-card">
                    <div class="stat-number">${stats.total_reports || 0}</div>
                    <div>${t('totalReports')}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${stats.unique_companies || 0}</div>
                    <div>${t('uniqueCompanies')}</div>
                </div>
            </div>
        `;
    } catch (error) {
        statsList.innerHTML = `<p style="text-align: center; color: red;">❌ ${t('errorLoading')}</p>`;
    }
}

function clearForm() {
    document.getElementById('company').value = '';
    document.getElementById('objective').value = '';
    document.getElementById('results').classList.add('hidden');
    if (interval) clearInterval(interval);
}

// Event Listeners
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.lang-btn').forEach(btn => {
        btn.addEventListener('click', () => switchLanguage(btn.dataset.lang));
    });
    
    const themeBtn = document.getElementById('themeToggle');
    if (themeBtn) themeBtn.addEventListener('click', toggleTheme);
    
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.addEventListener('click', () => showTab(btn.dataset.tab));
    });
    
    const analyzeBtn = document.getElementById('analyzeBtn');
    if (analyzeBtn) analyzeBtn.addEventListener('click', startAnalysis);
    
    const clearBtn = document.getElementById('clearBtn');
    if (clearBtn) clearBtn.addEventListener('click', clearForm);
    
    applyLanguage();
    applyTheme();
    loadReports();
    loadStats();
});

window.viewReport = viewReport;
window.showTab = showTab;