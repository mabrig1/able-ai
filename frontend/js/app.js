/**
 * AccessUA Nigeria v3 — frontend controller.
 * Talks to the FastAPI backend through AccessUAApi (api.js) and falls back to
 * bundled benchmarks + localStorage when the API is unreachable.
 */
const TABS = ['overview', 'blueprint', 'nsukka'];
const PREFS_KEY = 'accessua_prefs';
const SMALL_N = 30;

const state = {
    fontSize: 16,
    highContrast: false,
    identifier: 'd3',
    regionalMode: 'ua_score',
    overview: null,
    presets: {},
    audits: [],
    notes: [],
    auditSummary: null,
    charts: {}
};

// Mirrors backend/services/audits_service.py so the simulator responds instantly.
const PILLARS = [
    { key: 'physical', slider: 'slider-physical', weight: 'w-physical', label: 'Physical',
      name: 'Physical Accessibility (ramps & tactile paths)',
      actions: ['Install ramps at 1:12 gradient with handrails at main entrances',
                'Add tactile paving from gate to service points and colour-contrast step edges',
                'Provide at least one accessible toilet and lowered service counter'] },
    { key: 'assistive_tech', slider: 'slider-at', weight: 'w-at', label: 'Assistive tech',
      name: 'Assistive Technology (screen readers, Braille, captions)',
      actions: ['Set up NVDA (free, open-source) screen-reader workstations with headphones',
                'Enable live captions / transcription on shared PCs and projectors',
                'Procure a Braille embosser or partner with a regional Braille production unit'] },
    { key: 'connectivity', slider: 'slider-connectivity', weight: 'w-connectivity', label: 'Connectivity',
      name: 'Internet Reliability & Solar Power Backup',
      actions: ['Add solar + inverter backup sized for accessible workstations during outages',
                'Negotiate a dedicated data plan or USPF-supported last-mile link',
                'Offer USSD / voice-first service alternatives for low-bandwidth users'] },
    { key: 'staff_policy', slider: 'slider-staff', weight: 'w-staff', label: 'Staff & policy',
      name: 'Staff Training & Inclusive Policy Enforcement',
      actions: ['Run disability-etiquette and assistive-tech training for all front-desk staff',
                'Adopt a written accessibility policy aligned with the 2018 Disability Act',
                'Appoint an accessibility focal person and a feedback channel for PWD users'] }
];
// Tie-break order used by the backend (PILLAR_INFO order).
const PILLAR_ORDER = ['physical', 'assistive_tech', 'connectivity', 'staff_policy'];
const TIERS = [
    { min: 75, level: 'strong', label: 'Strong Readiness — Model Hub Potential',
      cls: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300' },
    { min: 45, level: 'moderate', label: 'Moderate Readiness — Targeted Upgrades Needed',
      cls: 'bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300' },
    { min: 0, level: 'critical', label: 'Critical Deficit — Urgent Policy Intervention',
      cls: 'bg-red-100 text-red-800 dark:bg-red-900/50 dark:text-red-300' }
];

const $ = id => document.getElementById(id);
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// =========================================================================
// 1. PREFERENCES & ACCESSIBILITY CONTROLS
// =========================================================================
function savePrefs() {
    try {
        localStorage.setItem(PREFS_KEY, JSON.stringify({
            dark: document.documentElement.classList.contains('dark'),
            highContrast: state.highContrast,
            fontSize: state.fontSize,
            identifier: state.identifier
        }));
    } catch (_) {}
}

function loadPrefs() {
    let prefs = {};
    try { prefs = JSON.parse(localStorage.getItem(PREFS_KEY) || '{}'); } catch (_) {}
    state.fontSize = prefs.fontSize || 16;
    state.highContrast = !!prefs.highContrast;
    state.identifier = prefs.identifier || 'd3';
    document.body.classList.toggle('high-contrast', state.highContrast);
    $('hc-toggle').setAttribute('aria-pressed', state.highContrast);
    $('identifier-select').value = state.identifier;
    syncThemeControls();
}

function syncThemeControls() {
    const isDark = document.documentElement.classList.contains('dark');
    $('theme-toggle').setAttribute('aria-pressed', isDark);
    $('theme-label').textContent = isDark ? 'Light Mode' : 'Dark Mode';
    $('theme-icon-moon').classList.toggle('hidden', isDark);
    $('theme-icon-sun').classList.toggle('hidden', !isDark);
}

function adjustFontSize(delta) {
    state.fontSize = Math.min(22, Math.max(13, state.fontSize + delta));
    document.documentElement.style.setProperty('--base-font-size', state.fontSize + 'px');
    savePrefs();
    showToast(`Font size set to ${state.fontSize}px`);
}

function resetFontSize() {
    state.fontSize = 16;
    document.documentElement.style.setProperty('--base-font-size', '16px');
    savePrefs();
    showToast('Font size reset to default (16px)');
}

function toggleDarkMode() {
    document.documentElement.classList.toggle('dark');
    syncThemeControls();
    savePrefs();
    renderAllCharts();
}

function toggleHighContrast() {
    state.highContrast = !state.highContrast;
    document.body.classList.toggle('high-contrast', state.highContrast);
    $('hc-toggle').setAttribute('aria-pressed', state.highContrast);
    savePrefs();
    renderAllCharts();
    showToast(state.highContrast ? 'High-contrast mode enabled' : 'High-contrast mode disabled');
}

document.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) || e.target.isContentEditable) return;
    if ($('help-dialog').open) return;
    const k = e.key.toLowerCase();
    if (k === '1' || k === '2' || k === '3') switchTab(TABS[Number(k) - 1]);
    else if (k === 'd') toggleDarkMode();
    else if (k === 'h') toggleHighContrast();
    else if (e.key === '?') $('help-dialog').showModal();
});

// =========================================================================
// 2. TABS (WAI-ARIA tablist pattern) & CONNECTION STATUS
// =========================================================================
function switchTab(tabId, focus = false) {
    TABS.forEach(id => {
        const btn = $(`tab-${id}`);
        const active = id === tabId;
        btn.setAttribute('aria-selected', active);
        btn.tabIndex = active ? 0 : -1;
        $(`panel-${id}`).classList.toggle('hidden', !active);
        if (active && focus) btn.focus();
    });
    if (tabId === 'overview' || tabId === 'nsukka') {
        setTimeout(() => Object.values(state.charts).forEach(c => c && c.resize()), 50);
    }
}

document.querySelector('[role="tablist"]').addEventListener('keydown', (e) => {
    const current = TABS.findIndex(id => $(`tab-${id}`).getAttribute('aria-selected') === 'true');
    let next = null;
    if (e.key === 'ArrowRight') next = (current + 1) % TABS.length;
    else if (e.key === 'ArrowLeft') next = (current - 1 + TABS.length) % TABS.length;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = TABS.length - 1;
    if (next !== null) {
        e.preventDefault();
        switchTab(TABS[next], true);
    }
});

function updateApiBadge(isOnline) {
    const pill = $('api-status-pill');
    if (isOnline) {
        pill.className = 'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-900/70 text-emerald-200 border border-emerald-700';
        $('api-status-dot').className = 'w-2 h-2 rounded-full bg-emerald-400';
        $('api-status-text').textContent = 'API Connected (SQLite)';
    } else {
        pill.className = 'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-900/70 text-amber-200 border border-amber-700';
        $('api-status-dot').className = 'w-2 h-2 rounded-full bg-amber-400';
        $('api-status-text').textContent = 'Offline Fallback Mode';
    }
}

// =========================================================================
// 3. OVERVIEW: KPIs, CHARTS, DATA TABLES
// =========================================================================
function applyOverview(overview) {
    state.overview = overview;
    renderKpis();
    renderCharts();
    refreshDisaggregation();
}

function renderKpis() {
    const { kpis: k, status: s } = state.overview;
    $('kpi-pwd-pop').textContent = k.pwd_population_display;
    $('kpi-pwd-sub').textContent = k.pwd_population_sub;
    $('kpi-prevalence').textContent = `${k.adult_prevalence_pct}%`;
    $('kpi-prevalence-sub').textContent = k.adult_prevalence_sub;
    const sign = k.digital_gap_pp > 0 ? '+' : '';
    $('kpi-gap').textContent = `${sign}${k.digital_gap_pp} pp`;
    let gapSub = k.digital_gap_sub;
    if (k.digital_gap_p !== undefined && k.digital_gap_p !== null) gapSub += `; ${pText(k.digital_gap_p)}`;
    $('kpi-gap-sub').textContent = gapSub;
    $('kpi-se-index').innerHTML = `${escapeHtml(k.southeast_ua_index)}<span class="text-lg font-semibold text-slate-400">/100</span>`;
    $('kpi-se-sub').textContent = k.southeast_ua_sub;

    $('active-data-mode-label').textContent = s.label;
    $('banner-reset-btn').classList.toggle('hidden', s.mode !== 'custom');
    $('identifier-note').textContent = s.mode === 'custom'
        ? `Classification: ${s.identifier_label || state.identifier}.`
        : 'Benchmarks are fixed published estimates; the identifier applies once respondent-level microdata is loaded.';
}

function getChartColors() {
    const isDark = document.documentElement.classList.contains('dark');
    if (state.highContrast) {
        return { text: '#FFFF00', grid: '#555500', c1: '#FFFF00', c2: '#00FFFF', c3: '#FF00FF', muted: '#FFFF00', hi: '#00FFFF' };
    }
    return {
        text: isDark ? '#e2e8f0' : '#334155',
        grid: isDark ? '#1e293b' : '#e2e8f0',
        c1: '#059669', c2: '#2563eb', c3: '#7c3aed',
        muted: isDark ? '#475569' : '#94a3b8', hi: '#059669'
    };
}

function baseChartOptions(colors) {
    return {
        responsive: true,
        maintainAspectRatio: false,
        animation: reducedMotion ? false : undefined,
        plugins: { legend: { labels: { color: colors.text, font: { family: 'Inter', weight: '600' } } } }
    };
}

function replaceChart(key, canvasId, config) {
    if (state.charts[key]) state.charts[key].destroy();
    state.charts[key] = new Chart($(canvasId).getContext('2d'), config);
}

function renderCharts() {
    if (!state.overview || typeof Chart === 'undefined') return;
    const colors = getChartColors();
    const residence = $('residence-filter').value;
    const dom = state.overview.domains;
    const dSet = dom.settings[residence] || dom.settings.all;

    const datasets = [
        { label: 'Mobile Phone (%)', data: dSet.mobile, backgroundColor: colors.c1, borderRadius: 6 },
        { label: 'Internet Use (%)', data: dSet.internet, backgroundColor: colors.c2, borderRadius: 6 },
        { label: 'Computer / AT (%)', data: dSet.computer, backgroundColor: colors.c3, borderRadius: 6 }
    ];
    if (dSet.reference) {
        datasets.push({
            type: 'line', label: 'No-disability internet use (reference)',
            data: dom.labels.map(() => dSet.reference.internet),
            borderColor: colors.c2, borderDash: [6, 4], borderWidth: 2, pointRadius: 0, fill: false
        });
    }
    const opts = baseChartOptions(colors);
    opts.plugins.legend.position = 'top';
    opts.plugins.tooltip = {
        mode: 'index', intersect: false,
        callbacks: { afterTitle: items => dSet.n ? `n = ${dSet.n[items[0].dataIndex]} with difficulty` : '' }
    };
    opts.scales = {
        x: { ticks: { color: colors.text }, grid: { display: false } },
        y: { beginAtZero: true, max: 100, ticks: { color: colors.text, callback: v => v + '%' }, grid: { color: colors.grid } }
    };
    replaceChart('domain', 'domainChart', { type: 'bar', data: { labels: dom.labels, datasets }, options: opts });
    renderDomainTable(dom, dSet);

    const regions = state.overview.regions;
    const metric = regions[state.regionalMode];
    const regOpts = baseChartOptions(colors);
    regOpts.indexAxis = 'y';
    regOpts.plugins.legend = { display: false };
    regOpts.plugins.tooltip = { callbacks: { label: ctx => {
        const unit = state.regionalMode === 'at_gap' ? '%' : ' / 100';
        const n = regions.n ? ` (n = ${regions.n[ctx.dataIndex]})` : '';
        return `${ctx.parsed.x}${unit}${n}`;
    } } };
    regOpts.scales = {
        x: { beginAtZero: true, max: 100, ticks: { color: colors.text }, grid: { color: colors.grid } },
        y: { ticks: { color: colors.text, font: { weight: '600' } }, grid: { display: false } }
    };
    replaceChart('regional', 'regionalChart', {
        type: 'bar',
        data: { labels: regions.zones, datasets: [{
            label: metric.label, data: metric.data, borderRadius: 6,
            backgroundColor: regions.zones.map((_, i) => (i === regions.highlight_index ? colors.hi : colors.muted))
        }] },
        options: regOpts
    });
    $('regional-chart-title').textContent = `Geopolitical Zone Comparison: ${metric.label}`;
    renderRegionalTable(regions);
}

function renderDomainTable(dom, dSet) {
    const hasN = Array.isArray(dSet.n);
    const rows = dom.labels.map((label, i) => {
        const small = hasN && dSet.n[i] < SMALL_N;
        return `<tr><th scope="row">${escapeHtml(label)}</th>
            <td>${dSet.mobile[i]}%</td><td>${dSet.internet[i]}%</td><td>${dSet.computer[i]}%</td>
            ${hasN ? `<td>${dSet.n[i]}${small ? ' <span class="text-amber-600 dark:text-amber-400">(small n)</span>' : ''}</td>` : ''}</tr>`;
    }).join('');
    const ref = dSet.reference
        ? `<tr class="italic"><th scope="row">No disability (reference)</th><td>${dSet.reference.mobile}%</td><td>${dSet.reference.internet}%</td><td>${dSet.reference.computer}%</td><td>${dSet.reference_n}</td></tr>`
        : '';
    $('domain-table').innerHTML = `<table class="data-table"><caption class="text-left text-xs mb-1 text-slate-500">ICT access by WG domain (${escapeHtml($('residence-filter').selectedOptions[0].text)})</caption>
        <thead><tr><th scope="col">Domain</th><th scope="col">Mobile</th><th scope="col">Internet</th><th scope="col">Computer/AT</th>${hasN ? '<th scope="col">n</th>' : ''}</tr></thead>
        <tbody>${rows}${ref}</tbody></table>`;
}

function renderRegionalTable(regions) {
    const rows = regions.zones.map((z, i) => `<tr><th scope="row">${escapeHtml(z)}</th><td>${regions.ua_score.data[i]}</td><td>${regions.at_gap.data[i]}%</td>${regions.n ? `<td>${regions.n[i]}</td>` : ''}</tr>`).join('');
    $('regional-table').innerHTML = `<table class="data-table"><thead><tr><th scope="col">Zone</th><th scope="col">UA index</th><th scope="col">AT unmet need</th>${regions.n ? '<th scope="col">n</th>' : ''}</tr></thead><tbody>${rows}</tbody></table>`;
}

function toggleTable(btn, id) {
    const el = $(id);
    const show = el.classList.contains('hidden');
    el.classList.toggle('hidden', !show);
    btn.setAttribute('aria-expanded', show);
    btn.textContent = show ? 'Hide data table' : 'Show data table';
}

function toggleRegionalMetric() {
    state.regionalMode = state.regionalMode === 'ua_score' ? 'at_gap' : 'ua_score';
    $('regional-metric-btn').textContent = state.regionalMode === 'ua_score'
        ? 'Switch to: Assistive Tech Gap (%)' : 'Switch to: UA Readiness Score';
    renderCharts();
}

async function handleIdentifierChange() {
    state.identifier = $('identifier-select').value;
    savePrefs();
    applyOverview(await AccessUAApi.getOverview(state.identifier));
    if (state.overview.status.mode === 'custom') showToast('Recomputed with the selected disability identifier');
}

// =========================================================================
// 4. DISAGGREGATION
// =========================================================================
async function refreshDisaggregation() {
    const msg = $('disagg-message');
    const content = $('disagg-content');
    const showMessage = (text) => {
        msg.textContent = text;
        msg.classList.remove('hidden');
        content.classList.add('hidden');
    };
    if (!AccessUAApi.online) return showMessage('Disaggregation needs the backend API and respondent-level microdata.');

    let res;
    try {
        res = await AccessUAApi.getDisaggregation(state.identifier, $('disagg-indicator').value, $('disagg-group').value);
    } catch (err) {
        return showMessage(`Could not load disaggregation: ${err.message}`);
    }
    if (!res.available) return showMessage(res.message);
    msg.classList.add('hidden');
    content.classList.remove('hidden');

    const colors = getChartColors();
    const groups = res.groups;
    const opts = baseChartOptions(colors);
    opts.plugins.tooltip = { callbacks: { label: ctx => {
        const g = groups[ctx.dataIndex];
        const isPwd = ctx.datasetIndex === 0;
        const ci = isPwd ? g.pwd_ci : g.non_pwd_ci;
        const n = isPwd ? g.pwd_n : g.non_pwd_n;
        return `${ctx.dataset.label}: ${ctx.parsed.y}% (95% CI ${ci[0]}-${ci[1]}, n = ${n})`;
    } } };
    opts.scales = {
        x: { ticks: { color: colors.text }, grid: { display: false } },
        y: { beginAtZero: true, max: 100, ticks: { color: colors.text, callback: v => v + '%' }, grid: { color: colors.grid } }
    };
    replaceChart('disagg', 'disaggChart', {
        type: 'bar',
        data: { labels: groups.map(g => g.group), datasets: [
            { label: 'Persons with disabilities', data: groups.map(g => g.pwd_rate), backgroundColor: colors.c3, borderRadius: 6 },
            { label: 'Persons without disabilities', data: groups.map(g => g.non_pwd_rate), backgroundColor: colors.c1, borderRadius: 6 }
        ] },
        options: opts
    });

    const rows = groups.map(g => `<tr>
        <th scope="row">${escapeHtml(g.group)}</th>
        <td>${g.n}</td><td>${g.prevalence_pct}%</td>
        <td>${g.pwd_rate}% <span class="text-slate-500">[${g.pwd_ci[0]}-${g.pwd_ci[1]}]</span> n=${g.pwd_n}${g.small_sample ? ' <span class="text-amber-600 dark:text-amber-400" title="Fewer than 30 PWD respondents">⚠ small n</span>' : ''}</td>
        <td>${g.non_pwd_rate}% <span class="text-slate-500">[${g.non_pwd_ci[0]}-${g.non_pwd_ci[1]}]</span> n=${g.non_pwd_n}</td>
        <td>${g.gap_pp === null ? '—' : (g.gap_pp > 0 ? '+' : '') + g.gap_pp + ' pp'}</td>
        <td>${g.dpi === null ? '—' : g.dpi.toFixed(2)}</td>
        <td>${g.p_value === null ? '—' : formatP(g.p_value)}</td></tr>`).join('');
    $('disagg-table').innerHTML = `<table class="data-table">
        <caption class="text-left text-xs mb-1 text-slate-500">${escapeHtml(res.indicator_label)} by ${escapeHtml(res.group_label.toLowerCase())}; 95% Wilson CIs in brackets</caption>
        <thead><tr><th scope="col">${escapeHtml(res.group_label)}</th><th scope="col">n</th><th scope="col">PWD share</th><th scope="col">PWD rate</th><th scope="col">Non-PWD rate</th><th scope="col">Gap</th><th scope="col">DPI</th><th scope="col">p (χ²)</th></tr></thead>
        <tbody>${rows}</tbody></table>`;
}

// =========================================================================
// 5. DATASETS: CATALOG, TEMPLATE, UPLOAD, PARITY
// =========================================================================
const BADGE = {
    emerald: 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-800 dark:text-emerald-300',
    blue: 'bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-300',
    amber: 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300',
    indigo: 'bg-indigo-100 dark:bg-indigo-900/40 text-indigo-800 dark:text-indigo-300'
};

async function renderCatalog() {
    const datasets = await AccessUAApi.getCatalog();
    $('catalog-body').innerHTML = datasets.map(d => `<tr>
        <td class="py-3.5 pr-4 font-semibold text-slate-900 dark:text-white">${d.url
            ? `<a href="${escapeHtml(d.url)}" target="_blank" rel="noopener noreferrer" class="underline decoration-dotted hover:text-emerald-700 dark:hover:text-emerald-400">${escapeHtml(d.source)}<span class="sr-only"> (opens in new tab)</span></a>`
            : escapeHtml(d.source)}</td>
        <td class="py-3.5 px-4"><span class="px-2 py-0.5 rounded text-xs font-medium ${BADGE[d.badge_color] || BADGE.emerald}">${escapeHtml(d.access_format)}</span></td>
        <td class="py-3.5 px-4 text-slate-600 dark:text-slate-300 hc-muted">${d.variables.map(v => `<code>${escapeHtml(v)}</code>`).join(', ')}</td>
        <td class="py-3.5 pl-4 text-slate-600 dark:text-slate-300 hc-muted">${escapeHtml(d.use_case)}</td></tr>`).join('');
}

function downloadCSVTemplate() {
    if (AccessUAApi.online) {
        window.location.href = `${AccessUAApi.baseUrl}/datasets/template`;
        showToast('Downloading CSV merge template');
        return;
    }
    const headers = ['respondent_id', 'dataset_source', 'year', 'geopolitical_zone', 'state',
        'lga_type_urban_rural_semi', 'age', 'sex', 'wealth_quintile',
        'wgss_seeing', 'wgss_hearing', 'wgss_mobility', 'wgss_cognition',
        'wgss_communicating', 'wgss_selfcare', 'wgss_any_difficulty',
        'mobile_ownership', 'internet_use_12m', 'computer_or_at_access'];
    const rows = [
        ['NG_001', 'DHS_2025_26', '2026', 'South-East', 'Enugu', 'Semi-Urban', '24', 'F', '3', '3', '1', '1', '1', '1', '1', '1', '1', '1', '0'],
        ['NG_002', 'NLSS_NBS', '2024', 'South-East', 'Enugu', 'Rural', '47', 'M', '2', '1', '1', '3', '1', '1', '1', '1', '1', '0', '0'],
        ['NG_003', 'WB_DDH', '2025', 'South-West', 'Lagos', 'Urban', '31', 'F', '4', '1', '1', '1', '1', '1', '1', '0', '1', '1', '1']
    ];
    triggerBlobDownload([headers.join(','), ...rows.map(r => r.join(','))].join('\n'), 'AccessUA_Nigeria_Secondary_Merge_Template.csv', 'text/csv;charset=utf-8;');
    showToast('CSV merge template downloaded');
}

function exportActiveMicrodata() {
    if (!AccessUAApi.online) return showToast('Start the backend to export microdata.');
    if (!state.overview || state.overview.status.mode !== 'custom') return showToast('Load or upload microdata first.');
    window.location.href = `${AccessUAApi.baseUrl}/datasets/export`;
}

function renderValidation(v) {
    const box = $('upload-validation');
    if (!v) { box.classList.add('hidden'); return; }
    const ok = v.rows_skipped === 0;
    box.className = `rounded-xl border p-4 text-sm ${ok
        ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800'
        : 'bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800'}`;
    const errs = v.errors.map(e => `<li>Row ${e.row}: ${escapeHtml(e.error)}</li>`).join('');
    box.innerHTML = `<p class="font-bold">Validation: ${v.rows_ingested} of ${v.rows_read} rows ingested${v.rows_skipped ? `, ${v.rows_skipped} skipped` : ''}.</p>
        ${errs ? `<ul class="list-disc pl-5 mt-2 space-y-0.5 text-xs font-mono">${errs}</ul>` : ''}
        ${v.errors_truncated ? '<p class="text-xs mt-1">Only the first errors are listed.</p>' : ''}
        ${v.unrecognised_zones && v.unrecognised_zones.length ? `<p class="text-xs mt-2">Unrecognised zones (excluded from zone chart): ${v.unrecognised_zones.map(escapeHtml).join(', ')}</p>` : ''}`;
}

async function handleMicrodataUpload(event) {
    const file = event.target.files[0];
    if (!file) return;
    if (!AccessUAApi.online) return showToast('Start the FastAPI backend to ingest custom CSV microdata.');
    try {
        const res = await AccessUAApi.uploadMicrodataCsv(file, state.identifier);
        applyOverview(res.overview);
        renderValidation(res.overview.validation);
        showToast(res.message);
    } catch (err) {
        renderValidation(null);
        showToast(`Upload error: ${err.message}`);
    } finally {
        event.target.value = '';
    }
}

async function handleLoadSampleMicrodata() {
    if (!AccessUAApi.online) return showToast('Start the FastAPI backend to load the 150-row sample dataset.');
    try {
        const res = await AccessUAApi.loadSampleMicrodata(state.identifier);
        applyOverview(res.overview);
        renderValidation(res.overview.validation);
        showToast(res.message);
    } catch (err) {
        showToast(`Error: ${err.message}`);
    }
}

async function handleResetDatasets() {
    if (!AccessUAApi.online) return;
    try {
        const res = await AccessUAApi.resetDatasets(state.identifier);
        applyOverview(res.overview);
        renderValidation(null);
        showToast(res.message);
    } catch (err) {
        showToast(`Reset failed: ${err.message}`);
    }
}

function copyPaperAbstract() {
    const text = 'Title: Digital Divide Within the Divide: Spatial and Socioeconomic Determinants of Universal Access to ICT Among Persons with Disabilities in Nigeria.\nTarget Journals: Telecommunications Policy; Information Technology for Development.\nData: Harmonized Nigeria DHS, World Bank Disability Data Hub, and NBS NLSS microdata (Washington Group Short Set, DISABILITY3 identifier with sensitivity analyses).\nMethods: Multilevel Logistic Regression & Oaxaca-Blinder Decomposition.';
    const done = () => showToast('Concept pitch copied to clipboard');
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, () => fallbackCopy(text, done));
    } else {
        fallbackCopy(text, done);
    }
}

function fallbackCopy(text, done) {
    const ta = document.createElement('textarea');
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
    done();
}

function readNumber(id) {
    const v = parseFloat($(id).value);
    return Number.isFinite(v) ? v : null;
}

function interpretDpi(dpi) {
    if (dpi >= 0.95) return 'Near-parity or full Universal Access parity between PWD and non-PWD populations.';
    if (dpi >= 0.70) return 'Moderate disability inclusion gap; targeted assistive tech and affordability subsidies advised.';
    return 'Severe structural digital divide; urgent USPF & National Disability Act intervention indicated.';
}

let parityTimer = null;
function calculateGap() {
    clearTimeout(parityTimer);
    parityTimer = setTimeout(runParity, 150);
}

async function runParity() {
    const clamp = v => Math.min(100, Math.max(0, v || 0));
    const nonPwd = clamp(readNumber('calc-nonpwd'));
    const pwd = clamp(readNumber('calc-pwd'));
    const nNon = readNumber('calc-n-nonpwd');
    const nPwd = readNumber('calc-n-pwd');
    const payload = { non_pwd_rate: nonPwd, pwd_rate: pwd };
    if (nNon >= 1 && nPwd >= 1) {
        payload.n_non_pwd = Math.round(nNon);
        payload.n_pwd = Math.round(nPwd);
    }

    let res = null;
    if (AccessUAApi.online) {
        try { res = await AccessUAApi.calculateParity(payload); } catch (_) {}
    }
    if (!res) {
        const dpi = nonPwd > 0 ? pwd / nonPwd : 0;
        let or = null;
        if (nonPwd > 0 && nonPwd < 100 && pwd > 0 && pwd < 100) {
            const p1 = pwd / 100, p0 = nonPwd / 100;
            or = (p1 / (1 - p1)) / (p0 / (1 - p0));
        }
        res = { absolute_gap_pp: pwd - nonPwd, parity_index_dpi: dpi, relative_odds_ratio: or, interpretation: interpretDpi(dpi), inference: null };
    }

    const sign = res.absolute_gap_pp > 0 ? '+' : '';
    $('gap-result-abs').textContent = `${sign}${res.absolute_gap_pp.toFixed(1)} pp`;
    $('gap-result-dpi').textContent = res.parity_index_dpi.toFixed(2);
    $('gap-result-or').textContent = res.relative_odds_ratio !== null ? res.relative_odds_ratio.toFixed(2) : 'N/A';
    $('gap-interpretation').textContent = res.interpretation;

    const inf = res.inference;
    $('gap-result-abs-ci').textContent = inf ? `95% CI ${inf.gap_ci_95[0]} to ${inf.gap_ci_95[1]}` : '';
    $('gap-result-or-ci').textContent = inf ? `95% CI ${inf.odds_ratio_ci_95[0]}-${inf.odds_ratio_ci_95[1]}` : '';
    const pEl = $('gap-pvalue');
    if (inf && inf.p_value !== null) {
        pEl.textContent = `χ² = ${inf.chi_square}, ${pText(inf.p_value)} — ${inf.significant_at_05 ? 'significant' : 'not significant'} at the 5% level`;
        pEl.classList.remove('hidden');
    } else {
        pEl.classList.add('hidden');
    }
}

// =========================================================================
// 6. RESEARCH NOTES (SQLite with localStorage fallback)
// =========================================================================
const LOCAL_NOTES = 'accessua_notes_list';
const LOCAL_AUDITS = 'accessua_audits_list';

function readLocal(key) {
    try { return JSON.parse(localStorage.getItem(key) || '[]'); } catch (_) { return []; }
}

function writeLocal(key, value) {
    localStorage.setItem(key, JSON.stringify(value));
}

const debouncedNotesRefresh = debounce(() => refreshNotesList(), 250);

async function refreshNotesList() {
    const q = $('note-search').value.trim();
    const cat = $('note-filter').value;
    if (AccessUAApi.online) {
        try { state.notes = await AccessUAApi.listNotes(q, cat); } catch (_) {}
    } else {
        const ql = q.toLowerCase();
        state.notes = readLocal(LOCAL_NOTES).filter(n =>
            (!cat || n.category === cat) && (!ql || `${n.title} ${n.content}`.toLowerCase().includes(ql)));
    }
    const box = $('saved-notes-list');
    if (!state.notes.length) {
        box.innerHTML = `<p class="text-xs text-slate-500 dark:text-slate-400 italic py-2">${q || cat ? 'No notes match your search.' : 'No saved research notes yet.'}</p>`;
        return;
    }
    box.innerHTML = state.notes.map(n => `
        <article class="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 flex flex-col gap-1.5">
            <div class="flex items-start justify-between gap-2">
                <div>
                    <span class="inline-block px-2 py-0.5 rounded text-[11px] font-bold bg-emerald-100 dark:bg-emerald-900/50 text-emerald-800 dark:text-emerald-300 mr-1.5">${escapeHtml(n.category)}</span>
                    <h3 class="inline font-bold text-sm text-slate-900 dark:text-white">${escapeHtml(n.title)}</h3>
                </div>
                <div class="shrink-0 space-x-2">
                    <button type="button" onclick="startNoteEdit(${Number(n.id)})" class="text-xs font-semibold text-blue-700 dark:text-blue-400 hover:underline" aria-label="Edit note: ${escapeHtml(n.title)}">Edit</button>
                    <button type="button" onclick="handleDeleteNote(${Number(n.id)})" class="text-xs font-semibold text-red-700 dark:text-red-400 hover:underline" aria-label="Delete note: ${escapeHtml(n.title)}">Delete</button>
                </div>
            </div>
            <p class="text-xs text-slate-700 dark:text-slate-300 hc-muted whitespace-pre-line leading-relaxed">${escapeHtml(n.content)}</p>
            ${n.updated_at ? `<p class="text-[11px] text-slate-500">Updated ${escapeHtml(n.updated_at)} UTC</p>` : ''}
        </article>`).join('');
}

function startNoteEdit(id) {
    const n = state.notes.find(x => Number(x.id) === id);
    if (!n) return;
    $('note-edit-id').value = id;
    $('note-title').value = n.title;
    $('note-category').value = n.category;
    $('research-notes').value = n.content;
    $('note-submit').textContent = 'Update Note';
    $('note-cancel').classList.remove('hidden');
    $('note-title').focus();
}

function cancelNoteEdit() {
    $('note-form').reset();
    $('note-edit-id').value = '';
    $('note-submit').textContent = '+ Save Note';
    $('note-cancel').classList.add('hidden');
}

async function handleSaveNote(event) {
    event.preventDefault();
    const payload = {
        title: $('note-title').value.trim(),
        category: $('note-category').value,
        content: $('research-notes').value.trim()
    };
    if (!payload.title || !payload.content) return showToast('Please provide both a note title and content.');
    const editId = $('note-edit-id').value ? Number($('note-edit-id').value) : null;

    if (AccessUAApi.online) {
        try {
            if (editId) await AccessUAApi.updateNote(editId, payload);
            else await AccessUAApi.createNote(payload);
            $('note-status').textContent = 'Saved to SQLite database';
        } catch (err) {
            return showToast(`Save failed: ${err.message}`);
        }
    } else {
        const notes = readLocal(LOCAL_NOTES);
        if (editId) {
            const i = notes.findIndex(n => n.id === editId);
            if (i >= 0) notes[i] = { ...notes[i], ...payload };
        } else {
            notes.unshift({ id: Date.now(), ...payload });
        }
        writeLocal(LOCAL_NOTES, notes);
    }
    cancelNoteEdit();
    await refreshNotesList();
    showToast(editId ? 'Research note updated' : (AccessUAApi.online ? 'Research note saved' : 'Saved note locally (offline mode)'));
}

async function handleDeleteNote(noteId) {
    if (!confirm('Delete this research note?')) return;
    if (AccessUAApi.online) {
        try { await AccessUAApi.deleteNote(noteId); } catch (err) { return showToast(`Delete failed: ${err.message}`); }
    } else {
        writeLocal(LOCAL_NOTES, readLocal(LOCAL_NOTES).filter(n => n.id !== noteId));
    }
    if (Number($('note-edit-id').value) === noteId) cancelNoteEdit();
    await refreshNotesList();
    showToast('Research note deleted');
}

// =========================================================================
// 7. NSUKKA SIMULATOR & FACILITY AUDITS
// =========================================================================
async function initPresets() {
    const presets = await AccessUAApi.getPresets();
    state.presets = {};
    presets.forEach(p => { state.presets[p.preset_key] = p; });
    $('center-preset').innerHTML = presets.map(p => `<option value="${escapeHtml(p.preset_key)}">${escapeHtml(p.name)}</option>`).join('');
    loadCenterPreset();
}

function loadCenterPreset() {
    const p = state.presets[$('center-preset').value];
    if (!p) return;
    $('audit-facility-name').value = p.name;
    $('audit-lga').value = p.lga || 'Nsukka LGA, Enugu';
    setPillarValues(p);
}

function setPillarValues(src) {
    PILLARS.forEach(pl => { $(pl.slider).value = src[pl.key]; });
    updateSimulator();
}

function readPillars() {
    const out = {};
    PILLARS.forEach(pl => { out[pl.key] = parseInt($(pl.slider).value, 10); });
    return out;
}

function readWeights() {
    const raw = {};
    PILLARS.forEach(pl => { raw[pl.key] = Math.max(0, parseFloat($(pl.weight).value) || 0); });
    const total = Object.values(raw).reduce((a, b) => a + b, 0);
    if (total <= 0) return { physical: 0.25, assistive_tech: 0.25, connectivity: 0.25, staff_policy: 0.25 };
    const out = {};
    PILLARS.forEach(pl => { out[pl.key] = raw[pl.key] / total; });
    return out;
}

function setWeights(w) {
    const weights = w || { physical: 0.25, assistive_tech: 0.25, connectivity: 0.25, staff_policy: 0.25 };
    PILLARS.forEach(pl => { $(pl.weight).value = Math.round((weights[pl.key] ?? 0.25) * 100); });
}

function resetWeights() {
    setWeights(null);
    updateSimulator();
}

function evaluateReadiness(values, weights) {
    const score = Math.floor(PILLARS.reduce((s, pl) => s + values[pl.key] * weights[pl.key], 0) + 0.5 + 1e-9);
    const tier = TIERS.find(t => score >= t.min);
    const ranked = [...PILLARS].sort((a, b) => (values[a.key] - values[b.key]) || (PILLAR_ORDER.indexOf(a.key) - PILLAR_ORDER.indexOf(b.key)));
    const lowest = ranked[0];
    return {
        score, tier, lowest,
        recommendation: `Lowest pillar is ${lowest.name} (${values[lowest.key]}%). Prioritizing this dimension yields the fastest Universal Access gain for Nsukka users.`,
        plan: ranked.filter(pl => values[pl.key] < 75)
    };
}

function updateSimulator() {
    const values = readPillars();
    const weights = readWeights();
    $('val-physical').textContent = values.physical + '%';
    $('val-at').textContent = values.assistive_tech + '%';
    $('val-connectivity').textContent = values.connectivity + '%';
    $('val-staff').textContent = values.staff_policy + '%';

    const equal = PILLARS.every(pl => Math.abs(weights[pl.key] - 0.25) < 1e-6);
    $('weights-summary').textContent = equal ? '(equal: 25% each)'
        : '(' + PILLARS.map(pl => `${pl.label} ${Math.round(weights[pl.key] * 100)}%`).join(', ') + ')';

    const r = evaluateReadiness(values, weights);
    $('sim-total-score').textContent = r.score;
    const badge = $('sim-tier-badge');
    badge.textContent = r.tier.label;
    badge.className = `mt-3 inline-flex items-center px-3 py-1 rounded-full text-xs font-bold ${r.tier.cls}`;
    $('sim-recommendation').textContent = r.recommendation;
    $('sim-actions').innerHTML = r.plan.length
        ? r.plan[0].actions.map(a => `<li>${escapeHtml(a)}</li>`).join('')
        : '<li>All pillars at 75% or above — document good practice and mentor nearby facilities.</li>';
    renderRadar(values);
}

function renderRadar(values) {
    if (typeof Chart === 'undefined') return;
    const colors = getChartColors();
    const datasets = [{
        label: 'This facility', data: PILLARS.map(pl => values[pl.key]),
        borderColor: colors.c1, backgroundColor: state.highContrast ? 'rgba(255,255,0,0.15)' : 'rgba(5,150,105,0.2)', pointRadius: 3
    }];
    const s = state.auditSummary;
    if (s && s.count) {
        datasets.push({
            label: `Average of ${s.count} recorded audits`, data: PILLARS.map(pl => s.pillar_means[pl.key]),
            borderColor: colors.c2, backgroundColor: 'transparent', borderDash: [5, 4], pointRadius: 2
        });
    }
    const opts = baseChartOptions(colors);
    opts.plugins.legend.position = 'bottom';
    opts.plugins.legend.labels.boxWidth = 12;
    opts.scales = { r: {
        min: 0, max: 100, ticks: { display: false, stepSize: 25 },
        grid: { color: colors.grid }, angleLines: { color: colors.grid },
        pointLabels: { color: colors.text, font: { size: 11, weight: '600' } }
    } };
    if (state.charts.radar) {
        state.charts.radar.data.datasets = datasets;
        state.charts.radar.options = opts;
        state.charts.radar.update(reducedMotion ? 'none' : undefined);
    } else {
        replaceChart('radar', 'radarChart', { type: 'radar', data: { labels: PILLARS.map(pl => pl.label), datasets }, options: opts });
    }
}

function auditPayload() {
    return {
        preset_key: $('center-preset').value || null,
        facility_name: $('audit-facility-name').value.trim() || 'Unnamed Nsukka Facility',
        lga: $('audit-lga').value.trim() || 'Nsukka LGA, Enugu',
        auditor_name: $('audit-auditor').value.trim() || 'Research Team',
        field_notes: $('audit-notes').value.trim(),
        weights: readWeights(),
        ...readPillars()
    };
}

async function handleSaveFacilityAudit() {
    const payload = auditPayload();
    const editId = $('audit-edit-id').value ? Number($('audit-edit-id').value) : null;

    if (AccessUAApi.online) {
        try {
            if (editId) await AccessUAApi.updateAudit(editId, payload);
            else await AccessUAApi.createAudit(payload);
        } catch (err) {
            return showToast(`Could not save audit: ${err.message}`);
        }
    } else {
        const r = evaluateReadiness(readPillars(), payload.weights);
        const record = {
            ...payload, composite_score: r.score, readiness_tier: r.tier.label, tier_level: r.tier.level,
            priority_recommendation: r.recommendation
        };
        const audits = readLocal(LOCAL_AUDITS);
        if (editId) {
            const i = audits.findIndex(a => a.id === editId);
            if (i >= 0) audits[i] = { ...audits[i], ...record, updated_at: nowStamp() };
        } else {
            audits.unshift({ id: Date.now(), ...record, created_at: nowStamp() });
        }
        writeLocal(LOCAL_AUDITS, audits);
    }
    $('audit-notes').value = '';
    cancelAuditEdit();
    await refreshAuditsTable();
    showToast(`${editId ? 'Audit updated' : 'Audit saved'} for ${payload.facility_name}${AccessUAApi.online ? '' : ' (offline)'}`);
}

function startAuditEdit(id) {
    const a = state.audits.find(x => Number(x.id) === id);
    if (!a) return;
    $('audit-edit-id').value = id;
    $('audit-edit-label').textContent = `#${a.id} — ${a.facility_name}`;
    $('audit-edit-banner').classList.remove('hidden');
    $('audit-save-btn').textContent = 'Update Audit';
    if (a.preset_key && state.presets[a.preset_key]) $('center-preset').value = a.preset_key;
    $('audit-facility-name').value = a.facility_name;
    $('audit-lga').value = a.lga;
    $('audit-auditor').value = a.auditor_name;
    $('audit-notes').value = a.field_notes || '';
    setWeights(a.weights);
    setPillarValues(a);
    $('audit-facility-name').focus();
    $('audit-facility-name').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'center' });
}

function cancelAuditEdit() {
    $('audit-edit-id').value = '';
    $('audit-edit-banner').classList.add('hidden');
    $('audit-save-btn').textContent = 'Save Audit to Database';
}

const debouncedAuditsRefresh = debounce(() => refreshAuditsTable(), 250);

function localSummary(audits) {
    const n = audits.length;
    const means = {};
    PILLARS.forEach(pl => { means[pl.key] = n ? +(audits.reduce((s, a) => s + a[pl.key], 0) / n).toFixed(1) : 0; });
    return { count: n, mean_composite: n ? +(audits.reduce((s, a) => s + a.composite_score, 0) / n).toFixed(1) : 0, pillar_means: means };
}

async function refreshAuditsTable() {
    const q = $('audit-search').value.trim();
    const tier = $('audit-tier-filter').value;
    if (AccessUAApi.online) {
        try {
            [state.audits, state.auditSummary] = await Promise.all([AccessUAApi.listAudits(q, tier), AccessUAApi.getAuditSummary()]);
        } catch (_) {}
    } else {
        const all = readLocal(LOCAL_AUDITS);
        state.auditSummary = localSummary(all);
        const ql = q.toLowerCase();
        state.audits = all.filter(a => (!tier || a.tier_level === tier) &&
            (!ql || `${a.facility_name} ${a.lga} ${a.auditor_name} ${a.field_notes}`.toLowerCase().includes(ql)));
    }

    const s = state.auditSummary;
    if (s && s.count) {
        const weakest = s.weakest_pillar_name ? ` Weakest pillar on average: ${s.weakest_pillar_name}.` : '';
        const tiers = s.tiers ? ` (${s.tiers.strong} strong / ${s.tiers.moderate} moderate / ${s.tiers.critical} critical)` : '';
        $('audit-summary').textContent = `${s.count} audits, mean score ${s.mean_composite}/100${tiers}.${weakest}`;
    } else {
        $('audit-summary').textContent = 'No audits recorded yet.';
    }
    renderRadar(readPillars());

    const tbody = $('audits-table-body');
    if (!state.audits.length) {
        tbody.innerHTML = `<tr><td colspan="5" class="py-4 text-center text-xs text-slate-500">${q || tier ? 'No audits match the filters.' : 'No facility audits recorded yet.'}</td></tr>`;
        return;
    }
    const tierCls = lvl => (TIERS.find(t => t.level === lvl) || TIERS[1]).cls;
    tbody.innerHTML = state.audits.map(a => `
        <tr class="border-b border-slate-100 dark:border-slate-800/70">
            <td class="py-3 pr-3 font-semibold text-slate-900 dark:text-white">${escapeHtml(a.facility_name)}
                <div class="text-xs font-normal text-slate-500 dark:text-slate-400">${escapeHtml(a.lga)} &bull; ${escapeHtml(a.auditor_name)}${a.created_at ? ` &bull; ${escapeHtml(String(a.created_at).slice(0, 10))}` : ''}</div></td>
            <td class="py-3 px-3 font-mono text-xs">${a.physical}% / ${a.assistive_tech}% / ${a.connectivity}% / ${a.staff_policy}%</td>
            <td class="py-3 px-3 font-extrabold text-emerald-700 dark:text-emerald-400">${a.composite_score}/100</td>
            <td class="py-3 px-3"><span class="px-2 py-0.5 rounded-full text-[11px] font-bold ${tierCls(a.tier_level)}">${escapeHtml(a.readiness_tier)}</span></td>
            <td class="py-3 pl-3 text-right whitespace-nowrap space-x-2">
                <button type="button" onclick="startAuditEdit(${Number(a.id)})" class="text-xs font-semibold text-blue-700 dark:text-blue-400 hover:underline" aria-label="Edit audit of ${escapeHtml(a.facility_name)}">Edit</button>
                ${AccessUAApi.online ? `<a href="${AccessUAApi.baseUrl}/audits/${Number(a.id)}/report" class="text-xs font-semibold text-emerald-700 dark:text-emerald-400 hover:underline" aria-label="Download report for ${escapeHtml(a.facility_name)}">Report</a>` : ''}
                <button type="button" onclick="handleDeleteAudit(${Number(a.id)})" class="text-xs font-semibold text-red-700 dark:text-red-400 hover:underline" aria-label="Delete audit of ${escapeHtml(a.facility_name)}">Delete</button>
            </td>
        </tr>`).join('');
}

async function handleDeleteAudit(auditId) {
    if (!confirm('Delete this facility audit?')) return;
    if (AccessUAApi.online) {
        try { await AccessUAApi.deleteAudit(auditId); } catch (err) { return showToast(`Delete failed: ${err.message}`); }
    } else {
        writeLocal(LOCAL_AUDITS, readLocal(LOCAL_AUDITS).filter(a => a.id !== auditId));
    }
    if (Number($('audit-edit-id').value) === auditId) cancelAuditEdit();
    await refreshAuditsTable();
    showToast('Facility audit deleted');
}

function exportNsukkaReport() {
    const p = auditPayload();
    const r = evaluateReadiness(readPillars(), p.weights);
    const pct = k => `${Math.round(p.weights[k] * 100)}%`;
    const lines = [
        'ACCESSUA NIGERIA — NSUKKA / ENUGU READINESS SUMMARY REPORT',
        '==========================================================',
        `Date: ${new Date().toLocaleDateString('en-NG')}`,
        `Audited Facility: ${p.facility_name}`,
        `Location / LGA: ${p.lga}`,
        `Auditor: ${p.auditor_name}`,
        `Composite UA Score: ${r.score}/100 (${r.tier.label})`,
        '',
        'Dimension Breakdown (score / weight):',
        `- Physical Accessibility: ${p.physical}% / ${pct('physical')}`,
        `- Assistive Technology: ${p.assistive_tech}% / ${pct('assistive_tech')}`,
        `- Connectivity & Power Backup: ${p.connectivity}% / ${pct('connectivity')}`,
        `- Staff Training & Policy: ${p.staff_policy}% / ${pct('staff_policy')}`,
        '',
        `Priority Recommendation: ${r.recommendation}`
    ];
    if (r.plan.length) {
        lines.push('', 'Action Plan (weakest pillar first):');
        r.plan.forEach(pl => {
            lines.push(`* ${pl.name} — ${p[pl.key]}%`);
            pl.actions.forEach(a => lines.push(`    - ${a}`));
        });
    }
    if (p.field_notes) lines.push('', `Field Notes: ${p.field_notes}`);
    const slug = p.facility_name.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
    triggerBlobDownload(lines.join('\n') + '\n', `Nsukka_UA_Report_${slug || 'facility'}.txt`, 'text/plain;charset=utf-8;');
    showToast('Readiness report exported');
}

function exportAllAudits(format) {
    if (AccessUAApi.online) {
        window.location.href = `${AccessUAApi.baseUrl}/audits/export/${format}`;
        return;
    }
    const audits = readLocal(LOCAL_AUDITS);
    if (!audits.length) return showToast('No local audits to export.');
    if (format === 'json') {
        triggerBlobDownload(JSON.stringify({ audits }, null, 2), 'Nsukka_Facility_Audits_Log.json', 'application/json');
        return;
    }
    const cols = ['id', 'created_at', 'facility_name', 'lga', 'auditor_name', 'physical', 'assistive_tech', 'connectivity', 'staff_policy', 'composite_score', 'tier_level', 'readiness_tier', 'field_notes'];
    const csvCell = v => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const csv = [cols.join(','), ...audits.map(a => cols.map(c => csvCell(a[c])).join(','))].join('\n');
    triggerBlobDownload(csv, 'Nsukka_Facility_Audits_Log.csv', 'text/csv;charset=utf-8;');
}

// =========================================================================
// 8. UTILITIES & INITIALISATION
// =========================================================================
function renderAllCharts() {
    renderCharts();
    refreshDisaggregation();
    if (state.charts.radar) { state.charts.radar.destroy(); state.charts.radar = null; }
    renderRadar(readPillars());
}

function formatP(p) {
    return p < 0.001 ? '<0.001' : p.toFixed(3);
}

function pText(p) {
    return p < 0.001 ? 'p < 0.001' : `p = ${p.toFixed(3)}`;
}

function nowStamp() {
    return new Date().toISOString().slice(0, 19).replace('T', ' ');
}

function debounce(fn, ms) {
    let t = null;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

function triggerBlobDownload(content, filename, mimeType) {
    const url = URL.createObjectURL(new Blob([content], { type: mimeType }));
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function escapeHtml(str) {
    return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function showToast(message) {
    const toast = document.createElement('div');
    toast.className = 'pointer-events-auto bg-slate-900 dark:bg-slate-800 text-white text-xs font-semibold px-4 py-3 rounded-xl shadow-lg border border-slate-700 transition-opacity duration-300';
    toast.textContent = message;
    $('toast-container').appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        setTimeout(() => toast.remove(), 300);
    }, 3200);
}

window.addEventListener('DOMContentLoaded', async () => {
    loadPrefs();
    await AccessUAApi.checkHealth();
    const overview = await AccessUAApi.getOverview(state.identifier);
    updateApiBadge(AccessUAApi.online);
    if (!AccessUAApi.online) $('note-status').textContent = 'Saved in this browser (offline)';
    applyOverview(overview);
    renderCatalog();
    await initPresets();
    runParity();
    await Promise.all([refreshNotesList(), refreshAuditsTable()]);
});
