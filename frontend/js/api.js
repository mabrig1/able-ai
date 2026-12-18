/**
 * AccessUA Nigeria REST API Client
 * Connects automatically to the FastAPI backend (/api) with graceful offline fallback.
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
        label: 'Indicative Macro-Benchmarks (DHS / WB DDH / NBS NLSS)'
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

const AccessUAApi = {
    online: false,
    baseUrl: API_BASE,

    async request(path, options = {}) {
        const res = await fetch(`${API_BASE}${path}`, {
            headers: options.body instanceof FormData
                ? undefined
                : { 'Content-Type': 'application/json', ...(options.headers || {}) },
            ...options
        });
        if (!res.ok) {
            let errMsg = `HTTP ${res.status}`;
            try {
                const payload = await res.json();
                errMsg = payload.detail || payload.message || errMsg;
            } catch (_) {}
            throw new Error(errMsg);
        }
        const contentType = res.headers.get('content-type') || '';
        if (contentType.includes('application/json')) {
            return await res.json();
        }
        return await res.text();
    },

    async checkHealth() {
        try {
            const data = await this.request('/health');
            this.online = data && data.status === 'ok';
            return data;
        } catch (_) {
            this.online = false;
            return null;
        }
    },

    async getOverview() {
        try {
            const data = await this.request('/analytics/overview');
            this.online = true;
            return data;
        } catch (_) {
            this.online = false;
            return FALLBACK_OVERVIEW;
        }
    },

    async uploadMicrodataCsv(file) {
        const form = new FormData();
        form.append('file', file);
        return await this.request('/datasets/upload', { method: 'POST', body: form });
    },

    async loadSampleMicrodata() {
        return await this.request('/datasets/load-sample', { method: 'POST' });
    },

    async resetDatasets() {
        return await this.request('/datasets/reset', { method: 'POST' });
    },

    async calculateParity(nonPwdRate, pwdRate) {
        return await this.request('/analytics/parity', {
            method: 'POST',
            body: JSON.stringify({ non_pwd_rate: nonPwdRate, pwd_rate: pwdRate })
        });
    },

    async getPresets() {
        try {
            const res = await this.request('/presets');
            return res.presets || FALLBACK_PRESETS;
        } catch (_) {
            return FALLBACK_PRESETS;
        }
    },

    async listNotes() {
        const res = await this.request('/notes');
        return res.notes || [];
    },

    async createNote(payload) {
        const res = await this.request('/notes', {
            method: 'POST',
            body: JSON.stringify(payload)
        });
        return res.note;
    },

    async deleteNote(noteId) {
        return await this.request(`/notes/${noteId}`, { method: 'DELETE' });
    },

    async listAudits() {
        const res = await this.request('/audits');
        return res.audits || [];
    },

    async createAudit(payload) {
        const res = await this.request('/audits', {
            method: 'POST',
            body: JSON.stringify(payload)
        });
        return res.audit;
    },

    async deleteAudit(auditId) {
        return await this.request(`/audits/${auditId}`, { method: 'DELETE' });
    }
};
