"""Regions and GeoJSON import/export endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.core.security import record_audit_log, require_role
from backend.app.db.models import Region, User
from backend.app.db.session import get_db
from backend.app.geo.spatial_utils import validate_geojson_feature_collection
from backend.app.schemas import GeoJsonImportRequest
from backend.app.services.geo_datasets import export_regions_geojson

router = APIRouter(prefix="/regions", tags=["Regions & Geospatial Boundaries"])


@router.get("")
def list_regions(
    country_code: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = db.query(Region)
    if country_code:
        q = q.filter(Region.country_code == country_code.upper())
    regions = q.order_by(Region.code).all()
    return [
        {
            "id": r.id,
            "code": r.code,
            "name": r.name,
            "name_local": r.name_local,
            "country_code": r.country_code,
            "region_type": r.region_type,
            "bioclimatic_zone": r.bioclimatic_zone,
            "centroid_lat": r.centroid_lat,
            "centroid_lon": r.centroid_lon,
            "area_km2": r.area_km2,
            "forest_cover_pct": r.forest_cover_pct,
            "mean_elevation_m": r.mean_elevation_m,
            "mean_slope_deg": r.mean_slope_deg,
            "dominant_land_cover": r.dominant_land_cover,
        }
        for r in regions
    ]


@router.get("/geojson")
def get_regions_geojson(
    country_code: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(Region)
    if country_code:
        q = q.filter(Region.country_code == country_code.upper())
    regions = q.order_by(Region.code).all()
    return export_regions_geojson(regions)


@router.post("/import-geojson")
def import_regions_geojson(
    payload: GeoJsonImportRequest,
    request: Request,
    user: User = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ok, msg = validate_geojson_feature_collection(payload.geojson)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    from shapely.geometry import shape

    features = (
        payload.geojson["features"]
        if payload.geojson.get("type") == "FeatureCollection"
        else [payload.geojson]
    )

    updated = 0
    created = 0
    for idx, feat in enumerate(features):
        props = feat.get("properties") or {}
        geom = feat["geometry"]
        shp = shape(geom)
        centroid = shp.centroid
        code = str(props.get("code") or props.get("shapeISO") or f"{payload.country_code}-IMP-{idx+1}")
        name = str(props.get("name") or props.get("shapeName") or f"Imported Region {idx+1}")

        existing = db.query(Region).filter(Region.code == code).first()
        if existing:
            existing.geometry_geojson = geom
            existing.centroid_lat = round(float(centroid.y), 4)
            existing.centroid_lon = round(float(centroid.x), 4)
            updated += 1
        else:
            db.add(
                Region(
                    code=code,
                    name=name,
                    name_local=props.get("name_local"),
                    country_code=payload.country_code.upper(),
                    region_type="custom",
                    bioclimatic_zone=str(props.get("bioclimatic_zone") or payload.bioclimatic_zone),
                    centroid_lat=round(float(centroid.y), 4),
                    centroid_lon=round(float(centroid.x), 4),
                    area_km2=float(props.get("area_km2") or round(shp.area * 12321.0, 1)),
                    forest_cover_pct=float(props.get("forest_cover_pct") or 10.0),
                    mean_elevation_m=float(props.get("mean_elevation_m") or 200.0),
                    mean_slope_deg=float(props.get("mean_slope_deg") or 5.0),
                    dominant_land_cover=str(props.get("dominant_land_cover") or "Imported Land Cover"),
                    geometry_geojson=geom,
                )
            )
            created += 1

    record_audit_log(
        db=db,
        action="import_geojson",
        resource_type="region",
        details={"created": created, "updated": updated},
        user=user,
        request=request,
    )
    db.commit()
    return {"status": "ok", "created": created, "updated": updated, "message": msg}
