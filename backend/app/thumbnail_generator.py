"""
thumbnail_generator.py
-----------------------
Renders a small isometric preview PNG directly from parsed WRL vertices +
faces -- no external CAD viewer, no rendering engine, no dependency on the
original CAD software. Used for:
  - the file a user uploads in Geometry Search
  - every suggested/matched part, rendered from its reference file in
    app.config.WRL_FILES_DIR and cached to disk after the first render

Deliberately simple (matplotlib's mplot3d, shaded polygons from the parsed
face list) -- this is a recognition-aid thumbnail, not a production render.
"""

import io
from typing import List, Tuple

import matplotlib

matplotlib.use("Agg")  # headless -- no display server needed
import matplotlib.pyplot as plt  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

NAVY = "#0B2E4F"
TEAL = "#1C7293"
EDGE = "#0B2E4F"


def render_thumbnail(
    vertices: List[Tuple[float, float, float]],
    faces: List[List[int]],
    size_px: int = 320,
    face_color: str = TEAL,
    edge_color: str = EDGE,
) -> bytes:
    """Render an isometric-ish shaded thumbnail and return PNG bytes.
    Falls back to a point cloud if no face/coordIndex data was parsed."""
    if not vertices:
        raise ValueError("No vertices to render.")

    fig = plt.figure(figsize=(size_px / 100, size_px / 100), dpi=100)
    ax = fig.add_subplot(111, projection="3d")
    fig.patch.set_alpha(0.0)
    ax.set_axis_off()

    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]

    rendered_any_face = False
    if faces:
        polys = []
        n = len(vertices)
        for face in faces:
            poly = [vertices[i] for i in face if 0 <= i < n]
            if len(poly) >= 3:
                polys.append(poly)
        if polys:
            collection = Poly3DCollection(
                polys, facecolor=face_color, edgecolor=edge_color, linewidths=0.4, alpha=0.95
            )
            ax.add_collection3d(collection)
            rendered_any_face = True

    if not rendered_any_face:
        # No usable face data -- fall back to a point cloud so there's still
        # *something* recognizable rather than a blank image.
        ax.scatter(xs, ys, zs, color=edge_color, s=3)

    max_range = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1e-6) / 2
    mid_x, mid_y, mid_z = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2
    ax.set_xlim(mid_x - max_range, mid_x + max_range)
    ax.set_ylim(mid_y - max_range, mid_y + max_range)
    ax.set_zlim(mid_z - max_range, mid_z + max_range)

    ax.view_init(elev=22, azim=45)
    try:
        ax.set_box_aspect((1, 1, 1))
    except AttributeError:
        pass  # older matplotlib without set_box_aspect -- still renders, just not perfectly cubic

    buf = io.BytesIO()
    plt.savefig(buf, format="png", transparent=True, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    buf.seek(0)
    return buf.read()
