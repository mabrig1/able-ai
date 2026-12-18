"""FastAPI entrypoint serving the AccessUA Nigeria REST API and Frontend SPA."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.database import init_db
from backend.schemas import (
    AuditCreate,
    AuditSimulationRequest,
    NoteCreate,
    NoteUpdate,
    ParityRequest,
    ParityResponse,
)
from backend.services import analytics_service, audits_service, notes_service

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="AccessUA Nigeria API",
    description=(
        "Inclusive Tech & Universal Access Analytics API for Secondary Microdata "
        "(DHS / WB DDH / NBS NLSS) and Nsukka/Enugu Facility Readiness Auditing."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------------------------------------------------------------------------
# Health & Metadata
# -------------------------------------------------------------------------
@app.get("/api/health")
def health_check():
    status = analytics_service.get_data_status()
    return {
        "status": "ok",
        "service": "AccessUA Nigeria API",
        "version": "1.0.0",
        "data_mode": status["mode"],
        "microdata_records": status["record_count"],
    }


# -------------------------------------------------------------------------
# Analytics & Secondary Datasets Endpoints
# -------------------------------------------------------------------------
@app.get("/api/analytics/overview")
def api_analytics_overview():
    return analytics_service.get_overview_analytics()


@app.post("/api/analytics/parity", response_model=ParityResponse)
def api_calculate_parity(req: ParityRequest):
    return analytics_service.compute_parity_metrics(req.non_pwd_rate, req.pwd_rate)


@app.get("/api/datasets/catalog")
def api_datasets_catalog():
    return {"datasets": analytics_service.get_dataset_catalog()}


@app.get("/api/datasets/template")
def api_download_csv_template():
    csv_body = analytics_service.generate_csv_template()
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="AccessUA_Nigeria_Secondary_Merge_Template.csv"'
        },
    )


@app.post("/api/datasets/upload")
async def api_upload_microdata(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a valid .csv file.")
    raw_bytes = await file.read()
    if len(raw_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV file exceeds 15 MB upload limit.")
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
        overview = analytics_service.ingest_microdata_csv(csv_text)
        return {
            "message": f"Successfully harmonized {overview['status']['record_count']} microdata records.",
            "overview": overview,
        }
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/datasets/load-sample")
def api_load_sample_microdata():
    try:
        overview = analytics_service.load_bundled_sample_microdata()
        return {
            "message": f"Loaded {overview['status']['record_count']} sample Nigeria microdata records.",
            "overview": overview,
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/datasets/reset")
def api_reset_datasets():
    overview = analytics_service.reset_to_baseline()
    return {
        "message": "Reset analytics to indicative national macro-benchmarks.",
        "overview": overview,
    }


# -------------------------------------------------------------------------
# Research Notes & Hypotheses Endpoints
# -------------------------------------------------------------------------
@app.get("/api/notes")
def api_list_notes():
    return {"notes": notes_service.list_notes()}


@app.post("/api/notes", status_code=201)
def api_create_note(payload: NoteCreate):
    note = notes_service.create_note(payload.title, payload.category, payload.content)
    return {"note": note}


@app.put("/api/notes/{note_id}")
def api_update_note(note_id: int, payload: NoteUpdate):
    updated = notes_service.update_note(
        note_id, title=payload.title, category=payload.category, content=payload.content
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Research note not found.")
    return {"note": updated}


@app.delete("/api/notes/{note_id}")
def api_delete_note(note_id: int):
    deleted = notes_service.delete_note(note_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Research note not found.")
    return {"deleted": True, "id": note_id}


# -------------------------------------------------------------------------
# Nsukka / Enugu Readiness Simulator & Facility Audits Endpoints
# -------------------------------------------------------------------------
@app.get("/api/presets")
def api_list_presets():
    return {"presets": audits_service.list_presets()}


@app.post("/api/audits/simulate")
def api_simulate_audit(payload: AuditSimulationRequest):
    return audits_service.evaluate_readiness(
        payload.physical,
        payload.assistive_tech,
        payload.connectivity,
        payload.staff_policy,
    )


@app.get("/api/audits")
def api_list_audits():
    return {"audits": audits_service.list_audits()}


@app.post("/api/audits", status_code=201)
def api_create_audit(payload: AuditCreate):
    audit = audits_service.create_audit(payload.model_dump())
    return {"audit": audit}


@app.get("/api/audits/export/csv")
def api_export_audits_csv():
    csv_body = audits_service.export_all_audits_csv()
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="Nsukka_Facility_Audits_Log.csv"'
        },
    )


@app.get("/api/audits/{audit_id}/report")
def api_export_single_audit_txt(audit_id: int):
    audit = audits_service.get_audit(audit_id)
    if not audit:
        raise HTTPException(status_code=404, detail="Facility audit not found.")
    report_txt = audits_service.format_audit_report_txt(audit)
    return PlainTextResponse(
        content=report_txt,
        headers={
            "Content-Disposition": f'attachment; filename="Nsukka_UA_Report_Audit_{audit_id}.txt"'
        },
    )


@app.delete("/api/audits/{audit_id}")
def api_delete_audit(audit_id: int):
    deleted = audits_service.delete_audit(audit_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Facility audit not found.")
    return {"deleted": True, "id": audit_id}


# -------------------------------------------------------------------------
# Serve Static Frontend Assets & SPA Entrypoint
# -------------------------------------------------------------------------
if FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")

    @app.get("/")
    def serve_spa_index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))
