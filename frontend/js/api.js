/**
 * AccessUA Nigeria REST API Client
 * Connects to the FastAPI backend (/api) with graceful offline fallback (v3).
 */
const API_BASE = (() => {
    if (window.location.protocol === 'file:') {
        return 'http://127.0.0.1:8000/api';
    }
    if (window.location.port && window.location.port !== '8000') {
        return `${window.location.protocol}//${window.location.hostname}:8000/api`;
    }
    return '/api';
})();

const FALLBACK_OVERVIEW = {
    status: {
        mode: 'baseline',
        record_count: 0,
        label: 'Indicative Macro-Benchmarks (DHS / WB DDH / NBS NLSS)',
        identifier: 'd3'
    },
    kpis: {
        mode: 'baseline',
        pwd_population_display: '~30.0M',
        pwd_population_sub: 'National est. across all age groups (WHO / WB)',
        adult_prevalence_pct: 11.4,
        adult_prevalence_sub: 'Any functional difficulty (WG-SS, 15+ yrs)',
        digital_gap_pp: -26.8,
        digital_gap_sub: 'Internet access gap (PWD vs non-PWD rural)',
        southeast_ua_index: 44.2,
        southeast_ua_sub: '2nd highest zone, trails SW by 10.6 pts'
    },
    domains: {
        labels: ['Seeing', 'Hearing', 'Mobility', 'Cognition', 'Communicating', 'Self-care'],
        settings: {
            all: {
                mobile: [64, 59, 61, 47, 36, 31],
                internet: [29, 25, 27, 18, 12, 10],
                computer: [14, 11, 13, 8, 5, 4]
            },
            urban: {
                mobile: [78, 73, 75, 60, 48, 42],
                internet: [44, 38, 41, 29, 20, 16],
                computer: [24, 19, 22, 14, 9, 7]
            },
            rural: {
                mobile: [52, 48, 50, 36, 26, 22],
                internet: [16, 13, 15, 9, 5, 4],
                computer: [6, 5, 6, 3, 2, 1.5]
            }
        }
    },
    regions: {
        zones: ['South-West', 'South-East (Enugu/Nsukka)', 'North-Central', 'South-South', 'North-West', 'North-East'],
        highlight_index: 1,
        ua_score: {
            label: 'Universal Access Readiness Index (0-100)',
            data: [54.8, 44.2, 41.6, 42.9, 28.4, 25.1]
        },
        at_gap: {
            label: 'Assistive Technology Unmet Need (%)',
            data: [62.1, 71.4, 74.8, 73.2, 85.6, 88.3]
        }
    }
};

const FALLBACK_PRESETS = [
    { preset_key: 'unn_library', name: 'UNN Nnamdi Azikiwe Library (Main Campus)', lga: 'Nsukka LGA, Enugu', physical: 68, assistive_tech: 42, connectivity: 55, staff_policy: 48 },
    { preset_key: 'public_school', name: 'Nsukka Public Secondary School', lga: 'Nsukka LGA, Enugu', physical: 28, assistive_tech: 12, connectivity: 22, staff_policy: 30 },
    { preset_key: 'community_hub', name: 'Community ICT / Youth Center (Nsukka Town)', lga: 'Nsukka LGA, Enugu', physical: 52, assistive_tech: 35, connectivity: 64, staff_policy: 45 },
    { preset_key: 'lga_rural', name: 'Outlying Rural LGA Health/Civic Post', lga: 'Nsukka / Igbo-Eze Outskirts', physical: 22, assistive_tech: 8, connectivity: 18, staff_policy: 25 }
];

const FALLBACK_CATALOG = [
    { source: 'World Bank Disability Data Hub', access_format: 'Open CSV / API', badge_color: 'emerald', variables: ['wgss_any', 'mobile_own', 'internet_use', 'wealth_quintile'], use_case: 'Cross-country & macro benchmarking', url: 'https://disabilitydatahub.worldbank.org/' },
    { source: 'Nigeria Interim DHS (2025-26) / DHS', access_format: 'Free Reg. (.dta/.sav)', badge_color: 'blue', variables: ['hd_seeing', 'hd_hearing', 'hv243a (mobile)', 'v171a (internet)'], use_case: 'Microdata regression & regional mapping', url: 'https://dhsprogram.com/data/' },
    { source: 'NBS Living Standards Survey (NLSS)', access_format: 'NADA Microdata', badge_color: 'amber', variables: ['state_code (14=Enugu)', 'sector (urban/rural)', 'ict_spend'], use_case: 'Household affordability & Enugu LGA analysis', url: 'https://microdata.nigerianstat.gov.ng/' },
    { source: 'Washington Group on Disability Statistics', access_format: 'Methodology / Syntax', badge_color: 'indigo', variables: ['WG-SS 6 domains', 'DISABILITY1-4 cut-offs', 'SPSS/Stata/SAS/R syntax'], use_case: 'Standard disability identifiers & recode syntax', url: 'https://www.washingtongroup-disability.com/' }
];

const AccessUAApi = {
    online: false,
    baseUrl: API_BASE,

    async request(path, options = {}) {
        const isForm = options.body instanceof FormData;
        const res = await fetch(`${API_BASE}${path}`, {
            ...options,
            headers: isForm ? undefined : { 'Content-Type': 'application/json', ...(options.headers || {}) }
        });
        if (!res.ok) {
            let errMsg = `HTTP ${res.status}`;
            try {
                const payload = await res.json();
                if (typeof payload.detail === 'string') errMsg = payload.detail;
                else if (Array.isArray(payload.detail)) errMsg = payload.detail.map(d => d.msg).join('; ');
                else if (payload.message) errMsg = payload.message;
            } catch (_) {}
            throw new Error(errMsg);
        }
        const contentType = res.headers.get('content-type') || '';
        return contentType.includes('application/json') ? res.json() : res.text();
    },

    qs(params) {
        const q = new URLSearchParams();
        Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== '') q.set(k, v); });
        const str = q.toString();
        return str ? `?${str}` : '';
    },

    async checkHealth() {
        try {
            const data = await this.request('/health');
            this.online = !!data && data.status === 'ok';
            return data;
        } catch (_) {
            this.online = false;
            return null;
        }
    },

    async getOverview(identifier) {
        try {
            const data = await this.request(`/analytics/overview${this.qs({ identifier })}`);
            this.online = true;
            return data;
        } catch (_) {
            this.online = false;
            return FALLBACK_OVERVIEW;
        }
    },

    getDisaggregation(identifier, indicator, groupBy) {
        return this.request(`/analytics/disaggregation${this.qs({ identifier, indicator, group_by: groupBy })}`);
    },

    async getCatalog() {
        try {
            const res = await this.request('/datasets/catalog');
            return res.datasets || FALLBACK_CATALOG;
        } catch (_) {
            return FALLBACK_CATALOG;
        }
    },

    uploadMicrodataCsv(file, identifier) {
        const form = new FormData();
        form.append('file', file);
        return this.request(`/datasets/upload${this.qs({ identifier })}`, { method: 'POST', body: form });
    },

    loadSampleMicrodata(identifier) {
        return this.request(`/datasets/load-sample${this.qs({ identifier })}`, { method: 'POST' });
    },

    resetDatasets(identifier) {
        return this.request(`/datasets/reset${this.qs({ identifier })}`, { method: 'POST' });
    },

    calculateParity(payload) {
        return this.request('/analytics/parity', { method: 'POST', body: JSON.stringify(payload) });
    },

    async getPresets() {
        try {
            const res = await this.request('/presets');
            return res.presets || FALLBACK_PRESETS;
        } catch (_) {
            return FALLBACK_PRESETS;
        }
    },

    async listNotes(q, category) {
        const res = await this.request(`/notes${this.qs({ q, category })}`);
        return res.notes || [];
    },

    async createNote(payload) {
        return (await this.request('/notes', { method: 'POST', body: JSON.stringify(payload) })).note;
    },

    async updateNote(noteId, payload) {
        return (await this.request(`/notes/${noteId}`, { method: 'PUT', body: JSON.stringify(payload) })).note;
    },

    deleteNote(noteId) {
        return this.request(`/notes/${noteId}`, { method: 'DELETE' });
    },

    async listAudits(q, tier) {
        const res = await this.request(`/audits${this.qs({ q, tier })}`);
        return res.audits || [];
    },

    getAuditSummary() {
        return this.request('/audits/summary');
    },

    async createAudit(payload) {
        return (await this.request('/audits', { method: 'POST', body: JSON.stringify(payload) })).audit;
    },

    async updateAudit(auditId, payload) {
        return (await this.request(`/audits/${auditId}`, { method: 'PUT', body: JSON.stringify(payload) })).audit;
    },

    deleteAudit(auditId) {
        return this.request(`/audits/${auditId}`, { method: 'DELETE' });
    }
};
