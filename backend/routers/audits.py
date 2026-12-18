"""Facility readiness simulator and audit log endpoints."""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response

from backend.schemas import AuditCreate, AuditSimulationRequest, AuditUpdate, weights_dict
from backend.services import audits_service

router = APIRouter(prefix="/api", tags=["audits"])


@router.get("/presets")
def presets():
    return {"presets": audits_service.list_presets()}


@router.post("/audits/simulate")
def simulate(payload: AuditSimulationRequest):
    return audits_service.evaluate_readiness(
        payload.physical, payload.assistive_tech, payload.connectivity,
        payload.staff_policy, weights_dict(payload.weights),
    )


@router.get("/audits")
def list_audits(
    q: str = Query(default="", max_length=200),
    tier: str = Query(default="", pattern="^(|strong|moderate|critical)$"),
):
    return {"audits": audits_service.list_audits(q, tier)}


@router.get("/audits/summary")
def summary():
    return audits_service.audits_summary()


@router.post("/audits", status_code=201)
def create_audit(payload: AuditCreate):
    data = payload.model_dump()
    data["weights"] = weights_dict(payload.weights)
    return {"audit": audits_service.create_audit(data)}


@router.get("/audits/export/csv")
def export_csv():
    return Response(
        content=audits_service.export_all_audits_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="Nsukka_Facility_Audits_Log.csv"'},
    )


@router.get("/audits/export/json")
def export_json():
    return Response(
        content=audits_service.export_all_audits_json(),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="Nsukka_Facility_Audits_Log.json"'},
    )


@router.get("/audits/{audit_id}")
def get_audit(audit_id: int):
    audit = audits_service.get_audit(audit_id)
    if not audit:
        raise HTTPException(status_code=404, detail="Facility audit not found.")
    return {"audit": audit}


@router.put("/audits/{audit_id}")
def update_audit(audit_id: int, payload: AuditUpdate):
    changes = payload.model_dump(exclude_unset=True)
    if "weights" in changes:
        changes["weights"] = weights_dict(payload.weights)
    updated = audits_service.update_audit(audit_id, changes)
    if not updated:
        raise HTTPException(status_code=404, detail="Facility audit not found.")
    return {"audit": updated}


@router.get("/audits/{audit_id}/report")
def report(audit_id: int):
    audit = audits_service.get_audit(audit_id)
    if not audit:
        raise HTTPException(status_code=404, detail="Facility audit not found.")
    return PlainTextResponse(
        content=audits_service.format_audit_report_txt(audit),
        headers={"Content-Disposition": f'attachment; filename="Nsukka_UA_Report_Audit_{audit_id}.txt"'},
    )


@router.delete("/audits/{audit_id}")
def delete_audit(audit_id: int):
    if not audits_service.delete_audit(audit_id):
        raise HTTPException(status_code=404, detail="Facility audit not found.")
    return {"deleted": True, "id": audit_id}
