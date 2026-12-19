"""Analytics and secondary-dataset endpoints."""

from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response

from backend.config import max_upload_bytes
from backend.schemas import ParityRequest, ParityResponse
from backend.services import analytics_service

router = APIRouter(prefix="/api", tags=["analytics"])

IdentifierQuery = Query(default=None, description="WG disability identifier: d1, d2, d3 (default), d4 or source")


def _wrap(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/analytics/overview")
def overview(identifier: Optional[str] = IdentifierQuery):
    return _wrap(analytics_service.get_overview_analytics, identifier)


@router.get("/analytics/identifiers")
def identifiers():
    return {"identifiers": analytics_service.list_identifiers()}


@router.get("/analytics/disaggregation")
def disaggregation(
    identifier: Optional[str] = IdentifierQuery,
    indicator: str = Query(default="internet", description="mobile, internet or computer"),
    group_by: str = Query(default="sex", description="sex, age_group, wealth_quintile, lga_type or zone"),
):
    return _wrap(analytics_service.get_disaggregation, identifier, indicator, group_by)


@router.post("/analytics/parity", response_model=ParityResponse)
def parity(req: ParityRequest):
    return analytics_service.compute_parity_metrics(req.non_pwd_rate, req.pwd_rate, req.n_non_pwd, req.n_pwd)


@router.get("/datasets/catalog")
def catalog():
    return {"datasets": analytics_service.get_dataset_catalog()}


@router.get("/datasets/template")
def template():
    return Response(
        content=analytics_service.generate_csv_template(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="AccessUA_Nigeria_Secondary_Merge_Template.csv"'},
    )


@router.get("/datasets/export")
def export_microdata():
    return Response(
        content=analytics_service.export_microdata_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="AccessUA_Active_Microdata_WG.csv"'},
    )


@router.post("/datasets/upload")
async def upload(file: UploadFile = File(...), identifier: Optional[str] = IdentifierQuery):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a valid .csv file.")
    limit = max_upload_bytes()
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(status_code=413, detail=f"CSV file exceeds {limit // (1024 * 1024)} MB upload limit.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.") from exc
    overview = _wrap(analytics_service.ingest_microdata_csv, text, file.filename, identifier)
    v = overview["validation"]
    msg = f"Harmonized {v['rows_ingested']} microdata records"
    if v["rows_skipped"]:
        msg += f" ({v['rows_skipped']} invalid rows skipped)"
    return {"message": msg + ".", "overview": overview}


@router.post("/datasets/load-sample")
def load_sample(identifier: Optional[str] = IdentifierQuery):
    try:
        overview = _wrap(analytics_service.load_bundled_sample_microdata, identifier)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"message": f"Loaded {overview['status']['record_count']} sample Nigeria microdata records.",
            "overview": overview}


@router.post("/datasets/reset")
def reset(identifier: Optional[str] = IdentifierQuery):
    return {"message": "Reset analytics to indicative national macro-benchmarks.",
            "overview": _wrap(analytics_service.reset_to_baseline, identifier)}
