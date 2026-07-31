"""
geometry_similarity.py
-----------------------
Compares an uploaded WRL/VRML file's geometry directly against every
reference WRL/VRML file stored in app.config.WRL_FILES_DIR (data/WRL_Files/
by default), rather than against numeric fields in the JSON metadata.

Each stored file is parsed once with wrl_parser.parse_wrl_text() into the
same GeometryFeatures shape as the upload, then scored with the same
bounding-box / vertex-count / face-count weighting used before. Results are
then matched back to the slim metadata (material, gauge, dimensions, file
path, etc.) purely for display -- matching happens by filename, trying:

    1. "<PartId>.wrl"                 e.g. CAD-27001.wrl
    2. "<SolidWorks file stem>.wrl"    e.g. 27001.wrl  (from FileName 27001.SLDPRT)
    3. loose case-insensitive substring match between the two, as a fallback

If a stored WRL file can't be matched to a metadata record, it's still
returned (so nothing you've dropped in the folder is silently ignored) with
a minimal placeholder record built from the filename.

Parsed reference geometry is cached in-memory per (path, mtime) so repeated
searches don't re-parse the same files on every request; the cache
self-invalidates if a file is added, removed, or edited.
"""

import glob
import os
from typing import Any, Dict, List, Optional, Tuple

from app import config
from app.wrl_parser import GeometryFeatures, parse_wrl_text

# path -> (mtime, GeometryFeatures)
_FEATURE_CACHE: Dict[str, Tuple[float, GeometryFeatures]] = {}


def _ratio(a: float, b: float) -> float:
    if a is None or b is None:
        return 0.0
    a, b = abs(a), abs(b)
    if a < 1e-9 and b < 1e-9:
        return 1.0
    hi, lo = max(a, b), min(a, b)
    if hi < 1e-9:
        return 1.0
    return lo / hi


def compare_features(a: GeometryFeatures, b: GeometryFeatures) -> float:
    """Same weighting as before, but now comparing two *parsed WRL files*
    directly instead of one parsed file against JSON-derived dimensions."""
    dim_ratios = [_ratio(a.bbox_in[i], b.bbox_in[i]) for i in range(3)]
    dim_score = sum(dim_ratios) / 3
    diag_score = _ratio(a.diagonal_in, b.diagonal_in)
    vertex_score = _ratio(a.vertex_count, b.vertex_count)
    face_score = _ratio(a.face_count, b.face_count)

    weighted = (
        dim_score * 0.50
        + diag_score * 0.15
        + vertex_score * 0.20
        + face_score * 0.15
    )
    return round(weighted * 100, 2)


def list_stored_wrl_paths(directory: str = config.WRL_FILES_DIR) -> List[str]:
    if not os.path.isdir(directory):
        return []
    paths = []
    for ext in ("*.wrl", "*.WRL", "*.vrml", "*.VRML"):
        paths.extend(glob.glob(os.path.join(directory, ext)))
    return sorted(set(paths))


def _load_features(path: str) -> Optional[GeometryFeatures]:
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None

    cached = _FEATURE_CACHE.get(path)
    if cached and cached[0] == mtime:
        return cached[1]

    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        features = parse_wrl_text(text)
    except Exception as e:  # noqa: BLE001 - a single bad file shouldn't kill the whole search
        print(f"[geometry_similarity] Skipping {path}: could not parse ({e})")
        return None

    _FEATURE_CACHE[path] = (mtime, features)
    return features


def find_wrl_path_for_part_id(part_id: str, directory: str = config.WRL_FILES_DIR) -> Optional[str]:
    """Reverse of _match_record: given a PartId, find its reference WRL file
    on disk (if any), using the same naming convention -- "<PartId>.wrl"
    first, then a loose substring match against the file stem. Used to
    render/cache a thumbnail for a part shown in search results."""
    stored_paths = list_stored_wrl_paths(directory)
    part_id_upper = (part_id or "").upper()
    if not part_id_upper:
        return None

    for path in stored_paths:
        stem = os.path.splitext(os.path.basename(path))[0].upper()
        if stem == part_id_upper:
            return path

    for path in stored_paths:
        stem = os.path.splitext(os.path.basename(path))[0].upper()
        if stem and (stem in part_id_upper or part_id_upper in stem):
            return path

    return None


def _match_record(filename_stem: str, records: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    stem_upper = filename_stem.upper()

    for record in records:
        if (record.get("part_id") or "").upper() == stem_upper:
            return record

    for record in records:
        file_name = record.get("file_name") or ""
        sw_stem = os.path.splitext(file_name)[0].upper()
        if sw_stem and sw_stem == stem_upper:
            return record

    # loose fallback: substring match either direction
    for record in records:
        part_id = (record.get("part_id") or "").upper()
        file_name = os.path.splitext(record.get("file_name") or "")[0].upper()
        if stem_upper and (stem_upper in part_id or part_id in stem_upper):
            return record
        if stem_upper and file_name and (stem_upper in file_name or file_name in stem_upper):
            return record

    return None


def _placeholder_record(path: str) -> Dict[str, Any]:
    stem = os.path.splitext(os.path.basename(path))[0]
    return {
        "part_id": stem,
        "file_name": os.path.basename(path),
        "file_path": path,
        "material": "UNSPECIFIED",
        "category": "Unclassified",
        "family": None,
        "shape_family": None,
        "manufacturing_process": None,
        "reuse_candidate": None,
        "sheet_metal": {},
        "dimensions_in": {},
        "holes": {},
        "body": {},
        "config_variants": [],
        "rag_text": f"No metadata record could be matched to reference file {os.path.basename(path)}.",
        "_unmatched": True,
    }


def rank_records(
    features: GeometryFeatures, records: List[Dict[str, Any]], top_k: int = 5
) -> List[Tuple[Dict[str, Any], float]]:
    """Compare `features` (parsed from the uploaded WRL) against every WRL
    file stored in config.WRL_FILES_DIR, returning the top_k matches as
    (metadata_record, similarity_pct) pairs, sorted descending."""
    stored_paths = list_stored_wrl_paths()

    scored: List[Tuple[Dict[str, Any], float]] = []
    for path in stored_paths:
        ref_features = _load_features(path)
        if ref_features is None:
            continue

        score = compare_features(features, ref_features)
        stem = os.path.splitext(os.path.basename(path))[0]
        record = _match_record(stem, records) or _placeholder_record(path)
        scored.append((record, score))

    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[:top_k]
