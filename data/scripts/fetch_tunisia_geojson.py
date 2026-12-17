"""Fetch and normalize official Tunisia ADM1 governorate boundaries from geoBoundaries (CC-BY 4.0)."""

import json
from pathlib import Path

import httpx
from shapely.geometry import mapping, shape

from backend.app.geo.tunisia_catalog import TUNISIA_GOVERNORATES

NAME_ALIASES = {
    "beja": "TN-31",
    "béja": "TN-31",
    "ben arous": "TN-13",
    "bizerte": "TN-23",
    "gabes": "TN-81",
    "gabès": "TN-81",
    "gafsa": "TN-71",
    "jendouba": "TN-32",
    "kairouan": "TN-41",
    "kasserine": "TN-42",
    "kebili": "TN-73",
    "kébili": "TN-73",
    "kef": "TN-33",
    "el kef": "TN-33",
    "le kef": "TN-33",
    "mahdia": "TN-53",
    "manouba": "TN-14",
    "la manouba": "TN-14",
    "medenine": "TN-82",
    "médenine": "TN-82",
    "monastir": "TN-52",
    "nabeul": "TN-21",
    "sfax": "TN-61",
    "sidi bouzid": "TN-43",
    "siliana": "TN-34",
    "sousse": "TN-51",
    "tataouine": "TN-83",
    "tozeur": "TN-72",
    "tunis": "TN-11",
    "zaghouan": "TN-22",
    "ariana": "TN-12",
}


def main() -> None:
    meta_url = "https://www.geoboundaries.org/api/current/gbOpen/TUN/ADM1/"
    resp = httpx.get(meta_url, timeout=30.0)
    resp.raise_for_status()
    gj_url = resp.json().get("simplifiedGeometryGeoJSON") or resp.json()["gjDownloadURL"]
    raw_gj = httpx.get(gj_url, timeout=60.0).json()

    by_code = {g["code"]: g for g in TUNISIA_GOVERNORATES}
    out_features = []
    for feat in raw_gj.get("features", []):
        props = feat.get("properties", {})
        iso = str(props.get("shapeISO") or "").strip()
        sname = str(props.get("shapeName") or "").strip().lower()
        code = iso if iso in by_code else NAME_ALIASES.get(sname)
        if not code or code not in by_code:
            continue
        geom = shape(feat["geometry"]).simplify(0.006, preserve_topology=True)
        out_features.append(
            {
                "type": "Feature",
                "properties": {"code": code, "name": by_code[code]["name"]},
                "geometry": mapping(geom),
            }
        )

    out_path = Path("data/geodata/tunisia_governorates.geojson")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps({"type": "FeatureCollection", "features": out_features}),
        encoding="utf-8",
    )
    print(f"Saved {len(out_features)} Tunisia governorate boundaries to {out_path}")


if __name__ == "__main__":
    main()
