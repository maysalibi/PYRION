"""PDF (ReportLab) and CSV intelligence report generator with data provenance and limitations."""

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    FireObservation,
    GeneratedReport,
    Region,
    RiskPrediction,
    WeatherObservation,
)


def generate_intelligence_report(
    db: Session,
    title: Optional[str],
    region_id: Optional[int],
    period_start: str,
    period_end: str,
    horizon_hours: int,
    fmt: str,
    actor_email: Optional[str],
) -> GeneratedReport:
    settings = get_settings()
    reports_dir: Path = settings.reports_path

    region: Optional[Region] = None
    if region_id is not None:
        region = db.query(Region).filter(Region.id == region_id).first()

    region_label = f"{region.name} ({region.code})" if region else "Tunisia (All 24 Governorates)"
    start_dt = datetime.fromisoformat(period_start).replace(tzinfo=timezone.utc)
    end_dt = datetime.fromisoformat(period_end).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)

    fire_q = db.query(FireObservation).filter(
        FireObservation.acq_datetime >= start_dt,
        FireObservation.acq_datetime <= end_dt,
    )
    weather_q = db.query(WeatherObservation).filter(
        WeatherObservation.observed_at >= start_dt,
        WeatherObservation.observed_at <= end_dt,
    )
    pred_q = db.query(RiskPrediction).filter(RiskPrediction.horizon_hours == horizon_hours)

    if region is not None:
        fire_q = fire_q.filter(FireObservation.region_id == region.id)
        weather_q = weather_q.filter(WeatherObservation.region_id == region.id)
        pred_q = pred_q.filter(RiskPrediction.region_id == region.id)

    fires = fire_q.order_by(FireObservation.acq_datetime.desc()).limit(500).all()
    weathers = weather_q.order_by(WeatherObservation.observed_at.desc()).limit(500).all()
    preds = pred_q.order_by(RiskPrediction.predicted_at.desc()).limit(50).all()

    origins = sorted(
        {f.data_origin for f in fires}
        | {w.data_origin for w in weathers}
        | {p.data_origin for p in preds}
    )
    origin_label = ", ".join(origins) if origins else "simulated_demonstration"

    avg_temp = round(sum(w.temperature_c for w in weathers) / len(weathers), 2) if weathers else None
    avg_rh = round(sum(w.relative_humidity_pct for w in weathers) / len(weathers), 2) if weathers else None
    avg_wind = round(sum(w.wind_speed_ms for w in weathers) / len(weathers), 2) if weathers else None
    avg_ndvi = round(sum(w.ndvi for w in weathers) / len(weathers), 3) if weathers else None
    avg_soil = round(sum(w.soil_moisture_m3m3 for w in weathers) / len(weathers), 4) if weathers else None

    latest_pred = preds[0] if preds else None
    valid_fire_count = sum(1 for f in fires if f.observation_type != "filtered_non_wildfire_thermal")
    filtered_fire_count = sum(1 for f in fires if f.observation_type == "filtered_non_wildfire_thermal")

    now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_title = title or f"PYRION Wildfire Intelligence Report - {region_label}"
    filename = f"pyrion_report_{horizon_hours}h_{now_str}.{fmt}"
    out_path = reports_dir / filename

    limitations = (
        "IMPORTANT LIMITATIONS: (1) Satellite thermal anomalies (NASA FIRMS) represent radiant heat detections, "
        "not confirmed wildfire ignitions; agricultural burns or industrial heat may trigger detections. "
        "(2) Risk probabilities are statistical estimates conditional on ERA5/meteorological, vegetation, and "
        "topographical features, and SHAP contributions reflect model associations rather than proven causation. "
        f"(3) Active data origins in this report: {origin_label}."
    )

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Section", "Metric", "Value", "Notes"])
        writer.writerow(["Metadata", "Title", report_title, ""])
        writer.writerow(["Metadata", "Region", region_label, ""])
        writer.writerow(["Metadata", "Period", f"{period_start} to {period_end}", ""])
        writer.writerow(["Metadata", "Forecast Horizon", f"{horizon_hours}h", ""])
        writer.writerow(["Metadata", "Data Origins", origin_label, ""])
        writer.writerow(["Environment", "Mean Temperature (C)", avg_temp if avg_temp is not None else "N/A", f"{len(weathers)} weather obs"])
        writer.writerow(["Environment", "Mean Relative Humidity (%)", avg_rh if avg_rh is not None else "N/A", ""])
        writer.writerow(["Environment", "Mean Wind Speed (m/s)", avg_wind if avg_wind is not None else "N/A", ""])
        writer.writerow(["Environment", "Mean NDVI", avg_ndvi if avg_ndvi is not None else "N/A", ""])
        writer.writerow(["Environment", "Mean Soil Moisture (m3/m3)", avg_soil if avg_soil is not None else "N/A", ""])
        writer.writerow(["Observations", "Valid Thermal Anomaly Candidates", valid_fire_count, "Unconfirmed satellite detections"])
        writer.writerow(["Observations", "Filtered Non-Wildfire Thermal", filtered_fire_count, "Industrial/low-confidence filtered"])
        if latest_pred:
            writer.writerow(["Prediction", "Estimated Probability", f"{latest_pred.probability:.4f}", f"Category: {latest_pred.risk_category}"])
            writer.writerow(["Prediction", "Uncertainty Margin", f"+/- {latest_pred.uncertainty_margin:.4f}", f"Freshness: {latest_pred.data_freshness_hours}h"])
            for c in latest_pred.shap_contributions_json[:6]:
                writer.writerow(["SHAP Explanation", c.get("label", c.get("feature")), c.get("shap_value"), f"value={c.get('value')}"])
        writer.writerow(["Limitations", "Scientific Caveat", limitations, ""])
        out_path.write_text(buf.getvalue(), encoding="utf-8")
    else:
        doc = SimpleDocTemplate(
            str(out_path),
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "PyrionTitle",
            parent=styles["Heading1"],
            fontSize=17,
            textColor=colors.HexColor("#151622"),
            spaceAfter=4,
        )
        sub_style = ParagraphStyle(
            "PyrionSub",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#4B4760"),
            spaceAfter=10,
        )
        h2_style = ParagraphStyle(
            "PyrionH2",
            parent=styles["Heading2"],
            fontSize=11.5,
            textColor=colors.HexColor("#20212D"),
            spaceBefore=12,
            spaceAfter=5,
        )
        body_style = ParagraphStyle(
            "PyrionBody",
            parent=styles["Normal"],
            fontSize=9.2,
            leading=13.5,
            textColor=colors.HexColor("#20212D"),
        )

        # Signature PYRION Palette Banner
        banner_tbl = Table(
            [[Paragraph(
                "<font color='#F5EBDD'><b>PYRION</b></font> <font color='#C9B8E8'>— Geospatial Wildfire Intelligence</font><br/>"
                f"<font size='8' color='#AFA9C4'>Predict · Understand · Protect  |  {horizon_hours}h Intelligence Briefing</font>",
                ParagraphStyle("BannerText", parent=styles["Normal"], fontSize=11, leading=15),
            )]],
            colWidths=[173 * mm],
        )
        banner_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#151622")),
                    ("LINEBELOW", (0, 0), (-1, -1), 2.0, colors.HexColor("#C9B8E8")),
                    ("PADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )

        elements: list[Any] = [
            banner_tbl,
            Spacer(1, 8),
            Paragraph(
                f"<b>{report_title}</b><br/>"
                f"Region: {region_label} | Period: {period_start} to {period_end} | "
                f"Horizon: {horizon_hours}h | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                sub_style,
            ),
        ]

        summary_data = [
            ["Indicator", "Observed / Estimated Value", "Context"],
            ["Data Origin Classification", origin_label, "Provenance tracking"],
            ["Mean 2m Temperature", f"{avg_temp} °C" if avg_temp is not None else "N/A", f"{len(weathers)} aligned obs"],
            ["Mean Relative Humidity", f"{avg_rh} %" if avg_rh is not None else "N/A", "Derived / observed"],
            ["Mean 10m Wind Speed", f"{avg_wind} m/s" if avg_wind is not None else "N/A", "Surface wind"],
            ["Mean Soil Moisture / NDVI", f"{avg_soil} m³/m³ / {avg_ndvi}" if avg_soil is not None else "N/A", "Fuel dryness proxy"],
            ["Satellite Thermal Candidates", str(valid_fire_count), "Unconfirmed detections"],
            ["Filtered Non-Wildfire Anomalies", str(filtered_fire_count), "Flare / low-conf excluded"],
        ]
        if latest_pred:
            summary_data.append(
                [
                    f"Latest Risk Estimate ({horizon_hours}h)",
                    f"{latest_pred.probability * 100:.1f}% ({latest_pred.risk_category})",
                    f"±{latest_pred.uncertainty_margin * 100:.1f}% uncertainty",
                ]
            )

        tbl = Table(summary_data, colWidths=[58 * mm, 55 * mm, 60 * mm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#151622")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#F5EBDD")),
                    ("LINEBELOW", (0, 0), (-1, 0), 1.5, colors.HexColor("#C9B8E8")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C9B8E8")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#FAF7F2"), colors.HexColor("#F5EBDD")]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(Paragraph("1. Environmental & Observation Summary", h2_style))
        elements.append(tbl)

        if latest_pred and latest_pred.shap_contributions_json:
            elements.append(Paragraph("2. Model Feature Attribution (SHAP)", h2_style))
            shap_rows = [["Feature", "Observed Value", "SHAP Contribution", "Effect"]]
            for item in latest_pred.shap_contributions_json[:8]:
                shap_rows.append(
                    [
                        str(item.get("label", item.get("feature"))),
                        str(item.get("value")),
                        f"{item.get('shap_value', 0):+.4f}",
                        "Increases Risk" if item.get("direction") == "increases_risk" else "Reduces Risk",
                    ]
                )
            stbl = Table(shap_rows, colWidths=[68 * mm, 32 * mm, 38 * mm, 35 * mm])
            stbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#20212D")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#C9B8E8")),
                        ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#F2C6D2")),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#AFA9C4")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#FAF7F2"), colors.HexColor("#F5EBDD")]),
                        ("PADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            elements.append(stbl)

        elements.append(Paragraph("3. Data Provenance & Scientific Limitations", h2_style))
        elements.append(Spacer(1, 2))
        elements.append(Paragraph(limitations, body_style))
        doc.build(elements)

    record = GeneratedReport(
        title=report_title,
        region_id=region.id if region else None,
        period_start=period_start,
        period_end=period_end,
        horizon_hours=horizon_hours,
        format=fmt,
        file_path=str(out_path),
        created_by=actor_email or "operator",
        data_origin=origin_label,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
