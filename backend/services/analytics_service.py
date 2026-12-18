"""Analytics aggregation, CSV microdata ingestion, and parity metrics."""

import csv
import io
import math
from pathlib import Path
from typing import Any, Dict, List

from backend.database import get_connection
from backend.seed import BASELINE_DOMAINS, BASELINE_KPIS, BASELINE_REGIONS, DATASET_CATALOG

REQUIRED_CSV_COLUMNS = [
    "respondent_id",
    "dataset_source",
    "year",
    "geopolitical_zone",
    "state",
    "lga_type_urban_rural_semi",
    "age",
    "sex",
    "wealth_quintile",
    "wgss_seeing",
    "wgss_hearing",
    "wgss_mobility",
    "wgss_cognition",
    "wgss_communicating",
    "wgss_selfcare",
    "wgss_any_difficulty",
    "mobile_ownership",
    "internet_use_12m",
    "computer_or_at_access",
]

DOMAIN_COLUMNS = [
    ("Seeing", "wgss_seeing"),
    ("Hearing", "wgss_hearing"),
    ("Mobility", "wgss_mobility"),
    ("Cognition", "wgss_cognition"),
    ("Communicating", "wgss_communicating"),
    ("Self-care", "wgss_selfcare"),
]

CANONICAL_ZONES = [
    ("South-West", "South-West"),
    ("South-East", "South-East (Enugu/Nsukka)"),
    ("North-Central", "North-Central"),
    ("South-South", "South-South"),
    ("North-West", "North-West"),
    ("North-East", "North-East"),
]


def _normalize_zone(raw_zone: str) -> str:
    z = raw_zone.strip().lower().replace("_", "-")
    for key, _ in CANONICAL_ZONES:
        if key.lower() in z:
            return key
    return raw_zone.strip()


def _normalize_lga_type(raw_setting: str) -> str:
    s = raw_setting.strip().lower()
    if "semi" in s:
        return "Semi-Urban"
    if "urban" in s:
        return "Urban"
    return "Rural"


def get_data_status() -> Dict[str, Any]:
    with get_connection() as conn:
        mode_row = conn.execute("SELECT value FROM app_state WHERE key = 'data_mode'").fetchone()
        cnt_row = conn.execute("SELECT COUNT(*) AS cnt FROM microdata_records").fetchone()
        mode = mode_row["value"] if mode_row else "baseline"
        count = cnt_row["cnt"] if cnt_row else 0
        if mode == "custom" and count == 0:
            mode = "baseline"
        return {
            "mode": mode,
            "record_count": count,
            "label": (
                f"Active Uploaded Microdata ({count} respondents)"
                if mode == "custom"
                else BASELINE_KPIS["mode_label"]
            ),
        }


def get_overview_analytics() -> Dict[str, Any]:
    status = get_data_status()
    if status["mode"] == "baseline":
        return {
            "status": status,
            "kpis": BASELINE_KPIS,
            "domains": BASELINE_DOMAINS,
            "regions": BASELINE_REGIONS,
        }

    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM microdata_records").fetchall()]

    n_total = len(rows)
    adults = [r for r in rows if r["age"] >= 15]
    adult_pwd = [r for r in adults if r["wgss_any_difficulty"] == 1]
    prevalence_pct = round((len(adult_pwd) / len(adults) * 100.0), 1) if adults else 0.0

    # Rural + Semi-Urban internet gap (PWD vs Non-PWD)
    rural_rows = [r for r in rows if r["lga_type"] in ("Rural", "Semi-Urban")]
    if not rural_rows:
        rural_rows = rows
    r_pwd = [r for r in rural_rows if r["wgss_any_difficulty"] == 1]
    r_non = [r for r in rural_rows if r["wgss_any_difficulty"] == 0]
    pwd_net = (sum(r["internet_use_12m"] for r in r_pwd) / len(r_pwd) * 100.0) if r_pwd else 0.0
    non_net = (sum(r["internet_use_12m"] for r in r_non) / len(r_non) * 100.0) if r_non else 0.0
    digital_gap_pp = round(pwd_net - non_net, 1)

    # Domain breakdown across all, urban, rural (Rural + Semi-Urban)
    settings_map = {
        "all": rows,
        "urban": [r for r in rows if r["lga_type"] == "Urban"],
        "rural": [r for r in rows if r["lga_type"] in ("Rural", "Semi-Urban")],
    }
    computed_settings: Dict[str, Dict[str, List[float]]] = {}
    for s_key, subset in settings_map.items():
        mob_list, net_list, comp_list = [], [], []
        for _, col in DOMAIN_COLUMNS:
            # Respondents with difficulty in that domain (WG-SS >= 2)
            dom_rows = [r for r in subset if r[col] >= 2]
            if dom_rows:
                mob_list.append(round(sum(r["mobile_ownership"] for r in dom_rows) / len(dom_rows) * 100.0, 1))
                net_list.append(round(sum(r["internet_use_12m"] for r in dom_rows) / len(dom_rows) * 100.0, 1))
                comp_list.append(round(sum(r["computer_or_at_access"] for r in dom_rows) / len(dom_rows) * 100.0, 1))
            else:
                mob_list.append(0.0)
                net_list.append(0.0)
                comp_list.append(0.0)
        computed_settings[s_key] = {
            "mobile": mob_list,
            "internet": net_list,
            "computer": comp_list,
        }

    # Regional UA index & Assistive Tech Unmet Need (%)
    ua_scores: List[float] = []
    at_gaps: List[float] = []
    zone_labels: List[str] = []

    for z_code, z_display in CANONICAL_ZONES:
        zone_labels.append(z_display)
        z_rows = [r for r in rows if r["geopolitical_zone"] == z_code]
        if z_rows:
            mob_rate = sum(r["mobile_ownership"] for r in z_rows) / len(z_rows) * 100.0
            net_rate = sum(r["internet_use_12m"] for r in z_rows) / len(z_rows) * 100.0
            comp_rate = sum(r["computer_or_at_access"] for r in z_rows) / len(z_rows) * 100.0
            # Weighted composite UA index: 35% mobile + 40% internet + 25% computer/AT
            ua_val = round(0.35 * mob_rate + 0.40 * net_rate + 0.25 * comp_rate, 1)
            z_pwd = [r for r in z_rows if r["wgss_any_difficulty"] == 1]
            target = z_pwd if z_pwd else z_rows
            at_access = sum(r["computer_or_at_access"] for r in target) / len(target) * 100.0
            at_unmet = round(100.0 - at_access, 1)
        else:
            ua_val = 0.0
            at_unmet = 100.0
        ua_scores.append(ua_val)
        at_gaps.append(at_unmet)

    se_index = ua_scores[1] if len(ua_scores) > 1 else 0.0
    ranked = sorted(ua_scores, reverse=True)
    se_rank = ranked.index(se_index) + 1 if se_index in ranked else 1

    kpis = {
        "mode": "custom",
        "mode_label": status["label"],
        "sample_size": n_total,
        "pwd_population_display": f"n = {len(adult_pwd)}/{n_total}",
        "pwd_population_sub": "PWD respondents in active uploaded microdata",
        "adult_prevalence_pct": prevalence_pct,
        "adult_prevalence_sub": f"Observed WG-SS difficulty rate ({len(adults)} adults)",
        "digital_gap_pp": digital_gap_pp,
        "digital_gap_sub": "Rural/Semi-urban internet gap (PWD vs non-PWD)",
        "southeast_ua_index": se_index,
        "southeast_ua_sub": f"Rank #{se_rank} of 6 zones in uploaded dataset",
    }

    return {
        "status": status,
        "kpis": kpis,
        "domains": {
            "labels": [d[0] for d in DOMAIN_COLUMNS],
            "settings": computed_settings,
        },
        "regions": {
            "zones": zone_labels,
            "highlight_index": 1,
            "ua_score": {
                "label": "Universal Access Readiness Index (0-100)",
                "data": ua_scores,
            },
            "at_gap": {
                "label": "Assistive Technology Unmet Need (%)",
                "data": at_gaps,
            },
        },
    }


def ingest_microdata_csv(csv_text: str) -> Dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or missing headers.")

    clean_fields = [f.strip() for f in reader.fieldnames]
    missing = [col for col in REQUIRED_CSV_COLUMNS if col not in clean_fields]
    if missing:
        raise ValueError(f"Missing required CSV columns: {', '.join(missing)}")

    parsed_rows = []
    for line_no, raw in enumerate(reader, start=2):
        row = {k.strip(): (v.strip() if v is not None else "") for k, v in raw.items() if k}
        if not any(row.values()):
            continue
        try:
            seeing = int(row["wgss_seeing"])
            hearing = int(row["wgss_hearing"])
            mobility = int(row["wgss_mobility"])
            cognition = int(row["wgss_cognition"])
            communicating = int(row["wgss_communicating"])
            selfcare = int(row["wgss_selfcare"])
            any_diff_raw = row.get("wgss_any_difficulty", "")
            any_diff = (
                int(any_diff_raw)
                if any_diff_raw != ""
                else (1 if any(d >= 2 for d in [seeing, hearing, mobility, cognition, communicating, selfcare]) else 0)
            )
            parsed_rows.append(
                (
                    row["respondent_id"] or f"ROW_{line_no}",
                    row["dataset_source"] or "Custom_CSV",
                    int(row["year"] or 2026),
                    _normalize_zone(row["geopolitical_zone"]),
                    row["state"] or "Unspecified",
                    _normalize_lga_type(row["lga_type_urban_rural_semi"]),
                    int(row["age"]),
                    (row["sex"] or "U").upper()[:1],
                    max(1, min(5, int(row["wealth_quintile"] or 3))),
                    seeing,
                    hearing,
                    mobility,
                    cognition,
                    communicating,
                    selfcare,
                    1 if any_diff >= 1 else 0,
                    1 if int(row["mobile_ownership"]) >= 1 else 0,
                    1 if int(row["internet_use_12m"]) >= 1 else 0,
                    1 if int(row["computer_or_at_access"]) >= 1 else 0,
                )
            )
        except (ValueError, KeyError) as exc:
            raise ValueError(f"Invalid numeric value on CSV row {line_no}: {exc}") from exc

    if not parsed_rows:
        raise ValueError("CSV contains headers but no valid respondent rows.")

    with get_connection() as conn:
        conn.execute("DELETE FROM microdata_records")
        conn.executemany(
            """
            INSERT INTO microdata_records (
                respondent_id, dataset_source, year, geopolitical_zone, state,
                lga_type, age, sex, wealth_quintile,
                wgss_seeing, wgss_hearing, wgss_mobility, wgss_cognition,
                wgss_communicating, wgss_selfcare, wgss_any_difficulty,
                mobile_ownership, internet_use_12m, computer_or_at_access
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            parsed_rows,
        )
        conn.execute(
            "INSERT INTO app_state (key, value) VALUES ('data_mode', 'custom') "
            "ON CONFLICT(key) DO UPDATE SET value = 'custom'"
        )

    return get_overview_analytics()


def load_bundled_sample_microdata() -> Dict[str, Any]:
    sample_path = Path(__file__).resolve().parent.parent.parent / "data" / "sample_microdata.csv"
    if not sample_path.exists():
        raise FileNotFoundError("Bundled sample_microdata.csv not found.")
    return ingest_microdata_csv(sample_path.read_text(encoding="utf-8"))


def reset_to_baseline() -> Dict[str, Any]:
    with get_connection() as conn:
        conn.execute("DELETE FROM microdata_records")
        conn.execute(
            "INSERT INTO app_state (key, value) VALUES ('data_mode', 'baseline') "
            "ON CONFLICT(key) DO UPDATE SET value = 'baseline'"
        )
    return get_overview_analytics()


def generate_csv_template() -> str:
    sample_rows = [
        ["NG_001", "DHS_2025_26", "2026", "South-East", "Enugu", "Semi-Urban", "24", "F", "3", "3", "1", "1", "1", "1", "1", "1", "1", "1", "0"],
        ["NG_002", "NLSS_NBS", "2024", "South-East", "Enugu", "Rural", "47", "M", "2", "1", "1", "3", "1", "1", "1", "1", "1", "0", "0"],
        ["NG_003", "WB_DDH", "2025", "South-West", "Lagos", "Urban", "31", "F", "4", "1", "1", "1", "1", "1", "1", "0", "1", "1", "1"],
    ]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(REQUIRED_CSV_COLUMNS)
    writer.writerows(sample_rows)
    return buf.getvalue()


def get_dataset_catalog() -> List[Dict[str, Any]]:
    return DATASET_CATALOG


def compute_parity_metrics(non_pwd_rate: float, pwd_rate: float) -> Dict[str, Any]:
    abs_gap = round(pwd_rate - non_pwd_rate, 2)
    dpi = round(pwd_rate / non_pwd_rate, 3) if non_pwd_rate > 0 else 0.0

    # Compute Odds Ratio if rates are strictly within (0, 100)
    odds_ratio = None
    if 0 < non_pwd_rate < 100 and 0 < pwd_rate < 100:
        p1 = pwd_rate / 100.0
        p0 = non_pwd_rate / 100.0
        or_val = (p1 / (1.0 - p1)) / (p0 / (1.0 - p0))
        if math.isfinite(or_val):
            odds_ratio = round(or_val, 3)

    if dpi >= 0.95:
        interp = "Near-parity or full Universal Access parity between PWD and non-PWD populations."
    elif dpi >= 0.70:
        interp = "Moderate disability inclusion gap; targeted assistive tech and affordability subsidies advised."
    else:
        interp = "Severe structural digital divide; urgent USPF & National Disability Act intervention indicated."

    return {
        "non_pwd_rate": non_pwd_rate,
        "pwd_rate": pwd_rate,
        "absolute_gap_pp": abs_gap,
        "parity_index_dpi": dpi,
        "relative_odds_ratio": odds_ratio,
        "interpretation": interp,
    }
