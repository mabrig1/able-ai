"""Microdata ingestion, Washington Group disability classification and aggregation."""

import csv
import io
from typing import Any, Dict, List, Optional, Tuple

from backend.config import SAMPLE_CSV_PATH
from backend.database import get_connection
from backend.seed import BASELINE_DOMAINS, BASELINE_KPIS, BASELINE_REGIONS, DATASET_CATALOG
from backend.services.stats import rate, two_by_two, wilson_ci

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
# wgss_any_difficulty may be left blank; it is then derived from the domains.
OPTIONAL_VALUE_COLUMNS = {"wgss_any_difficulty", "respondent_id", "dataset_source", "year", "state"}

DOMAIN_COLUMNS = [
    ("Seeing", "wgss_seeing"),
    ("Hearing", "wgss_hearing"),
    ("Mobility", "wgss_mobility"),
    ("Cognition", "wgss_cognition"),
    ("Communicating", "wgss_communicating"),
    ("Self-care", "wgss_selfcare"),
]
DOMAIN_KEYS = [col for _, col in DOMAIN_COLUMNS]

INDICATORS = {
    "mobile": ("mobile_ownership", "Mobile phone ownership"),
    "internet": ("internet_use_12m", "Internet use (last 12 months)"),
    "computer": ("computer_or_at_access", "Computer / assistive technology access"),
}

CANONICAL_ZONES = [
    ("South-West", "South-West"),
    ("South-East", "South-East (Enugu/Nsukka)"),
    ("North-Central", "North-Central"),
    ("South-South", "South-South"),
    ("North-West", "North-West"),
    ("North-East", "North-East"),
]

# Washington Group Short Set disability identifiers. Codes: 1 = no difficulty,
# 2 = some difficulty, 3 = a lot of difficulty, 4 = cannot do at all.
# DISABILITY3 is the WG-recommended cut-off for international comparison.
IDENTIFIERS: Dict[str, Dict[str, Any]] = {
    "d3": {
        "label": "WG DISABILITY3 (recommended): any domain 'a lot of difficulty' or 'cannot do at all'",
        "domain_cutoff": 3,
    },
    "d1": {
        "label": "WG DISABILITY1: any domain 'some difficulty' or worse",
        "domain_cutoff": 2,
    },
    "d2": {
        "label": "WG DISABILITY2: two or more domains 'some difficulty', or any domain 'a lot' or worse",
        "domain_cutoff": 2,
    },
    "d4": {
        "label": "WG DISABILITY4: any domain 'cannot do at all'",
        "domain_cutoff": 4,
    },
    "source": {
        "label": "Source flag: the dataset's own wgss_any_difficulty column",
        "domain_cutoff": 2,
    },
}
DEFAULT_IDENTIFIER = "d3"

GROUPINGS = {
    "sex": "Sex",
    "age_group": "Age group",
    "wealth_quintile": "Wealth quintile",
    "lga_type": "Residence setting",
    "zone": "Geopolitical zone",
}
AGE_BANDS = [(0, 14, "0-14"), (15, 24, "15-24"), (25, 34, "25-34"), (35, 49, "35-49"), (50, 64, "50-64"), (65, 200, "65+")]
SMALL_SAMPLE_N = 30


# ---------------------------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------------------------
def resolve_identifier(identifier: Optional[str]) -> str:
    key = (identifier or DEFAULT_IDENTIFIER).lower()
    if key not in IDENTIFIERS:
        raise ValueError(f"Unknown disability identifier '{identifier}'. Use one of: {', '.join(IDENTIFIERS)}.")
    return key


def is_disabled(row: Dict[str, Any], identifier: str) -> bool:
    codes = [row[c] for c in DOMAIN_KEYS]
    if identifier == "d1":
        return any(c >= 2 for c in codes)
    if identifier == "d2":
        return sum(1 for c in codes if c >= 2) >= 2 or any(c >= 3 for c in codes)
    if identifier == "d3":
        return any(c >= 3 for c in codes)
    if identifier == "d4":
        return any(c == 4 for c in codes)
    return row["wgss_any_difficulty"] == 1


def list_identifiers() -> List[Dict[str, Any]]:
    return [
        {"key": k, "label": v["label"], "recommended": k == DEFAULT_IDENTIFIER}
        for k, v in IDENTIFIERS.items()
    ]


def _age_band(age: int) -> str:
    for low, high, label in AGE_BANDS:
        if low <= age <= high:
            return label
    return "Unknown"


def _group_value(row: Dict[str, Any], group_by: str) -> str:
    if group_by == "sex":
        return {"F": "Female", "M": "Male"}.get(row["sex"], "Unspecified")
    if group_by == "age_group":
        return _age_band(row["age"])
    if group_by == "wealth_quintile":
        return f"Q{row['wealth_quintile']}"
    if group_by == "lga_type":
        return row["lga_type"]
    return row["geopolitical_zone"]


def _group_order(group_by: str) -> List[str]:
    if group_by == "sex":
        return ["Female", "Male", "Unspecified"]
    if group_by == "age_group":
        return [b[2] for b in AGE_BANDS]
    if group_by == "wealth_quintile":
        return [f"Q{i}" for i in range(1, 6)]
    if group_by == "lga_type":
        return ["Urban", "Semi-Urban", "Rural"]
    return [z for z, _ in CANONICAL_ZONES]


# ---------------------------------------------------------------------------
# Normalisation of raw CSV values
# ---------------------------------------------------------------------------
def _normalize_zone(raw_zone: str) -> str:
    z = raw_zone.strip().lower().replace("_", "-").replace(" ", "-")
    for key, _ in CANONICAL_ZONES:
        if key.lower() in z:
            return key
    return raw_zone.strip()


def _normalize_lga_type(raw_setting: str) -> str:
    s = raw_setting.strip().lower()
    if "semi" in s or "peri" in s:
        return "Semi-Urban"
    if "urban" in s:
        return "Urban"
    return "Rural"


def _normalize_sex(raw: str) -> str:
    s = raw.strip().lower()
    if s in ("f", "female", "2", "woman"):
        return "F"
    if s in ("m", "male", "1", "man"):
        return "M"
    return "U"


_TRUE = {"1", "yes", "y", "true", "t"}
_FALSE = {"0", "no", "n", "false", "f"}


def _binary(raw: str, field: str) -> int:
    s = raw.strip().lower()
    if s in _TRUE:
        return 1
    if s in _FALSE:
        return 0
    raise ValueError(f"{field} must be 0/1 or yes/no (got '{raw}')")


def _wg_code(raw: str, field: str) -> int:
    try:
        code = int(float(raw))
    except ValueError as exc:
        raise ValueError(f"{field} must be a WG code 1-4 (got '{raw}')") from exc
    if code not in (1, 2, 3, 4):
        raise ValueError(f"{field} must be a WG code 1-4 (got '{raw}'); recode 7/8/9 missing values before upload")
    return code


def _parse_row(row: Dict[str, str], line_no: int) -> Tuple:
    domains = [_wg_code(row[c], c) for c in DOMAIN_KEYS]
    any_raw = row.get("wgss_any_difficulty", "")
    any_flag = _binary(any_raw, "wgss_any_difficulty") if any_raw != "" else int(any(d >= 2 for d in domains))

    try:
        age = int(float(row["age"]))
    except ValueError as exc:
        raise ValueError(f"age must be a number (got '{row['age']}')") from exc
    if not 0 <= age <= 120:
        raise ValueError(f"age {age} is outside 0-120")

    try:
        wealth = int(float(row["wealth_quintile"] or 3))
    except ValueError as exc:
        raise ValueError(f"wealth_quintile must be 1-5 (got '{row['wealth_quintile']}')") from exc
    if not 1 <= wealth <= 5:
        raise ValueError(f"wealth_quintile {wealth} is outside 1-5")

    try:
        year = int(float(row["year"] or 2026))
    except ValueError as exc:
        raise ValueError(f"year must be a number (got '{row['year']}')") from exc

    zone_raw = row["geopolitical_zone"]
    if not zone_raw:
        raise ValueError("geopolitical_zone is empty")

    return (
        row["respondent_id"] or f"ROW_{line_no}",
        row["dataset_source"] or "Custom_CSV",
        year,
        _normalize_zone(zone_raw),
        row["state"] or "Unspecified",
        _normalize_lga_type(row["lga_type_urban_rural_semi"]),
        age,
        _normalize_sex(row["sex"]),
        wealth,
        *domains,
        any_flag,
        _binary(row["mobile_ownership"], "mobile_ownership"),
        _binary(row["internet_use_12m"], "internet_use_12m"),
        _binary(row["computer_or_at_access"], "computer_or_at_access"),
    )


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
def _get_state(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def _set_state(conn, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO app_state (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def get_data_status() -> Dict[str, Any]:
    with get_connection() as conn:
        mode = _get_state(conn, "data_mode", "baseline")
        source_name = _get_state(conn, "data_source_name", "")
        count = conn.execute("SELECT COUNT(*) AS cnt FROM microdata_records").fetchone()["cnt"]
    if mode == "custom" and count == 0:
        mode = "baseline"
    label = (
        f"Active Uploaded Microdata ({count} respondents{', ' + source_name if source_name else ''})"
        if mode == "custom"
        else BASELINE_KPIS["mode_label"]
    )
    return {"mode": mode, "record_count": count, "source_name": source_name if mode == "custom" else "", "label": label}


def _load_rows() -> List[Dict[str, Any]]:
    with get_connection() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM microdata_records").fetchall()]


# ---------------------------------------------------------------------------
# Overview analytics
# ---------------------------------------------------------------------------
def get_overview_analytics(identifier: Optional[str] = None) -> Dict[str, Any]:
    ident = resolve_identifier(identifier)
    status = get_data_status()
    status["identifier"] = ident
    status["identifier_label"] = IDENTIFIERS[ident]["label"]

    if status["mode"] == "baseline":
        return {
            "status": status,
            "identifiers": list_identifiers(),
            "kpis": BASELINE_KPIS,
            "domains": BASELINE_DOMAINS,
            "regions": BASELINE_REGIONS,
        }

    rows = _load_rows()
    for r in rows:
        r["_pwd"] = is_disabled(r, ident)
    cutoff = IDENTIFIERS[ident]["domain_cutoff"]

    n_total = len(rows)
    adults = [r for r in rows if r["age"] >= 15]
    adult_pwd = [r for r in adults if r["_pwd"]]
    prevalence_pct = rate(len(adult_pwd), len(adults))
    prevalence_ci = wilson_ci(len(adult_pwd), len(adults))

    # Rural + Semi-Urban internet gap (PWD vs non-PWD)
    rural_rows = [r for r in rows if r["lga_type"] in ("Rural", "Semi-Urban")] or rows
    r_pwd = [r for r in rural_rows if r["_pwd"]]
    r_non = [r for r in rural_rows if not r["_pwd"]]
    gap_stats = two_by_two(
        sum(r["internet_use_12m"] for r in r_pwd), len(r_pwd),
        sum(r["internet_use_12m"] for r in r_non), len(r_non),
    )
    digital_gap_pp = round(gap_stats["gap_pp"], 1) if gap_stats["gap_pp"] is not None else 0.0

    settings_map = {
        "all": rows,
        "urban": [r for r in rows if r["lga_type"] == "Urban"],
        "rural": [r for r in rows if r["lga_type"] in ("Rural", "Semi-Urban")],
    }
    computed_settings: Dict[str, Dict[str, Any]] = {}
    for s_key, subset in settings_map.items():
        series: Dict[str, Any] = {"mobile": [], "internet": [], "computer": [], "n": []}
        for col in DOMAIN_KEYS:
            dom_rows = [r for r in subset if r[col] >= cutoff]
            series["n"].append(len(dom_rows))
            for ind_key, (ind_col, _) in INDICATORS.items():
                series[ind_key].append(rate(sum(r[ind_col] for r in dom_rows), len(dom_rows)))
        non = [r for r in subset if not r["_pwd"]]
        series["reference"] = {
            ind_key: rate(sum(r[ind_col] for r in non), len(non)) for ind_key, (ind_col, _) in INDICATORS.items()
        }
        series["reference_n"] = len(non)
        computed_settings[s_key] = series

    ua_scores, at_gaps, zone_labels, zone_n = [], [], [], []
    for z_code, z_display in CANONICAL_ZONES:
        zone_labels.append(z_display)
        z_rows = [r for r in rows if r["geopolitical_zone"] == z_code]
        zone_n.append(len(z_rows))
        if z_rows:
            mob = rate(sum(r["mobile_ownership"] for r in z_rows), len(z_rows))
            net = rate(sum(r["internet_use_12m"] for r in z_rows), len(z_rows))
            comp = rate(sum(r["computer_or_at_access"] for r in z_rows), len(z_rows))
            # Composite UA index: 35% mobile + 40% internet + 25% computer/AT
            ua_scores.append(round(0.35 * mob + 0.40 * net + 0.25 * comp, 1))
            target = [r for r in z_rows if r["_pwd"]] or z_rows
            at_gaps.append(round(100.0 - rate(sum(r["computer_or_at_access"] for r in target), len(target)), 1))
        else:
            ua_scores.append(0.0)
            at_gaps.append(100.0)

    se_index = ua_scores[1]
    se_rank = sorted(ua_scores, reverse=True).index(se_index) + 1

    kpis = {
        "mode": "custom",
        "mode_label": status["label"],
        "sample_size": n_total,
        "pwd_population_display": f"n = {len(adult_pwd)}/{len(adults)}",
        "pwd_population_sub": "Adult PWD respondents (15+) under the selected WG identifier",
        "adult_prevalence_pct": prevalence_pct,
        "adult_prevalence_ci": list(prevalence_ci),
        "adult_prevalence_sub": f"95% CI {prevalence_ci[0]}-{prevalence_ci[1]}% ({len(adults)} adults)",
        "digital_gap_pp": digital_gap_pp,
        "digital_gap_ci": [gap_stats["gap_ci_low"], gap_stats["gap_ci_high"]],
        "digital_gap_p": gap_stats["p_value"],
        "digital_gap_sub": (
            f"Rural/semi-urban internet gap, PWD vs non-PWD (95% CI {gap_stats['gap_ci_low']} to "
            f"{gap_stats['gap_ci_high']} pp)" if gap_stats["gap_pp"] is not None
            else "Rural/semi-urban internet gap (needs PWD and non-PWD respondents)"
        ),
        "southeast_ua_index": se_index,
        "southeast_ua_sub": f"Rank #{se_rank} of 6 zones in uploaded dataset",
    }

    return {
        "status": status,
        "identifiers": list_identifiers(),
        "kpis": kpis,
        "domains": {
            "labels": [d[0] for d in DOMAIN_COLUMNS],
            "domain_cutoff": cutoff,
            "settings": computed_settings,
        },
        "regions": {
            "zones": zone_labels,
            "highlight_index": 1,
            "n": zone_n,
            "ua_score": {"label": "Universal Access Readiness Index (0-100)", "data": ua_scores},
            "at_gap": {"label": "Assistive Technology Unmet Need (%)", "data": at_gaps},
        },
    }


def get_disaggregation(
    identifier: Optional[str] = None, indicator: str = "internet", group_by: str = "sex"
) -> Dict[str, Any]:
    """PWD vs non-PWD access for one indicator, broken down by a grouping variable."""
    ident = resolve_identifier(identifier)
    if indicator not in INDICATORS:
        raise ValueError(f"Unknown indicator '{indicator}'. Use one of: {', '.join(INDICATORS)}.")
    if group_by not in GROUPINGS:
        raise ValueError(f"Unknown grouping '{group_by}'. Use one of: {', '.join(GROUPINGS)}.")

    status = get_data_status()
    base = {
        "identifier": ident,
        "indicator": indicator,
        "indicator_label": INDICATORS[indicator][1],
        "group_by": group_by,
        "group_label": GROUPINGS[group_by],
        "small_sample_n": SMALL_SAMPLE_N,
    }
    if status["mode"] != "custom":
        return {**base, "available": False, "groups": [],
                "message": "Disaggregation needs respondent-level microdata. Upload a CSV or load the sample."}

    ind_col = INDICATORS[indicator][0]
    buckets: Dict[str, List[Dict[str, Any]]] = {}
    for r in _load_rows():
        buckets.setdefault(_group_value(r, group_by), []).append(r)

    order = _group_order(group_by)
    keys = [k for k in order if k in buckets] + sorted(k for k in buckets if k not in order)

    groups = []
    for key in keys:
        members = buckets[key]
        pwd = [r for r in members if is_disabled(r, ident)]
        non = [r for r in members if not is_disabled(r, ident)]
        pwd_yes = sum(r[ind_col] for r in pwd)
        non_yes = sum(r[ind_col] for r in non)
        test = two_by_two(pwd_yes, len(pwd), non_yes, len(non))
        pwd_rate, non_rate = rate(pwd_yes, len(pwd)), rate(non_yes, len(non))
        groups.append({
            "group": key,
            "n": len(members),
            "prevalence_pct": rate(len(pwd), len(members)),
            "pwd_n": len(pwd),
            "pwd_rate": pwd_rate,
            "pwd_ci": list(wilson_ci(pwd_yes, len(pwd))),
            "non_pwd_n": len(non),
            "non_pwd_rate": non_rate,
            "non_pwd_ci": list(wilson_ci(non_yes, len(non))),
            "gap_pp": round(pwd_rate - non_rate, 1) if pwd and non else None,
            "dpi": round(pwd_rate / non_rate, 3) if pwd and non and non_rate > 0 else None,
            "p_value": test["p_value"],
            "small_sample": len(pwd) < SMALL_SAMPLE_N,
        })
    return {**base, "available": True, "groups": groups}


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------
MAX_REPORTED_ERRORS = 25


def ingest_microdata_csv(csv_text: str, source_name: str = "", identifier: Optional[str] = None) -> Dict[str, Any]:
    """Validate and load a harmonised CSV, replacing current microdata.

    Rows with invalid values are skipped and reported; the upload fails only
    when the header is wrong or no valid rows remain.
    """
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or missing headers.")

    clean_fields = [f.strip().lower() for f in reader.fieldnames]
    missing = [col for col in REQUIRED_CSV_COLUMNS if col not in clean_fields]
    if missing:
        raise ValueError(f"Missing required CSV columns: {', '.join(missing)}")

    parsed_rows, errors = [], []
    rows_read = 0
    for line_no, raw in enumerate(reader, start=2):
        row = {k.strip().lower(): (v.strip() if isinstance(v, str) else "") for k, v in raw.items() if k}
        if not any(row.values()):
            continue
        rows_read += 1
        try:
            empty = [c for c in REQUIRED_CSV_COLUMNS if c not in OPTIONAL_VALUE_COLUMNS and row.get(c, "") == ""]
            if empty:
                raise ValueError(f"empty required value(s): {', '.join(empty)}")
            parsed_rows.append(_parse_row(row, line_no))
        except (ValueError, KeyError) as exc:
            if len(errors) < MAX_REPORTED_ERRORS:
                errors.append({"row": line_no, "error": str(exc)})

    skipped = rows_read - len(parsed_rows)
    if not parsed_rows:
        detail = f" First error (row {errors[0]['row']}): {errors[0]['error']}" if errors else ""
        raise ValueError(f"CSV contains no valid respondent rows.{detail}")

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
        _set_state(conn, "data_mode", "custom")
        _set_state(conn, "data_source_name", source_name[:120])

    unknown_zones = sorted({r[3] for r in parsed_rows} - {z for z, _ in CANONICAL_ZONES})
    overview = get_overview_analytics(identifier)
    overview["validation"] = {
        "rows_read": rows_read,
        "rows_ingested": len(parsed_rows),
        "rows_skipped": skipped,
        "errors": errors,
        "errors_truncated": skipped > len(errors),
        "unrecognised_zones": unknown_zones,
    }
    return overview


def load_bundled_sample_microdata(identifier: Optional[str] = None) -> Dict[str, Any]:
    if not SAMPLE_CSV_PATH.exists():
        raise FileNotFoundError("Bundled sample_microdata.csv not found.")
    return ingest_microdata_csv(SAMPLE_CSV_PATH.read_text(encoding="utf-8"), "bundled sample", identifier)


def reset_to_baseline(identifier: Optional[str] = None) -> Dict[str, Any]:
    with get_connection() as conn:
        conn.execute("DELETE FROM microdata_records")
        _set_state(conn, "data_mode", "baseline")
        _set_state(conn, "data_source_name", "")
    return get_overview_analytics(identifier)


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


def export_microdata_csv() -> str:
    """Export the active microdata with derived WG identifiers appended."""
    rows = _load_rows()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(REQUIRED_CSV_COLUMNS + ["wg_disability1", "wg_disability2", "wg_disability3", "wg_disability4"])
    for r in rows:
        writer.writerow([
            r["respondent_id"], r["dataset_source"], r["year"], r["geopolitical_zone"], r["state"],
            r["lga_type"], r["age"], r["sex"], r["wealth_quintile"],
            *[r[c] for c in DOMAIN_KEYS], r["wgss_any_difficulty"],
            r["mobile_ownership"], r["internet_use_12m"], r["computer_or_at_access"],
            *[int(is_disabled(r, k)) for k in ("d1", "d2", "d3", "d4")],
        ])
    return buf.getvalue()


def get_dataset_catalog() -> List[Dict[str, Any]]:
    return DATASET_CATALOG


# ---------------------------------------------------------------------------
# Parity calculator
# ---------------------------------------------------------------------------
def interpret_dpi(dpi: float) -> str:
    if dpi >= 0.95:
        return "Near-parity or full Universal Access parity between PWD and non-PWD populations."
    if dpi >= 0.70:
        return "Moderate disability inclusion gap; targeted assistive tech and affordability subsidies advised."
    return "Severe structural digital divide; urgent USPF & National Disability Act intervention indicated."


def compute_parity_metrics(
    non_pwd_rate: float, pwd_rate: float, n_non_pwd: Optional[int] = None, n_pwd: Optional[int] = None
) -> Dict[str, Any]:
    abs_gap = round(pwd_rate - non_pwd_rate, 2)
    dpi = round(pwd_rate / non_pwd_rate, 3) if non_pwd_rate > 0 else 0.0

    odds_ratio = None
    if 0 < non_pwd_rate < 100 and 0 < pwd_rate < 100:
        p1, p0 = pwd_rate / 100.0, non_pwd_rate / 100.0
        odds_ratio = round((p1 / (1.0 - p1)) / (p0 / (1.0 - p0)), 3)

    result: Dict[str, Any] = {
        "non_pwd_rate": non_pwd_rate,
        "pwd_rate": pwd_rate,
        "absolute_gap_pp": abs_gap,
        "parity_index_dpi": dpi,
        "relative_odds_ratio": odds_ratio,
        "interpretation": interpret_dpi(dpi),
        "inference": None,
    }

    if n_pwd and n_non_pwd:
        pwd_yes = round(pwd_rate / 100.0 * n_pwd)
        non_yes = round(non_pwd_rate / 100.0 * n_non_pwd)
        test = two_by_two(pwd_yes, n_pwd, non_yes, n_non_pwd)
        significant = test["p_value"] is not None and test["p_value"] < 0.05
        result["inference"] = {
            "n_pwd": n_pwd,
            "n_non_pwd": n_non_pwd,
            "gap_ci_95": [test["gap_ci_low"], test["gap_ci_high"]],
            "odds_ratio_ci_95": [test["or_ci_low"], test["or_ci_high"]],
            "chi_square": test["chi_square"],
            "p_value": test["p_value"],
            "significant_at_05": significant,
        }
        if not significant:
            result["interpretation"] += " Note: the gap is not statistically significant at the 5% level for these sample sizes."
    return result
