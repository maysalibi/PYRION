"""Wildfire risk alert evaluation and management service."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.db.models import Alert, AlertRule, Region, RiskPrediction


SEVERITY_RANK = {
    "Very Low": 0,
    "Low": 1,
    "Moderate": 2,
    "High": 3,
    "Extreme": 4,
}


def evaluate_prediction_for_alerts(
    db: Session,
    prediction: RiskPrediction,
    region: Region,
) -> list[Alert]:
    """Check enabled alert rules against a risk prediction and emit deduplicated in-app alerts."""
    rules = (
        db.query(AlertRule)
        .filter(
            AlertRule.is_enabled.is_(True),
            AlertRule.horizon_hours == prediction.horizon_hours,
        )
        .all()
    )
    created: list[Alert] = []
    now = datetime.now(timezone.utc)
    dedup_cutoff = now - timedelta(hours=12)

    for rule in rules:
        if rule.region_id is not None and rule.region_id != region.id:
            continue
        if prediction.probability < rule.probability_threshold:
            continue
        pred_rank = SEVERITY_RANK.get(prediction.risk_category, 0)
        min_rank = SEVERITY_RANK.get(rule.min_severity, 3)
        if pred_rank < min_rank:
            continue

        existing = (
            db.query(Alert)
            .filter(
                Alert.region_id == region.id,
                Alert.status == "active",
                Alert.created_at >= dedup_cutoff,
            )
            .first()
        )
        if existing is not None:
            continue

        alert = Alert(
            rule_id=rule.id,
            region_id=region.id,
            prediction_id=prediction.id,
            severity=prediction.risk_category if prediction.risk_category in ("Moderate", "High", "Extreme") else "High",
            title=f"{prediction.risk_category} Wildfire Occurrence Risk — {region.name} ({prediction.horizon_hours}h)",
            message=(
                f"Estimated {prediction.horizon_hours}h wildfire occurrence probability reached "
                f"{prediction.probability * 100:.1f}% (threshold {rule.probability_threshold * 100:.0f}%) "
                f"in {region.name} ({region.bioclimatic_zone}). This is a model-based risk estimate, "
                f"not a confirmed fire ignition."
            ),
            probability=prediction.probability,
            status="active",
            data_origin=prediction.data_origin,
        )
        db.add(alert)
        created.append(alert)

    if created:
        db.commit()
        for a in created:
            db.refresh(a)
    return created
