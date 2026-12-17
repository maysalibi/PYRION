"""Model Intelligence registry, metrics, SHAP summary, and training endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.core.security import record_audit_log, require_role
from backend.app.db.models import MLModelRegistry, User
from backend.app.db.session import get_db
from backend.app.schemas import TrainModelsRequest
from ml.inference import predictor
from ml.train import train_models_for_horizon

router = APIRouter(prefix="/models", tags=["Model Intelligence"])


def _serialize_model(m: MLModelRegistry) -> dict[str, Any]:
    return {
        "id": m.id,
        "model_name": m.model_name,
        "algorithm": m.algorithm,
        "version": m.version,
        "horizon_hours": m.horizon_hours,
        "is_active": m.is_active,
        "training_samples": m.training_samples,
        "positive_samples": m.positive_samples,
        "feature_names": m.feature_names_json,
        "metrics": m.metrics_json,
        "shap_summary": m.shap_summary_json,
        "dataset_provenance": m.dataset_provenance,
        "trained_at": m.trained_at.isoformat(),
    }


@router.get("")
def list_models(
    horizon_hours: int | None = None,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = db.query(MLModelRegistry)
    if horizon_hours is not None:
        q = q.filter(MLModelRegistry.horizon_hours == horizon_hours)
    models = q.order_by(MLModelRegistry.horizon_hours, MLModelRegistry.trained_at.desc()).all()
    return [_serialize_model(m) for m in models]


@router.post("/train")
def trigger_training(
    payload: TrainModelsRequest,
    request: Request,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    trained: list[dict[str, Any]] = []
    try:
        for h in payload.horizons:
            recs = train_models_for_horizon(db, horizon_hours=h)
            trained.extend([_serialize_model(r) for r in recs])
        predictor.clear_cache()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Training failed: {exc}")

    record_audit_log(
        db=db,
        action="train_ml_models",
        resource_type="ml_model",
        details={"horizons": payload.horizons, "count": len(trained)},
        user=user,
        request=request,
    )
    db.commit()
    return {"status": "completed", "trained_models": trained}


@router.post("/{model_id}/activate")
def activate_model_version(
    model_id: int,
    request: Request,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    target = db.query(MLModelRegistry).filter(MLModelRegistry.id == model_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="Model registry entry not found.")

    db.query(MLModelRegistry).filter(
        MLModelRegistry.horizon_hours == target.horizon_hours
    ).update({"is_active": False})
    target.is_active = True

    record_audit_log(
        db=db,
        action="activate_ml_model",
        resource_type="ml_model",
        resource_id=str(target.id),
        details={"horizon_hours": target.horizon_hours, "algorithm": target.algorithm, "version": target.version},
        user=user,
        request=request,
    )
    db.commit()
    db.refresh(target)
    return _serialize_model(target)
