"""Nsukka / Enugu Universal Access readiness simulator and facility audit log."""

import csv
import io
import json
import math
from typing import Any, Dict, List, Optional

from backend.database import get_connection

PILLARS = ["physical", "assistive_tech", "connectivity", "staff_policy"]
DEFAULT_WEIGHTS = {p: 0.25 for p in PILLARS}

PILLAR_INFO = {
    "physical": {
        "name": "Physical Accessibility (ramps & tactile paths)",
        "actions": [
            "Install ramps at 1:12 gradient with handrails at main entrances",
            "Add tactile paving from gate to service points and colour-contrast step edges",
            "Provide at least one accessible toilet and lowered service counter",
        ],
    },
    "assistive_tech": {
        "name": "Assistive Technology (screen readers, Braille, captions)",
        "actions": [
            "Set up NVDA (free, open-source) screen-reader workstations with headphones",
            "Enable live captions / transcription on shared PCs and projectors",
            "Procure a Braille embosser or partner with a regional Braille production unit",
        ],
    },
    "connectivity": {
        "name": "Internet Reliability & Solar Power Backup",
        "actions": [
            "Add solar + inverter backup sized for accessible workstations during outages",
            "Negotiate a dedicated data plan or USPF-supported last-mile link",
            "Offer USSD / voice-first service alternatives for low-bandwidth users",
        ],
    },
    "staff_policy": {
        "name": "Staff Training & Inclusive Policy Enforcement",
        "actions": [
            "Run disability-etiquette and assistive-tech training for all front-desk staff",
            "Adopt a written accessibility policy aligned with the 2018 Disability Act",
            "Appoint an accessibility focal person and a feedback channel for PWD users",
        ],
    },
}

TIERS = [
    (75, "strong", "Strong Readiness — Model Hub Potential"),
    (45, "moderate", "Moderate Readiness — Targeted Upgrades Needed"),
    (0, "critical", "Critical Deficit — Urgent Policy Intervention"),
]


def normalize_weights(weights: Optional[Dict[str, float]]) -> Dict[str, float]:
    if not weights:
        return dict(DEFAULT_WEIGHTS)
    clean = {p: max(0.0, float(weights.get(p, 0.0))) for p in PILLARS}
    total = sum(clean.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {p: round(v / total, 4) for p, v in clean.items()}


def evaluate_readiness(
    physical: int,
    assistive_tech: int,
    connectivity: int,
    staff_policy: int,
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    values = {"physical": physical, "assistive_tech": assistive_tech,
              "connectivity": connectivity, "staff_policy": staff_policy}
    w = normalize_weights(weights)
    # Round half up (not Python's banker's rounding) to match the browser's Math.round.
    score = int(math.floor(sum(values[p] * w[p] for p in PILLARS) + 0.5 + 1e-9))

    tier_level, tier = next((lvl, label) for threshold, lvl, label in TIERS if score >= threshold)

    # Lowest pillar first; ties broken by the order listed in PILLAR_INFO.
    order = list(PILLAR_INFO)
    ranked = sorted(PILLARS, key=lambda p: (values[p], order.index(p)))
    lowest = ranked[0]
    lowest_name = PILLAR_INFO[lowest]["name"]

    recommendation = (
        f"Lowest pillar is {lowest_name} ({values[lowest]}%). "
        "Prioritizing this dimension yields the fastest Universal Access gain for Nsukka users."
    )
    action_plan = [
        {"pillar": p, "name": PILLAR_INFO[p]["name"], "value": values[p], "actions": PILLAR_INFO[p]["actions"]}
        for p in ranked if values[p] < 75
    ]

    return {
        "composite_score": score,
        "readiness_tier": tier,
        "tier_level": tier_level,
        "weights": w,
        "lowest_pillar": lowest_name,
        "lowest_pillar_key": lowest,
        "lowest_pillar_value": values[lowest],
        "priority_recommendation": recommendation,
        "action_plan": action_plan,
    }


def list_presets() -> List[Dict[str, Any]]:
    with get_connection() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM facility_presets ORDER BY rowid ASC").fetchall()]


def _hydrate(row) -> Dict[str, Any]:
    audit = dict(row)
    try:
        audit["weights"] = json.loads(audit.pop("weights_json", "") or "{}") or dict(DEFAULT_WEIGHTS)
    except json.JSONDecodeError:
        audit["weights"] = dict(DEFAULT_WEIGHTS)
    return audit


def list_audits(search: str = "", tier: str = "") -> List[Dict[str, Any]]:
    sql = "SELECT * FROM facility_audits WHERE 1=1"
    params: List[Any] = []
    if search:
        like = f"%{search.strip()}%"
        sql += " AND (facility_name LIKE ? OR lga LIKE ? OR auditor_name LIKE ? OR field_notes LIKE ?)"
        params += [like, like, like, like]
    if tier:
        sql += " AND tier_level = ?"
        params.append(tier)
    sql += " ORDER BY id DESC"
    with get_connection() as conn:
        return [_hydrate(r) for r in conn.execute(sql, params).fetchall()]


def get_audit(audit_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM facility_audits WHERE id = ?", (audit_id,)).fetchone()
        return _hydrate(row) if row else None


def _audit_values(payload: Dict[str, Any]) -> tuple:
    sim = evaluate_readiness(
        payload["physical"], payload["assistive_tech"], payload["connectivity"],
        payload["staff_policy"], payload.get("weights"),
    )
    return (
        payload.get("preset_key"),
        payload["facility_name"].strip(),
        (payload.get("lga") or "Nsukka LGA, Enugu").strip(),
        (payload.get("auditor_name") or "Research Team").strip(),
        payload["physical"],
        payload["assistive_tech"],
        payload["connectivity"],
        payload["staff_policy"],
        sim["composite_score"],
        sim["readiness_tier"],
        sim["tier_level"],
        sim["priority_recommendation"],
        (payload.get("field_notes") or "").strip(),
        json.dumps(sim["weights"]),
    )


def create_audit(payload: Dict[str, Any]) -> Dict[str, Any]:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO facility_audits (
                preset_key, facility_name, lga, auditor_name,
                physical, assistive_tech, connectivity, staff_policy,
                composite_score, readiness_tier, tier_level, priority_recommendation,
                field_notes, weights_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _audit_values(payload),
        )
        new_id = cur.lastrowid
    return get_audit(new_id)


def update_audit(audit_id: int, changes: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_audit(audit_id)
    if not existing:
        return None
    merged = {**existing, **{k: v for k, v in changes.items() if v is not None}}
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE facility_audits SET
                preset_key = ?, facility_name = ?, lga = ?, auditor_name = ?,
                physical = ?, assistive_tech = ?, connectivity = ?, staff_policy = ?,
                composite_score = ?, readiness_tier = ?, tier_level = ?, priority_recommendation = ?,
                field_notes = ?, weights_json = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (*_audit_values(merged), audit_id),
        )
    return get_audit(audit_id)


def delete_audit(audit_id: int) -> bool:
    with get_connection() as conn:
        return conn.execute("DELETE FROM facility_audits WHERE id = ?", (audit_id,)).rowcount > 0


def audits_summary() -> Dict[str, Any]:
    audits = list_audits()
    n = len(audits)
    tiers = {"strong": 0, "moderate": 0, "critical": 0}
    for a in audits:
        tiers[a.get("tier_level") or "moderate"] = tiers.get(a.get("tier_level") or "moderate", 0) + 1
    pillar_means = {p: round(sum(a[p] for a in audits) / n, 1) if n else 0.0 for p in PILLARS}
    weakest = min(PILLARS, key=lambda p: pillar_means[p]) if n else None
    return {
        "count": n,
        "mean_composite": round(sum(a["composite_score"] for a in audits) / n, 1) if n else 0.0,
        "tiers": tiers,
        "pillar_means": pillar_means,
        "weakest_pillar": weakest,
        "weakest_pillar_name": PILLAR_INFO[weakest]["name"] if weakest else None,
    }


def format_audit_report_txt(audit: Dict[str, Any]) -> str:
    sim = evaluate_readiness(
        audit["physical"], audit["assistive_tech"], audit["connectivity"],
        audit["staff_policy"], audit.get("weights"),
    )
    w = sim["weights"]
    lines = [
        "ACCESSUA NIGERIA — NSUKKA / ENUGU READINESS SUMMARY REPORT",
        "==========================================================",
        f"Audit ID: #{audit['id']}",
        f"Recorded Timestamp (UTC): {audit['created_at']}",
    ]
    if audit.get("updated_at"):
        lines.append(f"Last Updated (UTC): {audit['updated_at']}")
    lines += [
        f"Audited Facility: {audit['facility_name']}",
        f"Location / LGA: {audit['lga']}",
        f"Auditor: {audit['auditor_name']}",
        f"Composite UA Score: {audit['composite_score']}/100 ({audit['readiness_tier']})",
        "",
        "Dimension Breakdown (score / weight):",
        f"- Physical Accessibility: {audit['physical']}% / {w['physical']:.0%}",
        f"- Assistive Technology: {audit['assistive_tech']}% / {w['assistive_tech']:.0%}",
        f"- Connectivity & Power Backup: {audit['connectivity']}% / {w['connectivity']:.0%}",
        f"- Staff Training & Policy: {audit['staff_policy']}% / {w['staff_policy']:.0%}",
        "",
        f"Priority Recommendation: {audit['priority_recommendation']}",
    ]
    if sim["action_plan"]:
        lines += ["", "Action Plan (weakest pillar first):"]
        for item in sim["action_plan"]:
            lines.append(f"* {item['name']} — {item['value']}%")
            lines.extend(f"    - {a}" for a in item["actions"])
    if audit.get("field_notes"):
        lines.extend(["", f"Field Notes: {audit['field_notes']}"])
    return "\n".join(lines) + "\n"


EXPORT_COLUMNS = [
    "id", "created_at", "updated_at", "facility_name", "lga", "auditor_name",
    "physical", "assistive_tech", "connectivity", "staff_policy",
    "composite_score", "tier_level", "readiness_tier", "priority_recommendation", "field_notes",
]


def export_all_audits_csv() -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(EXPORT_COLUMNS + [f"weight_{p}" for p in PILLARS])
    for a in list_audits():
        writer.writerow(["" if a.get(c) is None else a[c] for c in EXPORT_COLUMNS]
                        + [a["weights"].get(p, 0.25) for p in PILLARS])
    return buf.getvalue()


def export_all_audits_json() -> str:
    return json.dumps({"audits": list_audits(), "summary": audits_summary()}, indent=2, ensure_ascii=False)
