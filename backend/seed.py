"""Baseline benchmark datasets, catalog metadata, and Nsukka facility presets."""

from backend.database import get_connection

BASELINE_KPIS = {
    "mode": "baseline",
    "mode_label": "Indicative Macro-Benchmarks (DHS / WB DDH / NBS NLSS)",
    "sample_size": 0,
    "pwd_population_display": "~30.0M",
    "pwd_population_sub": "National est. across all age groups (WHO / WB)",
    "adult_prevalence_pct": 11.4,
    "adult_prevalence_sub": "Any functional difficulty (WG-SS, 15+ yrs)",
    "digital_gap_pp": -26.8,
    "digital_gap_sub": "Internet access gap (PWD vs non-PWD rural)",
    "southeast_ua_index": 44.2,
    "southeast_ua_sub": "2nd highest zone, trails SW by 10.6 pts",
}

BASELINE_DOMAINS = {
    "labels": ["Seeing", "Hearing", "Mobility", "Cognition", "Communicating", "Self-care"],
    "settings": {
        "all": {
            "mobile": [64.0, 59.0, 61.0, 47.0, 36.0, 31.0],
            "internet": [29.0, 25.0, 27.0, 18.0, 12.0, 10.0],
            "computer": [14.0, 11.0, 13.0, 8.0, 5.0, 4.0],
        },
        "urban": {
            "mobile": [78.0, 73.0, 75.0, 60.0, 48.0, 42.0],
            "internet": [44.0, 38.0, 41.0, 29.0, 20.0, 16.0],
            "computer": [24.0, 19.0, 22.0, 14.0, 9.0, 7.0],
        },
        "rural": {
            "mobile": [52.0, 48.0, 50.0, 36.0, 26.0, 22.0],
            "internet": [16.0, 13.0, 15.0, 9.0, 5.0, 4.0],
            "computer": [6.0, 5.0, 6.0, 3.0, 2.0, 1.5],
        },
    },
}

BASELINE_REGIONS = {
    "zones": [
        "South-West",
        "South-East (Enugu/Nsukka)",
        "North-Central",
        "South-South",
        "North-West",
        "North-East",
    ],
    "highlight_index": 1,
    "ua_score": {
        "label": "Universal Access Readiness Index (0-100)",
        "data": [54.8, 44.2, 41.6, 42.9, 28.4, 25.1],
    },
    "at_gap": {
        "label": "Assistive Technology Unmet Need (%)",
        "data": [62.1, 71.4, 74.8, 73.2, 85.6, 88.3],
    },
}

DATASET_CATALOG = [
    {
        "source": "World Bank Disability Data Hub",
        "access_format": "Open CSV / API",
        "badge_color": "emerald",
        "variables": ["wgss_any", "mobile_own", "internet_use", "wealth_quintile"],
        "use_case": "Cross-country & macro benchmarking",
        "url": "https://disabilitydatahub.worldbank.org/",
    },
    {
        "source": "Nigeria Interim DHS (2025-26) / DHS",
        "access_format": "Free Reg. (.dta/.sav)",
        "badge_color": "blue",
        "variables": ["hd_seeing", "hd_hearing", "hv243a (mobile)", "v171a (internet)"],
        "use_case": "Microdata regression & regional mapping",
        "url": "https://dhsprogram.com/data/",
    },
    {
        "source": "NBS Living Standards Survey (NLSS)",
        "access_format": "NADA Microdata",
        "badge_color": "amber",
        "variables": ["state_code (14=Enugu)", "sector (urban/rural)", "ict_spend"],
        "use_case": "Household affordability & Enugu LGA analysis",
        "url": "https://microdata.nigerianstat.gov.ng/",
    },
    {
        "source": "Washington Group on Disability Statistics",
        "access_format": "Methodology / Syntax",
        "badge_color": "indigo",
        "variables": ["WG-SS 6 domains", "DISABILITY1-4 cut-offs", "SPSS/Stata/SAS/R syntax"],
        "use_case": "Standard disability identifiers & recode syntax",
        "url": "https://www.washingtongroup-disability.com/",
    },
]

DEFAULT_PRESETS = [
    (
        "unn_library",
        "UNN Nnamdi Azikiwe Library (Main Campus)",
        "Nsukka LGA, Enugu",
        "Higher Education",
        68,
        42,
        55,
        48,
    ),
    (
        "public_school",
        "Nsukka Public Secondary School",
        "Nsukka LGA, Enugu",
        "Secondary Education",
        28,
        12,
        22,
        30,
    ),
    (
        "community_hub",
        "Community ICT / Youth Center (Nsukka Town)",
        "Nsukka LGA, Enugu",
        "Community ICT Hub",
        52,
        35,
        64,
        45,
    ),
    (
        "lga_rural",
        "Outlying Rural LGA Health/Civic Post",
        "Nsukka / Igbo-Eze Outskirts",
        "Rural Civic Facility",
        22,
        8,
        18,
        25,
    ),
]

DEFAULT_NOTES = [
    (
        "Oaxaca-Blinder Decomposition Specification",
        "Stata/R Syntax",
        "Model 1: Logit internet_use_12m i.wgss_any_difficulty i.wealth_quintile i.lga_type age i.sex || geopolitical_zone:. Test explained endowment effect (wealth/urbanity) vs unexplained structural disability barrier.",
    ),
    (
        "Nsukka Semi-Urban Paradox Observation",
        "Fieldwork",
        "Main UNN campus provides physical ramps at Nnamdi Azikiwe Library, yet licensed screen-reader workstations and backup solar power during peak exam hours remain key bottlenecks.",
    ),
]


def seed_defaults() -> None:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM facility_presets").fetchone()
        if row["cnt"] == 0:
            conn.executemany(
                """
                INSERT INTO facility_presets
                (preset_key, name, lga, category, physical, assistive_tech, connectivity, staff_policy)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                DEFAULT_PRESETS,
            )

        state_row = conn.execute("SELECT value FROM app_state WHERE key = 'data_mode'").fetchone()
        if not state_row:
            conn.execute("INSERT INTO app_state (key, value) VALUES ('data_mode', 'baseline')")

        notes_row = conn.execute("SELECT COUNT(*) AS cnt FROM research_notes").fetchone()
        if notes_row["cnt"] == 0:
            conn.executemany(
                "INSERT INTO research_notes (title, category, content) VALUES (?, ?, ?)",
                DEFAULT_NOTES,
            )

        audits_row = conn.execute("SELECT COUNT(*) AS cnt FROM facility_audits").fetchone()
        if audits_row["cnt"] == 0:
            conn.execute(
                """
                INSERT INTO facility_audits (
                    preset_key, facility_name, lga, auditor_name,
                    physical, assistive_tech, connectivity, staff_policy,
                    composite_score, readiness_tier, priority_recommendation, field_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "unn_library",
                    "UNN Nnamdi Azikiwe Library (Main Campus)",
                    "Nsukka LGA, Enugu",
                    "Baseline Campus Audit",
                    68,
                    42,
                    55,
                    48,
                    53,
                    "Moderate Readiness — Targeted Upgrades Needed",
                    "Lowest pillar is Assistive Technology (screen readers, Braille, captions) (42%). Prioritizing this dimension yields the fastest Universal Access gain for Nsukka users.",
                    "Baseline reference audit for main university library digital commons.",
                ),
            )
