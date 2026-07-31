"""
data_extract.py
----------------
Reads the raw CAD metadata export (cad_parts_dummy_database_100.json) and
reduces every part record down to the fields actually needed for:
  1) semantic embedding / RAG retrieval (RagText + a few key attributes)
  2) display in the UI (material, gauge, dimensions, file path, etc.)

The raw file also contains a full FeatureTree (every sketch dimension,
pattern, fillet, etc. for every feature) which can run to 1000+ lines per
part. That level of detail is not useful for reuse search, so it is
intentionally dropped here. If you need it later, re-open the raw JSON
using PartId as the key.

Run standalone to regenerate backend/app/data/slim_parts.json:
    python -m app.data_extract
"""

import json
import os
from typing import Any, Dict, List, Optional

RAW_JSON_PATH = os.path.join(os.path.dirname(__file__), "data", "cad_parts_dummy_database_100.json")
SLIM_JSON_PATH = os.path.join(os.path.dirname(__file__), "data", "slim_parts.json")


def _safe_get(d: Dict, *path, default=None):
    cur = d
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
        if cur is None:
            return default
    return cur


def _build_config_variants(part: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Collapse ConfigurationProperties into a compact list of real (non-flat,
    non-flat-pattern) length variants -- these are the alternate sizes an
    engineer could reuse instead of modeling a new part from scratch."""
    variants = []
    for cfg in part.get("ConfigurationProperties", []) or []:
        if cfg.get("IsFlat") or cfg.get("IsFlatPattern"):
            continue
        variants.append(
            {
                "config_name": cfg.get("ConfigName"),
                "description": cfg.get("Description"),
                "length_in": cfg.get("InferredLengthIn"),
                "is_active": cfg.get("IsActive", False),
            }
        )
    return variants


def _extract_gauge_thickness(part: Dict[str, Any]) -> Dict[str, Optional[float]]:
    sm = part.get("SheetMetalSummary") or {}
    return {
        "is_sheet_metal": sm.get("IsSheetMetal", False),
        "gauge": sm.get("Gauge"),
        "thickness_in": sm.get("ThicknessIn"),
        "thickness_mm": sm.get("ThicknessMm"),
        "bend_radius_in": sm.get("BendRadiusIn"),
        "k_factor": sm.get("KFactor"),
    }


def extract_slim_record(part: Dict[str, Any]) -> Dict[str, Any]:
    bbox = part.get("BoundingBox") or {}
    mass = part.get("MassProperties") or {}
    dclass = part.get("DesignClassification") or {}
    holes = part.get("HolePatternSummary") or {}
    body = part.get("BodySummary") or {}
    file_summary = part.get("FileSummary") or {}
    material = _safe_get(part, "MaterialReport", "MaterialName", default="") or "UNSPECIFIED"

    width_in = bbox.get("XDimensionWidthIn")
    height_in = bbox.get("YDimensionHeightIn")
    depth_in = bbox.get("ZDimensionDepthIn")

    dims = [d for d in [width_in, height_in, depth_in] if isinstance(d, (int, float))]
    length_in = max(dims) if dims else None

    record = {
        "part_id": part.get("PartId"),
        "file_name": file_summary.get("FileName"),
        "file_path": file_summary.get("FilePath"),
        "author": file_summary.get("Author"),
        "last_saved": file_summary.get("LastSaved"),
        "material": material,
        "category": dclass.get("PartCategory"),
        "family": dclass.get("PartFamily"),
        "shape_family": dclass.get("ShapeFamily"),
        "manufacturing_process": dclass.get("ManufacturingProcess"),
        "reuse_candidate": dclass.get("ReuseCandidate", True),
        "active_config": _safe_get(part, "ConfigurationsReport", "Active"),
        "sheet_metal": _extract_gauge_thickness(part),
        "dimensions_in": {
            "width": width_in,
            "height": height_in,
            "depth": depth_in,
            "length_estimate": length_in,
        },
        "mass_grams": mass.get("MassGrams"),
        "volume_mm3": mass.get("VolumeMm3"),
        "holes": {
            "count": holes.get("HoleCount"),
            "through_hole_count": holes.get("ThroughHoleCount"),
            "common_diameter_in": holes.get("CommonHoleDiameterIn"),
            "pattern_count": holes.get("PatternCount"),
        },
        "body": {
            "solid_body_count": body.get("SolidBodyCount"),
            "face_count_approx": body.get("FaceCountApprox"),
            "edge_count_approx": body.get("EdgeCountApprox"),
            "vertex_count_approx": body.get("VertexCountApprox"),
        },
        "config_variants": _build_config_variants(part),
        "rag_text": part.get("RagText", ""),
    }
    return record


def build_slim_dataset(raw_path: str = RAW_JSON_PATH, out_path: str = SLIM_JSON_PATH) -> List[Dict[str, Any]]:
    with open(raw_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    parts = raw.get("parts", [])
    slim_records = [extract_slim_record(p) for p in parts]

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"record_count": len(slim_records), "parts": slim_records}, f, indent=2)

    print(f"Extracted {len(slim_records)} slim records -> {out_path}")
    return slim_records


def load_slim_dataset(path: str = SLIM_JSON_PATH) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return build_slim_dataset(out_path=path)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("parts", [])


if __name__ == "__main__":
    build_slim_dataset()
