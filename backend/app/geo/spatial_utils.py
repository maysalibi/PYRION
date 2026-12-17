"""Spatial geometry operations using Shapely and PyProj."""

import json
from pathlib import Path
from typing import Any, Optional

from shapely.geometry import Point, shape
from shapely.ops import unary_union

from backend.app.geo.tunisia_catalog import TUNISIA_GOVERNORATES, build_fallback_polygon


def load_governorate_geojson_map(geodata_dir: Path) -> dict[str, dict[str, Any]]:
    """Load governorate polygons from data/geodata/tunisia_governorates.geojson if present."""
    path = geodata_dir / "tunisia_governorates.geojson"
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        mapping: dict[str, dict[str, Any]] = {}
        for feat in raw.get("features", []):
            props = feat.get("properties", {})
            code = props.get("code") or props.get("shapeISO")
            name = props.get("name") or props.get("shapeName")
            geom = feat.get("geometry")
            if geom and code:
                mapping[str(code)] = geom
            elif geom and name:
                mapping[str(name).lower()] = geom
        return mapping
    except Exception:
        return {}


def get_region_polygon(region_dict: dict[str, Any], geojson_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    code = region_dict["code"]
    name_key = region_dict["name"].lower()
    if code in geojson_map:
        return geojson_map[code]
    if name_key in geojson_map:
        return geojson_map[name_key]
    return build_fallback_polygon(
        region_dict["centroid_lat"],
        region_dict["centroid_lon"],
        region_dict["area_km2"],
    )


def find_region_for_point(
    lat: float,
    lon: float,
    regions: list[Any],
) -> Optional[Any]:
    """Return the Region whose geometry contains (lon, lat), or nearest centroid within 1.0 deg."""
    pt = Point(lon, lat)
    for region in regions:
        geom_data = getattr(region, "geometry_geojson", None)
        if geom_data:
            try:
                geom = shape(geom_data)
                if geom.contains(pt):
                    return region
            except Exception:
                pass

    # Nearest centroid fallback inside Tunisia bounding region
    best_region = None
    best_dist = 1e9
    for region in regions:
        d = (region.centroid_lat - lat) ** 2 + (region.centroid_lon - lon) ** 2
        if d < best_dist:
            best_dist = d
            best_region = region
    if best_region is not None and best_dist <= 1.2:
        return best_region
    return None


def validate_geojson_feature_collection(payload: dict[str, Any]) -> tuple[bool, str]:
    """Validate GeoJSON structure and Shapely geometry validity."""
    if not isinstance(payload, dict):
        return False, "Payload must be a JSON object."
    gtype = payload.get("type")
    if gtype == "FeatureCollection":
        features = payload.get("features")
        if not isinstance(features, list) or len(features) == 0:
            return False, "FeatureCollection must contain at least one feature."
        for idx, feat in enumerate(features):
            geom = feat.get("geometry")
            if not geom:
                return False, f"Feature {idx} missing geometry."
            try:
                shp = shape(geom)
                if not shp.is_valid:
                    return False, f"Feature {idx} has invalid geometry."
            except Exception as exc:
                return False, f"Feature {idx} geometry parse error: {exc}"
        return True, f"Validated {len(features)} features."
    if gtype == "Feature" and payload.get("geometry"):
        try:
            shp = shape(payload["geometry"])
            return shp.is_valid, "Valid Feature." if shp.is_valid else "Invalid Feature geometry."
        except Exception as exc:
            return False, str(exc)
    return False, "Unsupported GeoJSON type; expected FeatureCollection or Feature."


def compute_tunisia_grid_points(step_deg: float = 0.25) -> list[tuple[float, float]]:
    """Generate a regular 0.25-deg ERA5-aligned spatial grid covering Tunisia's land extent."""
    # Coarse land polygon bounding Tunisia
    tunisia_outline = shape(
        {
            "type": "Polygon",
            "coordinates": [
                [
                    [8.60, 37.35],
                    [9.85, 37.35],
                    [11.08, 37.05],
                    [11.15, 36.45],
                    [10.65, 35.80],
                    [11.15, 34.80],
                    [10.35, 33.90],
                    [11.55, 33.15],
                    [11.05, 32.10],
                    [10.15, 30.25],
                    [9.40, 31.20],
                    [8.35, 33.40],
                    [7.55, 34.05],
                    [8.15, 35.20],
                    [8.20, 36.45],
                    [8.60, 37.35],
                ]
            ],
        }
    )
    points: list[tuple[float, float]] = []
    lat = 30.25
    while lat <= 37.50:
        lon = 7.50
        while lon <= 11.55:
            if tunisia_outline.contains(Point(lon, lat)):
                points.append((round(lat, 3), round(lon, 3)))
            lon += step_deg
        lat += step_deg
    return points
