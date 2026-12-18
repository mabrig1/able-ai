"""Nsukka / Enugu Universal Access Readiness Simulator & Facility Audits CRUD."""

import csv
import io
from typing import Any, Dict, List, Optional

from backend.database import get_connection


def evaluate_readiness(
    physical: int, assistive_tech: int, connectivity: int, staff_policy: int
) -> Dict[str, Any]:
    score = int(round((physical + assistive_tech + connectivity + staff_policy) / 4.0))

    if score >= 75:
        tier = "Strong Readiness — Model Hub Potential"
        tier_level = "strong"
    elif score >= 45:
        tier = "Moderate Readiness — Targeted Upgrades Needed"
        tier_level = "moderate"
    else:
        tier = "Critical Deficit — Urgent Policy Intervention"
        tier_level = "critical"

    pillars = [
        ("Assistive Technology (screen readers, Braille, captions)", assistive_tech),
        ("Internet Reliability & Solar Power Backup", connectivity),
        ("Physical Accessibility (ramps & tactile paths)", physical),
        ("Staff Training & Inclusive Policy Enforcement", staff_policy),
    ]
    pillars_sorted = sorted(pillars, key=lambda item: item[1])
    lowest_name, lowest_val = pillars_sorted[0]

    recommendation = (
        f"Lowest pillar is {lowest_name} ({lowest_val}%). "
        "Prioritizing this dimension yields the fastest Universal Access gain for Nsukka users."
    )

    return {
        "composite_score": score,
        "readiness_tier": tier,
        "tier_level": tier_level,
        "lowest_pillar": lowest_name,
        "lowest_pillar_value": lowest_val,
        "priority_recommendation": recommendation,
    }


def list_presets() -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM facility_presets ORDER BY rowid ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def list_audits() -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM facility_audits ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_audit(audit_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM facility_audits WHERE id = ?", (audit_id,)
        ).fetchone()
        return dict(row) if row else None


def create_audit(payload: Dict[str, Any]) -> Dict[str, Any]:
    sim = evaluate_readiness(
        payload["physical"],
        payload["assistive_tech"],
        payload["connectivity"],
        payload["staff_policy"],
    )
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO facility_audits (
                preset_key, facility_name, lga, auditor_name,
                physical, assistive_tech, connectivity, staff_policy,
                composite_score, readiness_tier, priority_recommendation, field_notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.get("preset_key"),
                payload["facility_name"].strip(),
                payload.get("lga", "Nsukka LGA, Enugu").strip(),
                payload.get("auditor_name", "Research Team").strip(),
                payload["physical"],
                payload["assistive_tech"],
                payload["connectivity"],
                payload["staff_policy"],
                sim["composite_score"],
                sim["readiness_tier"],
                sim["priority_recommendation"],
                payload.get("field_notes", "").strip(),
            ),
        )
        new_id = cur.lastrowid
    return get_audit(new_id)


def delete_audit(audit_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM facility_audits WHERE id = ?", (audit_id,))
        return cur.rowcount > 0


def format_audit_report_txt(audit: Dict[str, Any]) -> str:
    lines = [
        "ACCESSUA NIGERIA — NSUKKA / ENUGU READINESS SUMMARY REPORT",
        "==========================================================",
        f"Audit ID: #{audit['id']}",
        f"Recorded Timestamp (UTC): {audit['created_at']}",
        f"Audited Facility: {audit['facility_name']}",
        f"Location / LGA: {audit['lga']}",
        f"Auditor: {audit['auditor_name']}",
        f"Composite UA Score: {audit['composite_score']}/100 ({audit['readiness_tier']})",
        "",
        "Dimension Breakdown:",
        f"- Physical Accessibility: {audit['physical']}%",
        f"- Assistive Technology: {audit['assistive_tech']}%",
        f"- Connectivity & Power Backup: {audit['connectivity']}%",
        f"- Staff Training & Policy: {audit['staff_policy']}%",
        "",
        f"Priority Recommendation: {audit['priority_recommendation']}",
    ]
    if audit.get("field_notes"):
        lines.extend(["", f"Field Notes: {audit['field_notes']}"])
    return "\n".join(lines) + "\n"


def export_all_audits_csv() -> str:
    audits = list_audits()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "created_at",
            "facility_name",
            "lga",
            "auditor_name",
            "physical_pct",
            "assistive_tech_pct",
            "connectivity_pct",
            "staff_policy_pct",
            "composite_score",
            "readiness_tier",
            "priority_recommendation",
            "field_notes",
        ]
    )
    for a in audits:
        writer.writerow(
            [
                a["id"],
                a["created_at"],
                a["facility_name"],
                a["lga"],
                a["auditor_name"],
                a["physical"],
                a["assistive_tech"],
                a["connectivity"],
                a["staff_policy"],
                a["composite_score"],
                a["readiness_tier"],
                a["priority_recommendation"],
                a["field_notes"],
            ]
        )
    return buf.getvalue()
