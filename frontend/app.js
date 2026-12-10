(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const state = { reports: [], candidates: [], offset: 0, limit: 20, industry: '', location: '', modeFilter: 'all', currentReport: null, keys: {}, places: [], map: null, markers: new Map(), mapCenter: null, hasMore: false };
  const reviewedKey = 'opportunityiq.reviewed.v1';
  const reviewed = new Set(JSON.parse(localStorage.getItem(reviewedKey) || '[]'));

  const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const safeHttpUrl = value => {
    try { const url = new URL(value); return ['http:','https:'].includes(url.protocol) ? url.href : null; }
    catch (_) { return null; }
  };
  const formatBusinessHours = value => {
    if (!value) return '';
    let hours = value;
    if (typeof hours === 'string') {
      try { hours = JSON.parse(hours); } catch (_) { return escapeHtml(hours); }
    }
    const entries = Array.isArray(hours)
      ? hours.flatMap(day => day && typeof day === 'object' ? Object.entries(day) : [])
      : typeof hours === 'object' ? Object.entries(hours) : [];
    if (!entries.length) return escapeHtml(String(hours));
    const dayName = key => String(key).replace(/[_-]/g, ' ').replace(/\b\w/g, char => char.toUpperCase());
    return `<div class="hours-list">${entries.map(([day, times]) => `<div><span>${escapeHtml(dayName(day))}</span><b>${escapeHtml(Array.isArray(times) ? times.join(', ') : typeof times === 'object' && times ? Object.values(times).join(', ') : times)}</b></div>`).join('')}</div>`;
  };
  const initials = name => String(name || '?').trim().split(/\s+/).slice(0, 2).map(part => part[0] || '').join('').toUpperCase();
  const dateLabel = value => {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? 'Date unavailable' : date.toLocaleDateString('en', { month: 'short', day: 'numeric', year: 'numeric' });
  };
  const sourceModeLabel = mode => mode === 'source_assisted' ? 'Source-assisted' : mode === 'demo_or_unverified' ? 'Demo / unverified' : 'Saved report';
  const hasPlaceEvidence = place => place && place.place_id && Number.isFinite(Number(place.latitude)) && Number.isFinite(Number(place.longitude)) && [place.address, place.phone, place.website, place.description, place.rating, place.reviews].some(value => value !== null && value !== undefined && String(value).trim() !== '');

  async function api(url, options = {}) {
    const response = await fetch(url, { ...options, headers: { ...(options.body ? {'Content-Type':'application/json'} : {}), ...(options.headers || {}) } });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.error || `Request failed (${response.status})`);
    return body;
  }

  let toastTimer;
  function toast(message, error = false) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.toggle('error', error);
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 3200);
  }

  function setupSuggestions(inputId, menuId, options) {
    const input = $(`#${inputId}`);
    const menu = $(`#${menuId}`);
    const close = () => { menu.classList.add('hidden'); input.setAttribute('aria-expanded', 'false'); };
    const show = () => {
      const query = input.value.trim().toLowerCase();
      const matches = options.filter(option => option.toLowerCase().includes(query));
      menu.innerHTML = matches.length ? matches.map((option, index) => `<button type="button" class="suggestion-option" role="option" aria-selected="false" data-suggestion="${escapeHtml(option)}"><span>${escapeHtml(option)}</span><small>${index < 3 && !query ? 'Popular' : ''}</small></button>`).join('') : '<div class="suggestion-empty">No matches. Press Enter to use your custom value.</div>';
      menu.classList.remove('hidden'); input.setAttribute('aria-expanded', 'true');
    };
    input.addEventListener('focus', show);
    input.addEventListener('click', show);
    input.addEventListener('input', show);
    input.addEventListener('keydown', event => {
      if (event.key === 'Escape') close();
      if (event.key === 'ArrowDown' && menu.classList.contains('hidden')) { event.preventDefault(); show(); }
      if (event.key === 'ArrowDown' && !menu.classList.contains('hidden')) { event.preventDefault(); $('.suggestion-option', menu)?.focus(); }
    });
    menu.addEventListener('pointerdown', event => {
      const option = event.target.closest('[data-suggestion]');
      if (!option) return;
      event.preventDefault(); input.value = option.dataset.suggestion; input.dispatchEvent(new Event('input', { bubbles:true })); close(); input.focus();
    });
    document.addEventListener('click', event => { if (!event.target.closest(`#${inputId}`) && !event.target.closest(`#${menuId}`)) close(); });
  }

  function setPage(name) {
    $$('.page').forEach(page => page.classList.toggle('active', page.id === `page-${name}`));
    $$('.nav-item[data-page]').forEach(item => item.classList.toggle('active', item.dataset.page === name));
    const labels = { overview:'Overview', discovery:'Market scanner', pipeline:'Saved reports', 'saved-searches':'Saved searches', evidence:'Evidence library', analysis:'Company profile' };
    $('#currentCrumb').textContent = labels[name] || 'Overview';
    $('#sidebar').classList.remove('open');
    $('#sidebarBackdrop').classList.add('hidden');
    $('#mobileMenu').setAttribute('aria-expanded', 'false');
    $('#mobileMenu').setAttribute('aria-label', 'Open navigation');
    $('#mobileMenu').textContent = '☰';
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (name === 'pipeline') renderPipeline();
    if (name === 'saved-searches') renderSavedSearches();
    if (name === 'evidence') renderEvidence();
    if (name === 'discovery') setTimeout(() => state.map?.invalidateSize(), 60);
  }

  function renderRecent() {
    const el = $('#recentReports');
    const recent = state.reports.slice(0, 4);
    if (!recent.length) {
      el.innerHTML = '<div class="empty-state compact"><span class="empty-glyph">▤</span><b>No research saved yet</b><span>Start with a market and a question you want answered.</span><button class="button button-secondary" data-go="discovery">Build your first brief</button></div>';
      $('[data-go="discovery"]', el)?.addEventListener('click', () => setPage('discovery'));
      return;
    }
    el.innerHTML = recent.map(report => `<button class="report-row" data-report="${escapeHtml(report.id)}"><span class="report-mini-icon">▤</span><span class="report-row-main"><span class="report-row-title">${escapeHtml(report.company)}</span><span class="report-row-sub">${escapeHtml(report.objective)}</span></span><span class="report-row-date">${dateLabel(report.timestamp)}</span></button>`).join('');
    $$('[data-report]', el).forEach(button => button.addEventListener('click', () => openReport(button.dataset.report)));
  }

  function renderStats(stats = {}) {
    $('#metricReports').textContent = stats.total_reports ?? state.reports.length;
    $('#metricCompanies').textContent = stats.unique_companies ?? new Set(state.reports.map(r => r.company.toLowerCase())).size;
    $('#pipelineCount').textContent = state.reports.length;
  }

  function initMap() {
    if (state.map || !window.L) return;
    state.map = L.map('searchMap', { scrollWheelZoom:true }).setView([24.2, 45.2], 5);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom:19, attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(state.map);
  }
  function renderPlaces() {
    initMap();
    $('#searchResultsSection').classList.remove('hidden');
    $('#searchMeta').textContent = `${state.industry} · ${state.location}`;
    $('#resultCount').textContent = `${state.places.length} mapped place${state.places.length === 1 ? '' : 's'}`;
    const list = $('#placeList');
    list.innerHTML = state.places.length ? state.places.map(p => `<button class="place-row" data-place="${escapeHtml(p.place_id)}"><span class="place-thumb">${p.images?.[0]?.url ? `<img src="${escapeHtml(safeHttpUrl(p.images[0].url) || '')}" alt="">` : '◎'}</span><span class="place-row-copy"><b>${escapeHtml(p.title)}</b><small>${escapeHtml(p.type || p.address || 'Google Maps listing')}</small><small>${p.rating ? `★ ${escapeHtml(p.rating)}${p.reviews ? ` · ${escapeHtml(p.reviews)} reviews` : ''}` : escapeHtml(p.address || '')}</small></span><i>›</i></button>`).join('') : '<div class="map-empty">No listings with enough business information were returned for this search.</div>';
    $$('.place-row', list).forEach(row => row.addEventListener('click', () => openMapPlace(row.dataset.place)));
    $('#loadMoreButton').classList.toggle('hidden', !state.hasMore);
    for (const [id, marker] of state.markers) marker.remove();
    state.markers.clear();
    const bounds = [];
    state.places.forEach((place, i) => {
      const marker = L.marker([place.latitude, place.longitude], { icon:L.divIcon({ className:'company-map-icon', html:`<span><b>${i+1}</b></span>`, iconSize:[32,38], iconAnchor:[16,34] }) }).addTo(state.map).bindTooltip(escapeHtml(place.title));
      marker.on('click', () => openMapPlace(place.place_id)); state.markers.set(place.place_id, marker); bounds.push([place.latitude, place.longitude]);
    });
    if (bounds.length) state.map.fitBounds(bounds, { padding:[38,38], maxZoom:13 });
    else if (state.mapCenter) state.map.setView([state.mapCenter.lat, state.mapCenter.lng], state.location.toLowerCase().includes('saudi') ? 5 : 10);
    $('#mapSearchingOverlay').classList.add('hidden');
    $('#placeListView').classList.remove('hidden'); $('#placeDetailView').classList.add('hidden'); $('#mapBackButton').classList.add('hidden');
    setTimeout(() => state.map?.invalidateSize(), 50);
  }
  async function openMapPlace(id) {
    const preview = state.places.find(p => p.place_id === id);
    if (!preview) return;
    state.markers.forEach(marker => marker.getElement()?.classList.remove('is-selected'));
    state.markers.get(id)?.getElement()?.classList.add('is-selected');
    $('#placeListView').classList.add('hidden'); $('#placeDetailView').classList.remove('hidden'); $('#mapBackButton').classList.remove('hidden');
    const panel = $('#placeDetailView');
    const paint = p => { const images = (p.images || []).map(x => safeHttpUrl(x.url)).filter(Boolean); const maps = safeHttpUrl(p.maps_url); const website = safeHttpUrl(p.website);
      const businessHours = formatBusinessHours(p.hours);
      panel.innerHTML = `<div class="place-report-kicker">GOOGLE MAPS BUSINESS PROFILE</div><h2>${escapeHtml(p.title)}</h2><p class="place-report-type">${escapeHtml(p.type || 'Business listing')}</p><div class="place-report-rating">${p.rating ? `★ ${escapeHtml(p.rating)} ${p.reviews ? `· ${escapeHtml(p.reviews)} reviews` : ''}` : 'Rating unavailable'}</div>${p.description ? `<p class="place-report-description">${escapeHtml(p.description)}</p>` : ''}<dl class="place-facts">${p.address ? `<div><dt>Address</dt><dd>${escapeHtml(p.address)}</dd></div>` : ''}${p.phone ? `<div><dt>Phone</dt><dd><a href="tel:${escapeHtml(p.phone)}">${escapeHtml(p.phone)}</a></dd></div>` : ''}${website ? `<div><dt>Website</dt><dd><a href="${escapeHtml(website)}" target="_blank" rel="noopener">Visit website ↗</a></dd></div>` : ''}${businessHours ? `<div><dt>Hours</dt><dd>${businessHours}</dd></div>` : ''}</dl><h3 class="gallery-title">Available images <span>${images.length}</span></h3>${images.length ? `<div class="place-gallery">${images.map(url => `<a href="${escapeHtml(url)}" target="_blank" rel="noopener"><img loading="lazy" src="${escapeHtml(url)}" alt="${escapeHtml(p.title)}"></a>`).join('')}</div>` : '<div class="no-place-images">No images were provided for this listing.</div>'}<div class="place-report-sources"><b>Evidence sources</b>${maps ? `<a href="${escapeHtml(maps)}" target="_blank" rel="noopener">Google Maps business profile ↗</a>` : ''}${website ? `<a href="${escapeHtml(website)}" target="_blank" rel="noopener">Company website ↗</a>` : ''}</div><button class="button button-primary full-button build-place-report">Build intelligence report</button><p class="privacy-note">Profile details and images are supplied by Google Maps. Fields may be absent or outdated.</p>`; panel.querySelector('.build-place-report').addEventListener('click', () => startAnalysis(p.title, 'discovery')); };
    paint(preview);
    try { const data = await api(`/api/maps/place/${encodeURIComponent(id)}`); const idx = state.places.findIndex(p => p.place_id === id); if (idx >= 0) state.places[idx] = data.place; paint(data.place); }
    catch (error) { panel.insertAdjacentHTML('beforeend', `<p class="detail-error">Additional profile details unavailable: ${escapeHtml(error.message)}</p>`); }
  }
  async function searchOrganizations(append = false) {
    const industry = $('#industry').value.trim();
    const location = $('#location').value.trim();
    if (!industry || !location) { toast('Enter an industry and a market to search.', true); return; }
    if (!append) {
      state.industry = industry; state.location = location; state.offset = 0; state.places = []; state.mapCenter = null; state.hasMore = false;
    }
    const button = $('#searchButton');
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Searching';
    $('#searchResultsSection').classList.remove('hidden'); $('#mapSearchingOverlay').classList.remove('hidden'); $('#scanLabel').textContent = `Scanning ${state.location} for ${state.industry}`; setPage('discovery'); initMap();
    if (!append) { state.markers.forEach(marker => marker.remove()); state.markers.clear(); state.map.setView([24.7, 46.7], 5); $('#placeList').innerHTML = '<div class="map-empty">Locating relevant businesses…</div>'; }
    try {
      const data = await api('/api/maps/search', { method:'POST', body:JSON.stringify({ industry:state.industry, location:state.location, limit:state.limit, start:state.offset }) });
      const existing = new Set(state.places.map(p => p.place_id));
      state.places = append ? [...state.places, ...(data.places || []).filter(p => !existing.has(p.place_id))] : (data.places || []);
      state.offset += (data.places || []).length; state.mapCenter = data.map_center || state.mapCenter; state.hasMore = !!data.has_more;
      renderPlaces();
      $('#searchResultsSection').scrollIntoView({ behavior:'smooth', block:'start' });
    } catch (error) {
      toast(error.message, true);
      $('#mapSearchingOverlay').classList.add('hidden'); if (!append) { state.places = []; renderPlaces(); $('#placeList').innerHTML = `<div class="map-empty map-error">${escapeHtml(error.message)}</div>`; }
    } finally {
      button.disabled = false;
      button.innerHTML = '<span>⌕</span> Find organizations';
    }
  }

  async function startAnalysis(company, returnPage = 'pipeline') {
    const objective = $('#objective').value.trim();
    if (!objective) { setPage('discovery'); toast('Add a research question to your brief first.', true); return; }
    setPage('analysis');
    const backButton = $('#analysisBackButton');
    backButton.dataset.go = returnPage;
    backButton.textContent = returnPage === 'discovery' ? '← Back to market map' : '← Back to pipeline';
    $('#analysisTitle').textContent = company;
    $('#analysisSubtitle').textContent = `${state.industry} · ${state.location}`;
    $('#analysisObjective').textContent = objective;
    $('#analysisContent').classList.add('hidden');
    $('#analysisLoading').classList.remove('hidden');
    try {
      const task = await api('/api/analyze', { method:'POST', body:JSON.stringify({ company, objective, language:'en' }) });
      let completed = false;
      for (let attempt = 0; attempt < 120; attempt += 1) {
        await new Promise(resolve => setTimeout(resolve, 1200));
        const status = await api(`/api/status/${encodeURIComponent(task.task_id)}`);
        if (status.status === 'failed') throw new Error(status.error || 'Analysis failed');
        if (status.status === 'completed') {
          completed = true;
          const report = { id:task.task_id, company, objective, timestamp:new Date().toISOString(), language:'en', result:status.result };
          state.currentReport = report;
          await refreshReports();
          renderAnalysis(report);
          break;
        }
      }
      if (!completed) throw new Error('Analysis is taking longer than expected. Check the pipeline later.');
    } catch (error) {
      $('#analysisLoading').classList.add('hidden');
      toast(error.message, true);
      $('#analysisContent').classList.add('hidden');
    }
  }

  function renderAnalysis(report) {
    const result = report.result || {};
    const analysis = result.analysis || result;
    const sources = result.sources || [];
    const demo = result.mode !== 'source_assisted';
    $('#analysisTitle').textContent = report.company;
    $('#analysisSubtitle').textContent = `${sourceModeLabel(result.mode)} · ${dateLabel(report.timestamp)}`;
    $('#analysisObjective').textContent = report.objective;
    const renderSourceField = (field, key = 'text', fallback = 'Not found in the available sources.') => {
      const value = typeof field === 'object' && field !== null ? field[key] : field;
      const refs = (field?.source_ids || []).filter(id => /^S\d+$/.test(id)).map(id => `<a class="inline-source-ref" href="#source-${escapeHtml(id)}">[${escapeHtml(id)}]</a>`).join(' ');
      return `${escapeHtml(value || fallback)} ${refs}`;
    };
    $('#researchAnswer').innerHTML = renderSourceField(analysis.research_answer, 'text', 'No source-backed answer was returned for this question.');
    $('#companySummary').innerHTML = renderSourceField(analysis.company_summary, 'text', 'No source-backed company summary was returned.');
    $('#companyHistory').innerHTML = renderSourceField(analysis.company_history);
    $('#employeeCount').innerHTML = renderSourceField(analysis.employee_count, 'value');
    const renderProfileItems = (items, type) => items?.length ? items.map(item => {
      const refs = (item.source_ids || []).map(id => /^S\d+$/.test(id) ? `<a class="inline-source-ref" href="#source-${escapeHtml(id)}">[${escapeHtml(id)}]</a>` : '').join(' ');
      const text = typeof item === 'string' ? item : type === 'department' ? item.name : type === 'profile' ? item.fact : item.platform;
      const detail = type === 'department' && item.description ? `<span>${escapeHtml(item.description)}</span>` : '';
      const url = type === 'social' ? safeHttpUrl(item.url) : null;
      const value = url ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.url)}</a>` : escapeHtml(text || '');
      return `<li><div>${value} ${refs}</div>${detail}</li>`;
    }).join('') : '<li class="profile-empty">None identified from the available sources.</li>';
    $('#companyDepartments').innerHTML = renderProfileItems(analysis.departments, 'department');
    $('#companyProfiles').innerHTML = renderProfileItems(analysis.social_profiles, 'social');
    $('#profileFacts').innerHTML = renderProfileItems(analysis.profile_facts || analysis.evidence_facts, 'profile');
    $('#profileUnknowns').innerHTML = renderProfileItems(analysis.unknowns, 'unknown');
    const confidence = Number.isFinite(Number(analysis.confidence_level)) ? Number(analysis.confidence_level) : 0;
    $('#confidenceValue').textContent = `${confidence}%`;
    $('#confidenceBar').style.width = `${Math.max(0, Math.min(100, confidence))}%`;
    $('#sourcesReviewed').textContent = String(sources.length);
    $('#evidenceQualityNote').textContent = sources.length ? `Profile claims should point to one of the ${sources.length} sources below. Confidence reflects source support.` : 'No sources were retrieved. Company details cannot be verified.';
    $('#demoWarning').classList.toggle('hidden', !demo);
    $('#sourceCount').textContent = `${sources.length} source${sources.length === 1 ? '' : 's'}`;
    $('#analysisSources').innerHTML = sources.length ? sources.map((source, i) => {
      const href = safeHttpUrl(source);
      return href ? `<div class="source-item" id="source-S${i + 1}"><span class="source-type">S${i + 1}</span><a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(href)}</a><small>Source ${i + 1}</small></div>` : '';
    }).join('') : '<div class="source-empty">No sources were collected. Check the server log for search or page extraction errors, then retry the report.</div>';
    $('#reviewButton').textContent = reviewed.has(report.id) ? 'Reviewed ✓' : 'Mark reviewed';
    $('#reviewButton').dataset.report = report.id;
    $('#exportPdf').href = `/api/export/${encodeURIComponent(report.id)}/pdf`;
    $('#exportTxt').href = `/api/export/${encodeURIComponent(report.id)}/txt`;
    $('#exportJson').href = `/api/export/${encodeURIComponent(report.id)}/json`;
    $('#analysisLoading').classList.add('hidden');
    $('#analysisContent').classList.remove('hidden');
    setPage('analysis');
  }

  async function openReport(id) {
    try {
      const report = await api(`/api/reports/${encodeURIComponent(id)}`);
      state.currentReport = report;
      renderAnalysis(report);
    } catch (error) { toast(error.message, true); }
  }

  function renderPipeline() {
    const query = $('#pipelineSearch').value.trim().toLowerCase();
    const reports = state.reports.filter(report => {
      const matchesQuery = `${report.company} ${report.objective}`.toLowerCase().includes(query);
      const matchesMode = state.modeFilter === 'all' || report.mode === state.modeFilter;
      return matchesQuery && matchesMode;
    });
    const list = $('#pipelineList');
    list.innerHTML = reports.length ? reports.map(report => `<article class="pipeline-card"><button class="pipeline-open" data-open="${escapeHtml(report.id)}"><span class="company-logo">${escapeHtml(initials(report.company))}</span><span class="pipeline-main"><b>${escapeHtml(report.company)}</b><small>${dateLabel(report.timestamp)} · ${report.source_count || 0} source${report.source_count === 1 ? '' : 's'} · ${reviewed.has(report.id) ? 'Reviewed' : 'Review pending'}</small></span><span class="pipeline-objective">${escapeHtml(report.objective)}</span><span class="mode-pill ${report.mode === 'source_assisted' ? '' : 'demo'}">${sourceModeLabel(report.mode)}</span></button><button class="delete-item-button" data-delete-report="${escapeHtml(report.id)}" aria-label="Delete report for ${escapeHtml(report.company)}">Delete</button></article>`).join('') : '<div class="panel pipeline-empty">No reports match this view. Start a new research brief to add one.</div>';
    $$('[data-open]', list).forEach(button => button.addEventListener('click', () => openReport(button.dataset.open)));
    $$('[data-delete-report]', list).forEach(button => button.addEventListener('click', async () => {
      const report = reports.find(item => item.id === button.dataset.deleteReport);
      if (!report || !window.confirm(`Delete the saved report for ${report.company}? This cannot be undone.`)) return;
      try { await api(`/api/reports/${encodeURIComponent(report.id)}`, { method:'DELETE' }); state.reports = state.reports.filter(item => item.id !== report.id); reviewed.delete(report.id); localStorage.setItem(reviewedKey, JSON.stringify([...reviewed])); renderPipeline(); renderRecent(); renderStats(); toast('Report deleted.'); }
      catch (error) { toast(error.message, true); }
    }));
  }

  async function openSavedSearch(id) {
    try {
      const saved = await api(`/api/saved-searches/${encodeURIComponent(id)}`);
      state.industry=saved.industry; state.location=saved.location; state.places=(saved.results || []).filter(hasPlaceEvidence);
      state.mapCenter=saved.map_center; state.hasMore=false; state.offset=state.places.length;
      $('#industry').value=state.industry; $('#location').value=state.location;
      setPage('discovery'); renderPlaces();
    } catch (error) { toast(error.message, true); }
  }

  async function renderSavedSearches() {
    const list = $('#savedSearchPageList');
    list.innerHTML = '<div class="panel pipeline-empty">Loading saved searches…</div>';
    try {
      const data = await api('/api/saved-searches');
      list.innerHTML = data.searches.length ? data.searches.map(search => `<article class="saved-search-card"><div class="saved-search-card-icon">⌕</div><div class="saved-search-card-main"><b>${escapeHtml(search.name)}</b><span>${escapeHtml(search.industry)} · ${escapeHtml(search.location)}</span><small>${search.result_count} mapped places · Saved ${dateLabel(search.created_at)}</small></div><button class="button button-secondary" data-open-search="${escapeHtml(search.id)}">Open map</button><button class="delete-item-button" data-delete-search="${escapeHtml(search.id)}" aria-label="Delete saved search ${escapeHtml(search.name)}">Delete</button></article>`).join('') : '<div class="panel pipeline-empty">No saved searches yet. Find organizations on the map, then select Save search to keep the results here.</div>';
      $$('[data-open-search]', list).forEach(button => button.addEventListener('click', () => openSavedSearch(button.dataset.openSearch)));
      $$('[data-delete-search]', list).forEach(button => button.addEventListener('click', async () => {
        const search = data.searches.find(item => item.id === button.dataset.deleteSearch);
        if (!search || !window.confirm(`Delete the saved search “${search.name}”? This cannot be undone.`)) return;
        try { await api(`/api/saved-searches/${encodeURIComponent(search.id)}`, { method:'DELETE' }); renderSavedSearches(); toast('Saved search deleted.'); }
        catch (error) { toast(error.message, true); }
      }));
    } catch (error) { list.innerHTML = `<div class="panel pipeline-empty">Unable to load saved searches. ${escapeHtml(error.message)}</div>`; }
  }

  function renderEvidence() {
    const groups = state.reports.filter(report => report.source_count > 0);
    const el = $('#evidenceList');
    el.innerHTML = groups.length ? groups.map(report => `<article class="evidence-group"><h3>${escapeHtml(report.company)} <span class="report-row-date">${dateLabel(report.timestamp)}</span></h3><div class="evidence-links" data-evidence-for="${escapeHtml(report.id)}"><span class="privacy-note">Loading evidence links…</span></div><button class="text-action" data-open="${escapeHtml(report.id)}">Open analysis →</button></article>`).join('') : '<div class="panel pipeline-empty">No source links have been saved yet. Source records appear when configured search and extraction services return evidence.</div>';
    groups.forEach(async report => {
      const container = $(`[data-evidence-for="${CSS.escape(report.id)}"]`, el);
      try {
        const detail = await api(`/api/reports/${encodeURIComponent(report.id)}`);
        const links = detail.result?.sources || [];
        const safeLinks = links.map(safeHttpUrl).filter(Boolean);
        container.innerHTML = safeLinks.length ? safeLinks.map(link => `<a class="evidence-link" href="${escapeHtml(link)}" target="_blank" rel="noopener noreferrer">${escapeHtml(link)}</a>`).join('') : '<span class="privacy-note">Source list unavailable for this report.</span>';
      } catch (_) { container.textContent = 'Unable to load source links.'; }
    });
    $$('[data-open]', el).forEach(button => button.addEventListener('click', () => openReport(button.dataset.open)));
  }

  async function refreshReports() {
    const data = await api('/api/reports');
    state.reports = data.reports || [];
    renderRecent(); renderStats();
    $('#pipelineCount').textContent = state.reports.length;
  }

  async function refreshWorkspace() {
    try {
      const health = await api('/api/health');
      state.keys = health.integrations || {};
      $('#sourceStatus').textContent = state.keys.serpapi ? 'Live Maps discovery ready' : 'Maps key required for discovery';
      $('#environmentLabel').textContent = state.keys.serpapi ? 'MAPS CONNECTED' : 'MAPS NOT CONFIGURED';
      $('#metricResearch').textContent = state.keys.serpapi ? 'Maps ready' : 'Setup needed';
      $('.source-status .status-dot').classList.toggle('ready', !!state.keys.serpapi);
    } catch (error) {
      $('#sourceStatus').textContent = 'Connection unavailable';
      $('.source-status .status-dot').classList.remove('ready');
    }
    try {
      const [stats] = await Promise.all([api('/api/stats'), refreshReports()]);
      renderStats(stats);
    } catch (error) {
      $('#recentReports').innerHTML = `<div class="pipeline-empty">Unable to load workspace data. ${escapeHtml(error.message)}</div>`;
      toast(error.message, true);
    }
  }

  $$('.nav-item[data-page]').forEach(button => button.addEventListener('click', () => setPage(button.dataset.page)));
  $$('[data-go]').forEach(button => button.addEventListener('click', () => setPage(button.dataset.go)));
  $('#discoveryForm').addEventListener('submit', event => { event.preventDefault(); searchOrganizations(false); });
  setupSuggestions('industry', 'industrySuggestions', ['Manufacturing companies','Logistics companies','Supply chain and distribution','Government services','B2B operations','Telecommunications','Healthcare','Financial services','Retail and e-commerce','Construction and infrastructure','Energy and utilities','Technology and software','Data centers']);
  setupSuggestions('location', 'locationSuggestions', ['Saudi Arabia','Riyadh, Saudi Arabia','Jeddah, Saudi Arabia','Dammam, Saudi Arabia','United Arab Emirates','Dubai, United Arab Emirates','Abu Dhabi, United Arab Emirates','Qatar','Doha, Qatar','Bahrain','Manama, Bahrain','Kuwait','Kuwait City, Kuwait','Oman','Muscat, Oman','Spain','Madrid, Spain','Global']);
  $('#refreshSearchButton').addEventListener('click', () => searchOrganizations(false));
  $('#refreshOpportunityPageButton').addEventListener('click', () => { window.location.hash = 'discovery'; window.location.reload(); });
  $('#loadMoreButton').addEventListener('click', () => searchOrganizations(true));
  $('#mapBackButton').addEventListener('click', () => { $('#placeDetailView').classList.add('hidden'); $('#placeListView').classList.remove('hidden'); $('#mapBackButton').classList.add('hidden'); });
  $('#saveSearchButton').addEventListener('click', () => {
    if (!state.places.length) { toast('There are no mapped results to save yet.', true); return; }
    $('#savedSearchName').value = `${state.industry} · ${state.location}`; $('#saveSearchDialog').showModal();
  });
  $('#saveSearchForm').addEventListener('submit', async event => {
    if (event.submitter?.value !== 'save') return;
    event.preventDefault();
    try { const saved = await api('/api/saved-searches', { method:'POST', body:JSON.stringify({ name:$('#savedSearchName').value.trim(), industry:state.industry, location:state.location, results:state.places, map_center:state.mapCenter }) }); $('#saveSearchDialog').close(); toast(`Saved “${saved.name}” for later.`); }
    catch (error) { toast(error.message, true); }
  });
  $('#savedSearchesButton').addEventListener('click', () => setPage('saved-searches'));
  $('#closeSavedSearches').addEventListener('click', () => $('#savedSearchesDialog').close());
  $('#pipelineSearch').addEventListener('input', renderPipeline);
  $$('.filter-tab').forEach(button => button.addEventListener('click', () => {
    state.modeFilter = button.dataset.filter;
    $$('.filter-tab').forEach(tab => tab.classList.toggle('active', tab === button));
    renderPipeline();
  }));
  $('#reviewButton').addEventListener('click', event => {
    const id = event.currentTarget.dataset.report;
    if (!id) return;
    reviewed.add(id); localStorage.setItem(reviewedKey, JSON.stringify([...reviewed]));
    event.currentTarget.textContent = 'Reviewed ✓';
    toast('Review checkpoint recorded in this browser.');
    renderPipeline();
  });
  $('#themeToggle').addEventListener('click', () => {
    document.body.classList.toggle('dark');
    localStorage.setItem('opportunityiq.theme.v1', document.body.classList.contains('dark') ? 'dark' : 'light');
  });
  const sidebarToggle = $('#sidebarToggle');
  const updateSidebarToggle = () => {
    const collapsed = document.body.classList.toggle('sidebar-collapsed');
    localStorage.setItem('opportunityiq.sidebar-collapsed.v1', String(collapsed));
    sidebarToggle.setAttribute('aria-expanded', String(!collapsed));
    sidebarToggle.setAttribute('aria-label', collapsed ? 'Expand navigation' : 'Collapse navigation');
    sidebarToggle.title = collapsed ? 'Expand navigation' : 'Collapse navigation';
  };
  document.body.classList.toggle('sidebar-collapsed', localStorage.getItem('opportunityiq.sidebar-collapsed.v1') === 'true');
  sidebarToggle.setAttribute('aria-expanded', String(!document.body.classList.contains('sidebar-collapsed')));
  sidebarToggle.setAttribute('aria-label', document.body.classList.contains('sidebar-collapsed') ? 'Expand navigation' : 'Collapse navigation');
  sidebarToggle.title = document.body.classList.contains('sidebar-collapsed') ? 'Expand navigation' : 'Collapse navigation';
  sidebarToggle.addEventListener('click', updateSidebarToggle);
  $('#mobileMenu').addEventListener('click', event => {
    const open = $('#sidebar').classList.toggle('open');
    $('#sidebarBackdrop').classList.toggle('hidden', !open);
    event.currentTarget.setAttribute('aria-expanded', String(open));
    event.currentTarget.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
    event.currentTarget.textContent = open ? '×' : '☰';
  });
  $('#sidebarBackdrop').addEventListener('click', () => {
    $('#sidebar').classList.remove('open');
    $('#sidebarBackdrop').classList.add('hidden');
    $('#mobileMenu').setAttribute('aria-expanded', 'false');
    $('#mobileMenu').setAttribute('aria-label', 'Open navigation');
    $('#mobileMenu').textContent = '☰';
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && $('#sidebar').classList.contains('open')) {
      $('#sidebar').classList.remove('open');
      $('#sidebarBackdrop').classList.add('hidden');
      $('#mobileMenu').setAttribute('aria-expanded', 'false');
      $('#mobileMenu').setAttribute('aria-label', 'Open navigation');
      $('#mobileMenu').textContent = '☰';
    }
  });
  $('.notice-close').addEventListener('click', () => $('.notice-banner').remove());
  $('#helpButton').addEventListener('click', () => toast('Choose a sector and region, set your research question, then open a company to review its sourced profile.'));

  if (localStorage.getItem('opportunityiq.theme.v1') === 'dark') document.body.classList.add('dark');
  refreshWorkspace();
  if (window.location.hash === '#discovery') setPage('discovery');
})();
