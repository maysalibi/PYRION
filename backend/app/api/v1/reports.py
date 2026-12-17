"""Report generation and PDF/CSV download endpoints."""

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user_optional, record_audit_log
from backend.app.db.models import GeneratedReport, Region, User
from backend.app.db.session import get_db
from backend.app.schemas import ReportGenerateRequest
from backend.app.services.report_service import generate_intelligence_report

router = APIRouter(prefix="/reports", tags=["Report Generation"])


@router.get("")
def list_reports(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = (
        db.query(GeneratedReport, Region.name)
        .outerjoin(Region, GeneratedReport.region_id == Region.id)
        .order_by(GeneratedReport.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "title": r.title,
            "region_id": r.region_id,
            "region_name": rname or "Tunisia (All Governorates)",
            "period_start": r.period_start,
            "period_end": r.period_end,
            "horizon_hours": r.horizon_hours,
            "format": r.format,
            "created_by": r.created_by,
            "data_origin": r.data_origin,
            "created_at": r.created_at.isoformat(),
            "download_url": f"/api/v1/reports/{r.id}/download",
        }
        for r, rname in rows
    ]


@router.post("/generate")
def create_report(
    payload: ReportGenerateRequest,
    request: Request,
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        rec = generate_intelligence_report(
            db=db,
            title=payload.title,
            region_id=payload.region_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
            horizon_hours=payload.horizon_hours,
            fmt=payload.format,
            actor_email=user.email if user else "operator",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid report parameters: {exc}")

    record_audit_log(
        db=db,
        action="generate_report",
        resource_type="report",
        resource_id=str(rec.id),
        details={"format": rec.format, "horizon_hours": rec.horizon_hours},
        user=user,
        request=request,
    )
    db.commit()
    return {
        "id": rec.id,
        "title": rec.title,
        "format": rec.format,
        "data_origin": rec.data_origin,
        "created_at": rec.created_at.isoformat(),
        "download_url": f"/api/v1/reports/{rec.id}/download",
    }


@router.get("/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)) -> FileResponse:
    rec = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(rec.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Generated report file missing on server.")
    media_type = "application/pdf" if rec.format == "pdf" else "text/csv"
    return FileResponse(path=path, media_type=media_type, filename=path.name)
