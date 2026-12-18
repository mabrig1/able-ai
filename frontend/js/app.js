/**
 * AccessUA Nigeria Frontend Application Controller
 */
let currentFontSize = 16;
let isHighContrast = false;
let regionalMode = 'ua_score';
let domainChartInstance = null;
let regionalChartInstance = null;

let overviewState = null;
let presetsMap = {};
let savedAuditsCache = [];
let savedNotesCache = [];

// =========================================================================
// 1. ACCESSIBILITY CONTROLS (FONT SCALE, DARK MODE, HIGH CONTRAST)
// =========================================================================
function adjustFontSize(delta) {
    currentFontSize = Math.min(22, Math.max(13, currentFontSize + delta));
    document.documentElement.style.setProperty('--base-font-size', currentFontSize + 'px');
    showToast(`Font size set to ${currentFontSize}px`);
}

function resetFontSize() {
    currentFontSize = 16;
    document.documentElement.style.setProperty('--base-font-size', '16px');
    showToast('Font size reset to default (16px)');
}

function toggleDarkMode() {
    const html = document.documentElement;
    const isDark = html.classList.toggle('dark');
    document.getElementById('theme-toggle').setAttribute('aria-pressed', isDark);
    document.getElementById('theme-label').textContent = isDark ? 'Light Mode' : 'Dark Mode';
    document.getElementById('theme-icon-moon').classList.toggle('hidden', isDark);
    document.getElementById('theme-icon-sun').classList.toggle('hidden', !isDark);
    renderCharts();
}

function toggleHighContrast() {
    isHighContrast = !isHighContrast;
    document.body.classList.toggle('high-contrast', isHighContrast);
    document.getElementById('hc-toggle').setAttribute('aria-pressed', isHighContrast);
    renderCharts();
    showToast(isHighContrast ? 'High-contrast mode enabled' : 'High-contrast mode disabled');
}

document.addEventListener('keydown', (e) => {
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;
    if (e.key === '1') switchTab('overview');
    if (e.key === '2') switchTab('blueprint');
    if (e.key === '3') switchTab('nsukka');
    if (e.key.toLowerCase() === 'd') toggleDarkMode();
    if (e.key.toLowerCase() === 'h') toggleHighContrast();
});

// =========================================================================
// 2. TAB NAVIGATION & CONNECTION STATUS
// =========================================================================
function switchTab(tabId) {
    const tabs = ['overview', 'blueprint', 'nsukka'];
    tabs.forEach(id => {
        const btn = document.getElementById(`tab-${id}`);
        const panel = document.getElementById(`panel-${id}`);
        const isActive = id === tabId;

        btn.setAttribute('aria-selected', isActive);
        panel.classList.toggle('hidden', !isActive);

        if (isActive) {
            btn.className = 'tab-btn px-3.5 py-2 rounded-lg text-sm font-semibold transition flex items-center gap-2 bg-white dark:bg-slate-900 text-emerald-700 dark:text-emerald-400 shadow-sm hc-btn-active';
        } else {
            btn.className = 'tab-btn px-3.5 py-2 rounded-lg text-sm font-semibold transition flex items-center gap-2 text-slate-600 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-slate-700/60';
        }
    });
    if (tabId === 'overview') {
        setTimeout(() => {
            if (domainChartInstance) domainChartInstance.resize();
            if (regionalChartInstance) regionalChartInstance.resize();
        }, 50);
    }
}

function updateApiBadge(isOnline) {
    const pill = document.getElementById('api-status-pill');
    const dot = document.getElementById('api-status-dot');
    const text = document.getElementById('api-status-text');
    if (!pill) return;

    if (isOnline) {
        pill.className = 'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-900/70 text-emerald-200 border border-emerald-700';
        dot.className = 'w-2 h-2 rounded-full bg-emerald-400';
        text.textContent = 'API Connected (SQLite)';
    } else {
        pill.className = 'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-900/70 text-amber-200 border border-amber-700';
        dot.className = 'w-2 h-2 rounded-full bg-amber-400';
        text.textContent = 'Offline Fallback Mode';
    }
}

// =========================================================================
// 3. OVERVIEW KPIs & CHART.JS VISUALIZATIONS
// =========================================================================
function renderKpis() {
    if (!overviewState || !overviewState.kpis) return;
    const k = overviewState.kpis;
    const s = overviewState.status;

    document.getElementById('kpi-pwd-pop').textContent = k.pwd_population_display;
    document.getElementById('kpi-pwd-sub').textContent = k.pwd_population_sub;

    document.getElementById('kpi-prevalence').textContent = `${k.adult_prevalence_pct}%`;
    document.getElementById('kpi-prevalence-sub').textContent = k.adult_prevalence_sub;

    const sign = k.digital_gap_pp > 0 ? '+' : '';
    document.getElementById('kpi-gap').textContent = `${sign}${k.digital_gap_pp}%`;
    document.getElementById('kpi-gap-sub').textContent = k.digital_gap_sub;

    document.getElementById('kpi-se-index').innerHTML = `${k.southeast_ua_index}<span class="text-lg font-semibold text-slate-400">/100</span>`;
    document.getElementById('kpi-se-sub').textContent = k.southeast_ua_sub;

    const bannerLabel = document.getElementById('active-data-mode-label');
    const resetBtn = document.getElementById('banner-reset-btn');
    if (bannerLabel) {
        bannerLabel.textContent = s.label;
    }
    if (resetBtn) {
        resetBtn.classList.toggle('hidden', s.mode !== 'custom');
    }
}

function getChartColors() {
    const isDark = document.documentElement.classList.contains('dark');
    if (isHighContrast) {
        return { text: '#FFFF00', grid: '#555500', c1: '#FFFF00', c2: '#00FFFF', c3: '#FF00FF' };
    }
    return {
        text: isDark ? '#e2e8f0' : '#334155',
        grid: isDark ? '#1e293b' : '#e2e8f0',
        c1: '#059669',
        c2: '#2563eb',
        c3: '#7c3aed'
    };
}

function renderCharts() {
    if (!overviewState) return;
    const colors = getChartColors();
    const residence = document.getElementById('residence-filter').value;
    const dSet = overviewState.domains.settings[residence] || overviewState.domains.settings.all;

    const ctxDomain = document.getElementById('domainChart').getContext('2d');
    if (domainChartInstance) domainChartInstance.destroy();

    domainChartInstance = new Chart(ctxDomain, {
        type: 'bar',
        data: {
            labels: overviewState.domains.labels,
            datasets: [
                { label: 'Mobile Phone (%)', data: dSet.mobile, backgroundColor: colors.c1, borderRadius: 6 },
                { label: 'Internet Use (%)', data: dSet.internet, backgroundColor: colors.c2, borderRadius: 6 },
                { label: 'Computer / AT (%)', data: dSet.computer, backgroundColor: colors.c3, borderRadius: 6 }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'top', labels: { color: colors.text, font: { family: 'Inter', weight: '600' } } },
                tooltip: { mode: 'index', intersect: false }
            },
            scales: {
                x: { ticks: { color: colors.text }, grid: { display: false } },
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: { color: colors.text, callback: v => v + '%' },
                    grid: { color: colors.grid }
                }
            }
        }
    });

    const ctxReg = document.getElementById('regionalChart').getContext('2d');
    if (regionalChartInstance) regionalChartInstance.destroy();

    const regions = overviewState.regions;
    const metric = regions[regionalMode];
    const barColors = regions.zones.map((_, i) => {
        if (isHighContrast) return i === regions.highlight_index ? '#00FFFF' : '#FFFF00';
        return i === regions.highlight_index ? '#059669' : (document.documentElement.classList.contains('dark') ? '#475569' : '#94a3b8');
    });

    regionalChartInstance = new Chart(ctxReg, {
        type: 'bar',
        data: {
            labels: regions.zones,
            datasets: [{
                label: metric.label,
                data: metric.data,
                backgroundColor: barColors,
                borderRadius: 6
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: { label: ctx => `${ctx.parsed.x}${regionalMode === 'at_gap' ? '%' : ' / 100'}` }
                }
            },
            scales: {
                x: {
                    beginAtZero: true,
                    max: 100,
                    ticks: { color: colors.text },
                    grid: { color: colors.grid }
                },
                y: { ticks: { color: colors.text, font: { weight: '600' } }, grid: { display: false } }
            }
        }
    });
}

function updateDomainChart() {
    renderCharts();
}

function toggleRegionalMetric() {
    regionalMode = regionalMode === 'ua_score' ? 'at_gap' : 'ua_score';
    document.getElementById('regional-metric-btn').textContent =
        regionalMode === 'ua_score' ? 'Switch to: Assistive Tech Gap (%)' : 'Switch to: UA Readiness Score';
    renderCharts();
}

// =========================================================================
// 4. SECONDARY MICRODATA CSV INGESTION, TEMPLATE & PARITY CALCULATOR
// =========================================================================
function downloadCSVTemplate() {
    if (AccessUAApi.online) {
        window.location.href = `${AccessUAApi.baseUrl}/datasets/template`;
        showToast('Downloading CSV merge template from backend');
        return;
    }
    const headers = [
        'respondent_id', 'dataset_source', 'year', 'geopolitical_zone', 'state',
        'lga_type_urban_rural_semi', 'age', 'sex', 'wealth_quintile',
        'wgss_seeing', 'wgss_hearing', 'wgss_mobility', 'wgss_cognition',
        'wgss_communicating', 'wgss_selfcare', 'wgss_any_difficulty',
        'mobile_ownership', 'internet_use_12m', 'computer_or_at_access'
    ];
    const sampleRows = [
        ['NG_001', 'DHS_2025_26', '2026', 'South-East', 'Enugu', 'Semi-Urban', '24', 'F', '3', '3', '1', '1', '1', '1', '1', '1', '1', '1', '0'],
        ['NG_002', 'NLSS_NBS', '2024', 'South-East', 'Enugu', 'Rural', '47', 'M', '2', '1', '1', '3', '1', '1', '1', '1', '1', '0', '0'],
        ['NG_003', 'WB_DDH', '2025', 'South-West', 'Lagos', 'Urban', '31', 'F', '4', '1', '1', '1', '1', '1', '1', '0', '1', '1', '1']
    ];
    const csvContent = [headers.join(','), ...sampleRows.map(r => r.join(','))].join('\n');
    triggerBlobDownload(csvContent, 'AccessUA_Nigeria_Secondary_Merge_Template.csv', 'text/csv;charset=utf-8;');
    showToast('CSV merge template downloaded');
}

async function handleMicrodataUpload(event) {
    const file = event.target.files[0];
    if (!file) return;
    if (!AccessUAApi.online) {
        showToast('Start the FastAPI backend server to ingest custom CSV microdata.');
        return;
    }
    try {
        const res = await AccessUAApi.uploadMicrodataCsv(file);
        overviewState = res.overview;
        renderKpis();
        renderCharts();
        showToast(res.message);
        event.target.value = '';
    } catch (err) {
        showToast(`Upload error: ${err.message}`);
    }
}

async function handleLoadSampleMicrodata() {
    if (!AccessUAApi.online) {
        showToast('Start the FastAPI backend server to load the 150-row sample dataset.');
        return;
    }
    try {
        const res = await AccessUAApi.loadSampleMicrodata();
        overviewState = res.overview;
        renderKpis();
        renderCharts();
        showToast(res.message);
    } catch (err) {
        showToast(`Error: ${err.message}`);
    }
}

async function handleResetDatasets() {
    if (!AccessUAApi.online) return;
    try {
        const res = await AccessUAApi.resetDatasets();
        overviewState = res.overview;
        renderKpis();
        renderCharts();
        showToast(res.message);
    } catch (err) {
        showToast(`Reset failed: ${err.message}`);
    }
}

function copyPaperAbstract() {
    const text = 'Title: Digital Divide Within the Divide: Spatial and Socioeconomic Determinants of Universal Access to ICT Among Persons with Disabilities in Nigeria.\nTarget Journals: Telecommunications Policy; Information Technology for Development.\nData: Harmonized Nigeria DHS, World Bank Disability Data Hub, and NBS NLSS microdata (Washington Group Short Set).\nMethods: Multilevel Logistic Regression & Oaxaca-Blinder Decomposition.';
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => showToast('Concept pitch copied to clipboard'));
    } else {
        const textarea = document.createElement('textarea');
        textarea.value = text;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        showToast('Concept pitch copied to clipboard');
    }
}

async function calculateGap() {
    const nonPwd = parseFloat(document.getElementById('calc-nonpwd').value) || 0;
    const pwd = parseFloat(document.getElementById('calc-pwd').value) || 0;

    if (AccessUAApi.online) {
        try {
            const res = await AccessUAApi.calculateParity(
                Math.min(100, Math.max(0, nonPwd)),
                Math.min(100, Math.max(0, pwd))
            );
            const sign = res.absolute_gap_pp > 0 ? '+' : '';
            document.getElementById('gap-result-abs').textContent = `${sign}${res.absolute_gap_pp.toFixed(1)} pp`;
            document.getElementById('gap-result-dpi').textContent = res.parity_index_dpi.toFixed(2);
            document.getElementById('gap-result-or').textContent = res.relative_odds_ratio !== null ? res.relative_odds_ratio.toFixed(2) : 'N/A';
            document.getElementById('gap-interpretation').textContent = res.interpretation;
            return;
        } catch (_) {}
    }

    const absGap = (pwd - nonPwd).toFixed(1);
    const dpi = nonPwd > 0 ? (pwd / nonPwd).toFixed(2) : '0.00';
    let orText = 'N/A';
    if (nonPwd > 0 && nonPwd < 100 && pwd > 0 && pwd < 100) {
        const p1 = pwd / 100, p0 = nonPwd / 100;
        orText = ((p1 / (1 - p1)) / (p0 / (1 - p0))).toFixed(2);
    }
    document.getElementById('gap-result-abs').textContent = `${absGap > 0 ? '+' : ''}${absGap} pp`;
    document.getElementById('gap-result-dpi').textContent = dpi;
    document.getElementById('gap-result-or').textContent = orText;
}

// =========================================================================
// 5. RESEARCH NOTES & HYPOTHESES CRUD (SQLITE + LOCAL FALLBACK)
// =========================================================================
async function refreshNotesList() {
    const container = document.getElementById('saved-notes-list');
    if (!container) return;

    if (AccessUAApi.online) {
        try {
            savedNotesCache = await AccessUAApi.listNotes();
        } catch (_) {}
    } else {
        try {
            savedNotesCache = JSON.parse(localStorage.getItem('accessua_notes_list') || '[]');
        } catch (_) {
            savedNotesCache = [];
        }
    }

    if (!savedNotesCache.length) {
        container.innerHTML = '<p class="text-xs text-slate-500 dark:text-slate-400 italic py-2">No saved research notes yet. Add your first hypothesis or Stata/R snippet above.</p>';
        return;
    }

    container.innerHTML = savedNotesCache.map(n => `
        <article class="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 flex flex-col gap-1.5">
            <div class="flex items-start justify-between gap-2">
                <div>
                    <span class="inline-block px-2 py-0.5 rounded text-[11px] font-bold bg-emerald-100 dark:bg-emerald-900/50 text-emerald-800 dark:text-emerald-300 mr-1.5">${escapeHtml(n.category)}</span>
                    <h3 class="inline font-bold text-sm text-slate-900 dark:text-white">${escapeHtml(n.title)}</h3>
                </div>
                <button type="button" onclick="handleDeleteNote(${n.id})" class="text-xs font-semibold text-red-600 dark:text-red-400 hover:underline shrink-0" aria-label="Delete note">
                    Delete
                </button>
            </div>
            <p class="text-xs text-slate-700 dark:text-slate-300 hc-muted whitespace-pre-line leading-relaxed">${escapeHtml(n.content)}</p>
        </article>
    `).join('');
}

async function handleSaveNote(event) {
    event.preventDefault();
    const titleEl = document.getElementById('note-title');
    const catEl = document.getElementById('note-category');
    const contentEl = document.getElementById('research-notes');

    const title = titleEl.value.trim();
    const category = catEl.value;
    const content = contentEl.value.trim();
    if (!title || !content) {
        showToast('Please provide both a note title and content.');
        return;
    }

    if (AccessUAApi.online) {
        try {
            await AccessUAApi.createNote({ title, category, content });
            titleEl.value = '';
            contentEl.value = '';
            document.getElementById('note-status').textContent = 'Saved to SQLite database';
            await refreshNotesList();
            showToast('Research note saved to database');
            return;
        } catch (err) {
            showToast(`Save failed: ${err.message}`);
            return;
        }
    }

    // Offline fallback
    const localNotes = JSON.parse(localStorage.getItem('accessua_notes_list') || '[]');
    localNotes.unshift({ id: Date.now(), title, category, content });
    localStorage.setItem('accessua_notes_list', JSON.stringify(localNotes));
    titleEl.value = '';
    contentEl.value = '';
    await refreshNotesList();
    showToast('Saved note locally (Offline mode)');
}

async function handleDeleteNote(noteId) {
    if (AccessUAApi.online) {
        try {
            await AccessUAApi.deleteNote(noteId);
            await refreshNotesList();
            showToast('Research note deleted');
            return;
        } catch (err) {
            showToast(`Delete failed: ${err.message}`);
            return;
        }
    }
    const localNotes = JSON.parse(localStorage.getItem('accessua_notes_list') || '[]').filter(n => n.id !== noteId);
    localStorage.setItem('accessua_notes_list', JSON.stringify(localNotes));
    await refreshNotesList();
    showToast('Deleted local note');
}

// =========================================================================
// 6. NSUKKA / ENUGU SIMULATOR & FACILITY AUDITS LOG
// =========================================================================
async function initPresets() {
    const presets = await AccessUAApi.getPresets();
    const select = document.getElementById('center-preset');
    presetsMap = {};
    presets.forEach(p => {
        presetsMap[p.preset_key] = p;
    });
    select.innerHTML = presets.map(p => `<option value="${escapeHtml(p.preset_key)}">${escapeHtml(p.name)}</option>`).join('');
    loadCenterPreset();
}

function loadCenterPreset() {
    const key = document.getElementById('center-preset').value;
    const p = presetsMap[key];
    if (!p) return;
    document.getElementById('audit-facility-name').value = p.name;
    document.getElementById('audit-lga').value = p.lga || 'Nsukka LGA, Enugu';
    document.getElementById('slider-physical').value = p.physical;
    document.getElementById('slider-at').value = p.assistive_tech;
    document.getElementById('slider-connectivity').value = p.connectivity;
    document.getElementById('slider-staff').value = p.staff_policy;
    updateSimulator();
}

function updateSimulator() {
    const phys = parseInt(document.getElementById('slider-physical').value, 10);
    const at = parseInt(document.getElementById('slider-at').value, 10);
    const conn = parseInt(document.getElementById('slider-connectivity').value, 10);
    const staff = parseInt(document.getElementById('slider-staff').value, 10);

    document.getElementById('val-physical').textContent = phys + '%';
    document.getElementById('val-at').textContent = at + '%';
    document.getElementById('val-connectivity').textContent = conn + '%';
    document.getElementById('val-staff').textContent = staff + '%';

    const score = Math.round((phys + at + conn + staff) / 4);
    document.getElementById('sim-total-score').textContent = score;

    const badge = document.getElementById('sim-tier-badge');
    const rec = document.getElementById('sim-recommendation');

    if (score >= 75) {
        badge.textContent = 'Strong Readiness — Model Hub Potential';
        badge.className = 'mt-3 inline-flex items-center px-3 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300';
    } else if (score >= 45) {
        badge.textContent = 'Moderate Readiness — Targeted Upgrades Needed';
        badge.className = 'mt-3 inline-flex items-center px-3 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300';
    } else {
        badge.textContent = 'Critical Deficit — Urgent Policy Intervention';
        badge.className = 'mt-3 inline-flex items-center px-3 py-1 rounded-full text-xs font-bold bg-red-100 text-red-800 dark:bg-red-900/50 dark:text-red-300';
    }

    const pillars = [
        { name: 'Assistive Technology (screen readers, Braille, captions)', val: at },
        { name: 'Internet Reliability & Solar Power Backup', val: conn },
        { name: 'Physical Accessibility (ramps & tactile paths)', val: phys },
        { name: 'Staff Training & Inclusive Policy Enforcement', val: staff }
    ].sort((a, b) => a.val - b.val);

    rec.textContent = `Lowest pillar is ${pillars[0].name} (${pillars[0].val}%). Prioritizing this dimension yields the fastest Universal Access gain for Nsukka users.`;
}

async function handleSaveFacilityAudit() {
    const presetKey = document.getElementById('center-preset').value;
    const facilityName = document.getElementById('audit-facility-name').value.trim() || 'Unnamed Nsukka Facility';
    const lga = document.getElementById('audit-lga').value.trim() || 'Nsukka LGA, Enugu';
    const auditorName = document.getElementById('audit-auditor').value.trim() || 'Research Team';
    const fieldNotes = document.getElementById('audit-notes').value.trim();

    const payload = {
        preset_key: presetKey,
        facility_name: facilityName,
        lga,
        auditor_name: auditorName,
        physical: parseInt(document.getElementById('slider-physical').value, 10),
        assistive_tech: parseInt(document.getElementById('slider-at').value, 10),
        connectivity: parseInt(document.getElementById('slider-connectivity').value, 10),
        staff_policy: parseInt(document.getElementById('slider-staff').value, 10),
        field_notes: fieldNotes
    };

    if (AccessUAApi.online) {
        try {
            await AccessUAApi.createAudit(payload);
            document.getElementById('audit-notes').value = '';
            await refreshAuditsTable();
            showToast(`Audit saved for ${facilityName}`);
            return;
        } catch (err) {
            showToast(`Could not save audit: ${err.message}`);
            return;
        }
    }

    // Offline local storage fallback
    const localAudits = JSON.parse(localStorage.getItem('accessua_audits_list') || '[]');
    localAudits.unshift({
        id: Date.now(),
        ...payload,
        composite_score: parseInt(document.getElementById('sim-total-score').textContent, 10),
        readiness_tier: document.getElementById('sim-tier-badge').textContent.trim(),
        priority_recommendation: document.getElementById('sim-recommendation').textContent.trim(),
        created_at: new Date().toISOString().slice(0, 19).replace('T', ' ')
    });
    localStorage.setItem('accessua_audits_list', JSON.stringify(localAudits));
    await refreshAuditsTable();
    showToast('Audit saved locally (Offline mode)');
}

async function refreshAuditsTable() {
    const tbody = document.getElementById('audits-table-body');
    if (!tbody) return;

    if (AccessUAApi.online) {
        try {
            savedAuditsCache = await AccessUAApi.listAudits();
        } catch (_) {}
    } else {
        savedAuditsCache = JSON.parse(localStorage.getItem('accessua_audits_list') || '[]');
    }

    if (!savedAuditsCache.length) {
        tbody.innerHTML = '<tr><td colspan="6" class="py-4 text-center text-xs text-slate-500">No facility audits recorded yet.</td></tr>';
        return;
    }

    tbody.innerHTML = savedAuditsCache.map(a => `
        <tr class="border-b border-slate-100 dark:border-slate-800/70">
            <td class="py-3 pr-3 font-semibold text-slate-900 dark:text-white">
                ${escapeHtml(a.facility_name)}
                <div class="text-xs font-normal text-slate-500 dark:text-slate-400">${escapeHtml(a.lga)} &bull; ${escapeHtml(a.auditor_name)}</div>
            </td>
            <td class="py-3 px-3 font-mono text-xs">${a.physical}% / ${a.assistive_tech}% / ${a.connectivity}% / ${a.staff_policy}%</td>
            <td class="py-3 px-3 font-extrabold text-emerald-700 dark:text-emerald-400">${a.composite_score}/100</td>
            <td class="py-3 px-3 text-xs text-slate-600 dark:text-slate-300">${escapeHtml(a.readiness_tier)}</td>
            <td class="py-3 pl-3 text-right whitespace-nowrap space-x-2">
                ${AccessUAApi.online ? `<a href="${AccessUAApi.baseUrl}/audits/${a.id}/report" class="text-xs font-semibold text-emerald-700 dark:text-emerald-400 hover:underline">Report</a>` : ''}
                <button type="button" onclick="handleDeleteAudit(${a.id})" class="text-xs font-semibold text-red-600 dark:text-red-400 hover:underline">Delete</button>
            </td>
        </tr>
    `).join('');
}

async function handleDeleteAudit(auditId) {
    if (AccessUAApi.online) {
        try {
            await AccessUAApi.deleteAudit(auditId);
            await refreshAuditsTable();
            showToast('Facility audit deleted');
            return;
        } catch (err) {
            showToast(`Delete failed: ${err.message}`);
            return;
        }
    }
    const localAudits = JSON.parse(localStorage.getItem('accessua_audits_list') || '[]').filter(a => a.id !== auditId);
    localStorage.setItem('accessua_audits_list', JSON.stringify(localAudits));
    await refreshAuditsTable();
    showToast('Deleted local audit');
}

function exportNsukkaReport() {
    const centerName = document.getElementById('audit-facility-name').value.trim() || 'Nsukka Facility';
    const lga = document.getElementById('audit-lga').value.trim() || 'Nsukka LGA, Enugu';
    const auditor = document.getElementById('audit-auditor').value.trim() || 'Research Team';
    const score = document.getElementById('sim-total-score').textContent;
    const tier = document.getElementById('sim-tier-badge').textContent.trim();
    const rec = document.getElementById('sim-recommendation').textContent.trim();
    const notes = document.getElementById('audit-notes').value.trim();

    const report = [
        'ACCESSUA NIGERIA — NSUKKA / ENUGU READINESS SUMMARY REPORT',
        '==========================================================',
        `Date: ${new Date().toLocaleDateString('en-NG')}`,
        `Audited Facility: ${centerName}`,
        `Location / LGA: ${lga}`,
        `Auditor: ${auditor}`,
        `Composite UA Score: ${score}/100 (${tier})`,
        '',
        'Dimension Breakdown:',
        `- Physical Accessibility: ${document.getElementById('slider-physical').value}%`,
        `- Assistive Technology: ${document.getElementById('slider-at').value}%`,
        `- Connectivity & Power Backup: ${document.getElementById('slider-connectivity').value}%`,
        `- Staff Training & Policy: ${document.getElementById('slider-staff').value}%`,
        '',
        `Priority Recommendation: ${rec}`,
        notes ? `\nField Notes: ${notes}` : ''
    ].filter(Boolean).join('\n');

    const slug = centerName.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
    triggerBlobDownload(report, `Nsukka_UA_Report_${slug || 'facility'}.txt`, 'text/plain;charset=utf-8;');
    showToast('Nsukka readiness report exported');
}

function exportAllAuditsCsv() {
    if (AccessUAApi.online) {
        window.location.href = `${AccessUAApi.baseUrl}/audits/export/csv`;
        showToast('Exporting all facility audits as CSV');
        return;
    }
    showToast('Connect backend API to export database audit log CSV.');
}

// =========================================================================
// 7. UTILITIES & INITIALIZATION
// =========================================================================
function triggerBlobDownload(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function escapeHtml(str) {
    return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function showToast(message) {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = 'pointer-events-auto bg-slate-900 dark:bg-slate-800 text-white text-xs font-semibold px-4 py-3 rounded-xl shadow-lg border border-slate-700 transition-opacity duration-300';
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        setTimeout(() => toast.remove(), 300);
    }, 2800);
}

window.addEventListener('DOMContentLoaded', async () => {
    await AccessUAApi.checkHealth();
    updateApiBadge(AccessUAApi.online);

    overviewState = await AccessUAApi.getOverview();
    updateApiBadge(AccessUAApi.online);

    renderKpis();
    renderCharts();
    await initPresets();
    await calculateGap();
    await refreshNotesList();
    await refreshAuditsTable();
});
