"""Alert rules, alert history, acknowledgement, and notification preferences endpoints."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user, record_audit_log, require_role
from backend.app.db.models import Alert, AlertRule, NotificationPreference, Region, User
from backend.app.db.session import get_db
from backend.app.schemas import (
    AlertAcknowledgeRequest,
    AlertRuleUpdate,
    NotificationPreferenceUpdate,
)

router = APIRouter(prefix="/alerts", tags=["Alert Management"])


@router.get("")
def list_alerts(
    status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = db.query(Alert, Region.name, Region.code).join(Region, Alert.region_id == Region.id)
    if status:
        q = q.filter(Alert.status == status)
    if severity:
        q = q.filter(Alert.severity == severity)
    rows = q.order_by(Alert.created_at.desc()).limit(limit).all()
    return [
        {
            "id": a.id,
            "rule_id": a.rule_id,
            "region_id": a.region_id,
            "region_code": code,
            "region_name": rname,
            "prediction_id": a.prediction_id,
            "severity": a.severity,
            "title": a.title,
            "message": a.message,
            "probability": a.probability,
            "status": a.status,
            "acknowledged_by": a.acknowledged_by,
            "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
            "acknowledgement_note": a.acknowledgement_note,
            "data_origin": a.data_origin,
            "created_at": a.created_at.isoformat(),
        }
        for a, rname, code in rows
    ]


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    payload: AlertAcknowledgeRequest,
    request: Request,
    user: User = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = payload.status
    alert.acknowledged_by = user.email
    alert.acknowledged_at = datetime.now(timezone.utc)
    alert.acknowledgement_note = payload.note

    record_audit_log(
        db=db,
        action="acknowledge_alert",
        resource_type="alert",
        resource_id=str(alert.id),
        details={"status": payload.status, "note": payload.note},
        user=user,
        request=request,
    )
    db.commit()
    return {
        "id": alert.id,
        "status": alert.status,
        "acknowledged_by": alert.acknowledged_by,
        "acknowledged_at": alert.acknowledged_at.isoformat(),
    }


@router.get("/rules")
def list_alert_rules(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rules = db.query(AlertRule).order_by(AlertRule.id).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "region_id": r.region_id,
            "horizon_hours": r.horizon_hours,
            "probability_threshold": r.probability_threshold,
            "min_severity": r.min_severity,
            "is_enabled": r.is_enabled,
            "notify_in_app": r.notify_in_app,
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rules
    ]


@router.patch("/rules/{rule_id}")
def update_alert_rule(
    rule_id: int,
    payload: AlertRuleUpdate,
    request: Request,
    user: User = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rule = db.query(AlertRule).filter(AlertRule.id == rule_id).first()
    if rule is None:
        raise HTTPException(status_code=404, detail="Alert rule not found.")
    for field in ("name", "probability_threshold", "min_severity", "is_enabled", "notify_in_app"):
        val = getattr(payload, field)
        if val is not None:
            setattr(rule, field, val)

    record_audit_log(
        db=db,
        action="update_alert_rule",
        resource_type="alert_rule",
        resource_id=str(rule.id),
        details=payload.model_dump(exclude_none=True),
        user=user,
        request=request,
    )
    db.commit()
    db.refresh(rule)
    return {
        "id": rule.id,
        "name": rule.name,
        "horizon_hours": rule.horizon_hours,
        "probability_threshold": rule.probability_threshold,
        "min_severity": rule.min_severity,
        "is_enabled": rule.is_enabled,
        "notify_in_app": rule.notify_in_app,
        "updated_at": rule.updated_at.isoformat(),
    }


@router.get("/preferences")
def get_notification_preferences(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user.id).first()
    if pref is None:
        pref = NotificationPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return {
        "in_app_enabled": pref.in_app_enabled,
        "min_severity": pref.min_severity,
        "digest_frequency": pref.digest_frequency,
        "email_channel_configured": False,
        "push_channel_configured": False,
        "channel_notice": (
            "In-app persistent alerting is active. External SMTP email and web push gateways are "
            "not configured in this deployment and are explicitly disabled."
        ),
    }


@router.put("/preferences")
def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user.id).first()
    if pref is None:
        pref = NotificationPreference(user_id=user.id)
        db.add(pref)
    pref.in_app_enabled = payload.in_app_enabled
    pref.min_severity = payload.min_severity
    pref.digest_frequency = payload.digest_frequency
    db.commit()
    db.refresh(pref)
    return {
        "in_app_enabled": pref.in_app_enabled,
        "min_severity": pref.min_severity,
        "digest_frequency": pref.digest_frequency,
        "email_channel_configured": False,
        "push_channel_configured": False,
    }
