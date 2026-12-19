"""Tests for v3 features: WG identifiers, statistics, validation, audits, API."""

import json
import sqlite3

import pytest

from backend.services import analytics_service as an
from backend.services import audits_service as au
from backend.services.stats import two_by_two, wilson_ci

HEADER = ",".join(an.REQUIRED_CSV_COLUMNS)


def _row(rid, zone="South-East", setting="Rural", age=30, sex="F", q=3,
         domains=(1, 1, 1, 1, 1, 1), any_flag="", mob=1, net=1, comp=0):
    return ",".join(map(str, [rid, "TEST", 2026, zone, "Enugu", setting, age, sex, q,
                              *domains, any_flag, mob, net, comp]))


# --------------------------------------------------------------------- stats
def test_wilson_ci_known_value():
    low, high = wilson_ci(50, 100)
    assert (low, high) == (40.4, 59.6)
    assert wilson_ci(0, 0) == (0.0, 0.0)


def test_two_by_two_gap_or_and_p():
    res = two_by_two(30, 100, 60, 100)
    assert res["gap_pp"] == -30.0
    assert res["gap_ci_low"] < -30 < res["gap_ci_high"]
    assert res["odds_ratio"] == pytest.approx(0.286, abs=1e-3)
    assert res["or_ci_low"] < res["odds_ratio"] < res["or_ci_high"]
    assert res["p_value"] < 0.001
    # Zero cell triggers the Haldane correction rather than a division error.
    assert two_by_two(0, 10, 5, 10)["odds_ratio"] is not None


# ------------------------------------------------------------- identifiers
@pytest.mark.parametrize("codes,expected", [
    ((1, 1, 1, 1, 1, 1), {"d1": 0, "d2": 0, "d3": 0, "d4": 0}),
    ((2, 1, 1, 1, 1, 1), {"d1": 1, "d2": 0, "d3": 0, "d4": 0}),
    ((2, 2, 1, 1, 1, 1), {"d1": 1, "d2": 1, "d3": 0, "d4": 0}),
    ((1, 3, 1, 1, 1, 1), {"d1": 1, "d2": 1, "d3": 1, "d4": 0}),
    ((1, 1, 1, 1, 1, 4), {"d1": 1, "d2": 1, "d3": 1, "d4": 1}),
])
def test_wg_identifiers(codes, expected):
    row = dict(zip(an.DOMAIN_KEYS, codes), wgss_any_difficulty=0)
    assert {k: int(an.is_disabled(row, k)) for k in expected} == expected


def test_unknown_identifier_rejected(fresh_db):
    with pytest.raises(ValueError):
        an.get_overview_analytics("d9")


def test_identifier_changes_prevalence(fresh_db):
    an.load_bundled_sample_microdata()
    d1 = an.get_overview_analytics("d1")["kpis"]["adult_prevalence_pct"]
    d3 = an.get_overview_analytics("d3")["kpis"]["adult_prevalence_pct"]
    d4 = an.get_overview_analytics("d4")["kpis"]["adult_prevalence_pct"]
    assert d1 >= d3 >= d4
    assert d1 > d4


# --------------------------------------------------------------- ingestion
def test_invalid_rows_are_skipped_and_reported(fresh_db):
    csv_text = "\n".join([
        HEADER,
        _row("A", domains=(3, 1, 1, 1, 1, 1)),
        _row("B", domains=(9, 1, 1, 1, 1, 1)),   # WG missing code
        _row("C", age=200),                      # out of range
        _row("D", mob="yes", net="no"),          # yes/no binaries accepted
    ])
    out = an.ingest_microdata_csv(csv_text, "unit.csv")
    v = out["validation"]
    assert (v["rows_read"], v["rows_ingested"], v["rows_skipped"]) == (4, 2, 2)
    assert {e["row"] for e in v["errors"]} == {3, 4}
    assert "unit.csv" in out["status"]["label"]


def test_all_invalid_rows_raise(fresh_db):
    with pytest.raises(ValueError, match="no valid respondent rows"):
        an.ingest_microdata_csv(HEADER + "\n" + _row("X", domains=(0, 1, 1, 1, 1, 1)))


def test_missing_column_raises(fresh_db):
    with pytest.raises(ValueError, match="Missing required CSV columns"):
        an.ingest_microdata_csv("respondent_id,age\n1,20")


def test_blank_any_flag_is_derived(fresh_db):
    an.ingest_microdata_csv(HEADER + "\n" + _row("A", domains=(2, 1, 1, 1, 1, 1)))
    rows = an._load_rows()
    assert rows[0]["wgss_any_difficulty"] == 1


def test_export_includes_wg_flags(fresh_db):
    an.ingest_microdata_csv(HEADER + "\n" + _row("A", domains=(1, 1, 3, 1, 1, 1)))
    lines = an.export_microdata_csv().strip().splitlines()
    assert lines[0].endswith("wg_disability1,wg_disability2,wg_disability3,wg_disability4")
    assert lines[1].endswith("1,1,1,0")


# --------------------------------------------------------- disaggregation
def test_disaggregation_baseline_unavailable(fresh_db):
    res = an.get_disaggregation()
    assert res["available"] is False


def test_disaggregation_by_sex(fresh_db):
    rows = [_row(f"F{i}", sex="F", domains=(3, 1, 1, 1, 1, 1), net=0) for i in range(5)]
    rows += [_row(f"M{i}", sex="M", net=1) for i in range(5)]
    rows += [_row(f"W{i}", sex="F", net=1) for i in range(5)]
    an.ingest_microdata_csv("\n".join([HEADER, *rows]))
    res = an.get_disaggregation("d3", "internet", "sex")
    female = next(g for g in res["groups"] if g["group"] == "Female")
    assert female["pwd_n"] == 5 and female["pwd_rate"] == 0.0
    assert female["non_pwd_rate"] == 100.0 and female["gap_pp"] == -100.0
    assert female["small_sample"] is True
    male = next(g for g in res["groups"] if g["group"] == "Male")
    assert male["gap_pp"] is None  # no PWD respondents


def test_disaggregation_bad_params(fresh_db):
    with pytest.raises(ValueError):
        an.get_disaggregation(group_by="religion")
    with pytest.raises(ValueError):
        an.get_disaggregation(indicator="tv")


# ------------------------------------------------------------------ parity
def test_parity_with_sample_sizes():
    res = an.compute_parity_metrics(58.4, 31.6, n_non_pwd=1000, n_pwd=200)
    inf = res["inference"]
    assert inf["significant_at_05"] is True
    assert inf["gap_ci_95"][0] < res["absolute_gap_pp"] < inf["gap_ci_95"][1]


def test_parity_not_significant_note():
    res = an.compute_parity_metrics(50, 45, n_non_pwd=20, n_pwd=20)
    assert res["inference"]["significant_at_05"] is False
    assert "not statistically significant" in res["interpretation"]


# ------------------------------------------------------------------ audits
def test_weighted_readiness_and_action_plan():
    equal = au.evaluate_readiness(80, 20, 80, 80)
    heavy_at = au.evaluate_readiness(80, 20, 80, 80, {"physical": 1, "assistive_tech": 3,
                                                      "connectivity": 1, "staff_policy": 1})
    assert equal["composite_score"] == 65
    assert heavy_at["composite_score"] == 50
    assert heavy_at["lowest_pillar_key"] == "assistive_tech"
    assert heavy_at["action_plan"][0]["pillar"] == "assistive_tech"
    assert sum(heavy_at["weights"].values()) == pytest.approx(1.0, abs=1e-3)


def test_audit_update_search_summary(fresh_db):
    a = au.create_audit({"facility_name": "Obollo Clinic", "physical": 20, "assistive_tech": 10,
                         "connectivity": 30, "staff_policy": 20, "lga": "Udenu LGA"})
    assert a["tier_level"] == "critical"
    up = au.update_audit(a["id"], {"physical": 90, "assistive_tech": 90, "connectivity": 90,
                                   "staff_policy": 90})
    assert up["composite_score"] == 90 and up["tier_level"] == "strong" and up["updated_at"]
    assert [x["id"] for x in au.list_audits("Obollo")] == [a["id"]]
    assert au.list_audits(tier="strong")[0]["id"] == a["id"]
    s = au.audits_summary()
    assert s["count"] == 2 and s["tiers"]["strong"] == 1
    assert "Action Plan" in au.format_audit_report_txt(au.get_audit(1))
    assert json.loads(au.export_all_audits_json())["summary"]["count"] == 2


def test_v2_database_is_migrated(tmp_path, monkeypatch):
    db = tmp_path / "v2.db"
    conn = sqlite3.connect(db)
    conn.executescript("""
        CREATE TABLE facility_audits (
            id INTEGER PRIMARY KEY AUTOINCREMENT, preset_key TEXT, facility_name TEXT NOT NULL,
            lga TEXT NOT NULL DEFAULT 'x', auditor_name TEXT NOT NULL DEFAULT 'x',
            physical INTEGER NOT NULL, assistive_tech INTEGER NOT NULL,
            connectivity INTEGER NOT NULL, staff_policy INTEGER NOT NULL,
            composite_score INTEGER NOT NULL, readiness_tier TEXT NOT NULL,
            priority_recommendation TEXT NOT NULL, field_notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')));
        INSERT INTO facility_audits (facility_name, physical, assistive_tech, connectivity, staff_policy,
            composite_score, readiness_tier, priority_recommendation)
        VALUES ('Old Hub', 90, 90, 90, 90, 90, 'Strong Readiness — Model Hub Potential', 'x');
    """)
    conn.commit()
    conn.close()
    monkeypatch.setenv("ACCESSUA_DB_PATH", str(db))
    from backend.database import init_db

    init_db()
    old = au.get_audit(1)
    assert old["facility_name"] == "Old Hub"
    assert old["tier_level"] == "strong"
    assert old["weights"]["physical"] == 0.25


# --------------------------------------------------------------------- API
def test_api_end_to_end(client):
    assert client.get("/api/health").json()["version"] == "3.0.0"
    assert client.get("/").status_code == 200

    r = client.post("/api/datasets/load-sample?identifier=d1")
    assert r.status_code == 200 and r.json()["overview"]["status"]["identifier"] == "d1"

    r = client.get("/api/analytics/disaggregation", params={"group_by": "wealth_quintile"})
    assert r.status_code == 200 and r.json()["available"] is True
    assert client.get("/api/analytics/disaggregation?group_by=bad").status_code == 400
    assert client.get("/api/analytics/overview?identifier=zz").status_code == 400

    files = {"file": ("bad.csv", b"a,b\n1,2", "text/csv")}
    assert client.post("/api/datasets/upload", files=files).status_code == 400
    files = {"file": ("ok.csv", (HEADER + "\n" + _row("A")).encode(), "text/csv")}
    r = client.post("/api/datasets/upload", files=files)
    assert r.status_code == 200 and r.json()["overview"]["validation"]["rows_ingested"] == 1
    assert "wg_disability3" in client.get("/api/datasets/export").text

    r = client.post("/api/analytics/parity", json={"non_pwd_rate": 60, "pwd_rate": 30,
                                                    "n_non_pwd": 500, "n_pwd": 100})
    assert r.json()["inference"]["significant_at_05"] is True

    payload = {"facility_name": "Test Hub", "physical": 50, "assistive_tech": 50, "connectivity": 50,
               "staff_policy": 50, "weights": {"physical": 2, "assistive_tech": 1,
                                               "connectivity": 1, "staff_policy": 1}}
    created = client.post("/api/audits", json=payload).json()["audit"]
    r = client.put(f"/api/audits/{created['id']}", json={"physical": 100})
    assert r.json()["audit"]["composite_score"] == 70  # 0.4*100 + 0.6*50
    assert client.get("/api/audits?tier=bogus").status_code == 422
    assert client.get("/api/audits/summary").json()["count"] == 2
    assert client.get("/api/audits/export/json").status_code == 200
    bad_w = dict(payload, weights={"physical": 0, "assistive_tech": 0, "connectivity": 0, "staff_policy": 0})
    assert client.post("/api/audits", json=bad_w).status_code == 422

    n = client.post("/api/notes", json={"title": "Probit spec", "content": "probit y x",
                                        "category": "Hypothesis"}).json()["note"]
    assert [x["id"] for x in client.get("/api/notes?q=probit").json()["notes"]] == [n["id"]]
    assert client.get("/api/notes/99999").status_code == 404
