"""
wrl_parser.py
-------------
Extracts coarse geometric features from an uploaded WRL / VRML file without
needing a full CAD kernel:
  - vertex count       (from Coordinate { point [ ... ] })
  - approx face count  (from coordIndex [ ... ], one face per -1 terminator)
  - bounding box (width/height/depth), sorted descending so orientation in
    the file doesn't affect comparison

Assumption: coordinates in the WRL file are in meters, which is the VRML
default and what SolidWorks/most CAD tools export. Values are converted to
inches to match the dataset's BoundingBox*In fields.
"""

import re
from dataclasses import dataclass, field
from typing import List, Tuple

METERS_TO_INCHES = 39.3700787

POINT_BLOCK_RE = re.compile(r"point\s*\[(.*?)\]", re.IGNORECASE | re.DOTALL)
COORD_INDEX_BLOCK_RE = re.compile(r"coordIndex\s*\[(.*?)\]", re.IGNORECASE | re.DOTALL)
FLOAT_TRIPLET_RE = re.compile(
    r"(-?\d+\.?\d*(?:[eE][+-]?\d+)?)\s*,?\s+"
    r"(-?\d+\.?\d*(?:[eE][+-]?\d+)?)\s*,?\s+"
    r"(-?\d+\.?\d*(?:[eE][+-]?\d+)?)"
)

# X3D uses XML syntax instead of classic VRML97 curly-brace syntax -- same
# .wrl/.x3d extension conventions get used for both by different CAD tools,
# so we fall back to this if the classic pattern above finds nothing.
X3D_COORDINATE_POINT_RE = re.compile(r"<Coordinate[^>]*\bpoint\s*=\s*[\"']([^\"']*)[\"']", re.IGNORECASE)
X3D_COORD_INDEX_RE = re.compile(r"<IndexedFaceSet[^>]*\bcoordIndex\s*=\s*[\"']([^\"']*)[\"']", re.IGNORECASE)


@dataclass
class GeometryFeatures:
    vertex_count: int
    face_count: int
    bbox_in: Tuple[float, float, float]  # sorted descending: (long, mid, short)
    bbox_raw_in: Tuple[float, float, float]  # (x, y, z) as-parsed
    volume_bbox_in3: float
    diagonal_in: float
    warnings: List[str] = field(default_factory=list)
    # Raw geometry (meters, original point order) -- kept alongside the
    # summary stats above so a thumbnail can be rendered without re-parsing.
    vertices_m: List[Tuple[float, float, float]] = field(default_factory=list)
    faces_idx: List[List[int]] = field(default_factory=list)


def parse_wrl_bytes(content: bytes) -> GeometryFeatures:
    # Detect encoding from a byte-order-mark rather than assuming UTF-8 --
    # some CAD tools (particularly on Windows) export WRL/X3D as UTF-16,
    # which silently produces garbled/unmatchable text if decoded as UTF-8.
    if content.startswith(b"\xff\xfe") or content.startswith(b"\xfe\xff"):
        text = content.decode("utf-16", errors="ignore")
    elif content.startswith(b"\xef\xbb\xbf"):
        text = content.decode("utf-8-sig", errors="ignore")
    else:
        try:
            text = content.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            # Not valid UTF-8 and no BOM -- try UTF-16 (common export quirk
            # without a BOM), then fall back to latin-1 which never raises.
            try:
                text = content.decode("utf-16", errors="strict")
            except UnicodeDecodeError:
                text = content.decode("latin-1", errors="ignore")
    return parse_wrl_text(text)


def parse_wrl_text(text: str) -> GeometryFeatures:
    warnings: List[str] = []

    point_blocks = POINT_BLOCK_RE.findall(text)
    coord_index_blocks = COORD_INDEX_BLOCK_RE.findall(text)
    is_x3d = False

    if not point_blocks:
        # Fall back to X3D's XML attribute syntax:
        # <Coordinate point="x y z x y z ..."/>  (space-separated, not comma+bracket)
        x3d_points = X3D_COORDINATE_POINT_RE.findall(text)
        if x3d_points:
            is_x3d = True
            point_blocks = x3d_points
            coord_index_blocks = X3D_COORD_INDEX_RE.findall(text)
            warnings.append("Parsed as X3D (XML) syntax rather than classic VRML97 curly-brace syntax.")

    if not point_blocks:
        preview = text.strip()[:300].replace("\n", " ")
        raise ValueError(
            "Could not find geometry data in either classic VRML97 syntax "
            "(Coordinate { point [ ... ] }) or X3D XML syntax "
            "(<Coordinate point=\"...\"/>). This file may use a different "
            "3D format, be empty/corrupted, or use an unsupported encoding. "
            f"First 300 characters as decoded: {preview!r}"
        )

    xs, ys, zs = [], [], []
    vertex_count = 0
    for block in point_blocks:
        for match in FLOAT_TRIPLET_RE.finditer(block):
            x, y, z = (float(v) for v in match.groups())
            xs.append(x)
            ys.append(y)
            zs.append(z)
            vertex_count += 1

    if vertex_count == 0:
        preview = text.strip()[:300].replace("\n", " ")
        raise ValueError(
            "Found a geometry/point block but could not parse any x y z coordinates from it. "
            f"First 300 characters as decoded: {preview!r}"
        )

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    width = (max_x - min_x) * METERS_TO_INCHES
    height = (max_y - min_y) * METERS_TO_INCHES
    depth = (max_z - min_z) * METERS_TO_INCHES
    bbox_raw = (round(width, 4), round(height, 4), round(depth, 4))
    bbox_sorted = tuple(sorted(bbox_raw, reverse=True))

    face_count = 0
    faces_idx: List[List[int]] = []
    if coord_index_blocks:
        for block in coord_index_blocks:
            current: List[int] = []
            for tok in re.findall(r"-?\d+", block):
                idx = int(tok)
                if idx == -1:
                    if current:
                        faces_idx.append(current)
                        current = []
                else:
                    current.append(idx)
            if current:  # trailing face with no terminating -1
                faces_idx.append(current)
        face_count = len(faces_idx)
    else:
        warnings.append("No coordIndex block found; face_count could not be determined and was estimated as 0.")

    volume_bbox = bbox_raw[0] * bbox_raw[1] * bbox_raw[2]
    diagonal = (bbox_raw[0] ** 2 + bbox_raw[1] ** 2 + bbox_raw[2] ** 2) ** 0.5

    if bbox_sorted[2] < 1e-6:
        warnings.append(
            "Parsed bounding box has a near-zero smallest dimension; file may be a flattened/2D export."
        )

    vertices_m = list(zip(xs, ys, zs))

    return GeometryFeatures(
        vertex_count=vertex_count,
        face_count=face_count,
        bbox_in=bbox_sorted,
        bbox_raw_in=bbox_raw,
        volume_bbox_in3=round(volume_bbox, 4),
        diagonal_in=round(diagonal, 4),
        warnings=warnings,
        vertices_m=vertices_m,
        faces_idx=faces_idx,
    )
