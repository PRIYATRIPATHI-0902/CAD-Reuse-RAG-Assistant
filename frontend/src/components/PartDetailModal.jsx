import { useEffect, useState } from "react";
import { getPart, downloadPartUrl, partThumbnailUrl, extractErrorMessage } from "../api.js";

export default function PartDetailModal({ partId, onClose }) {
  const [part, setPart] = useState(null);
  const [error, setError] = useState("");
  const [thumbFailed, setThumbFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setPart(null);
    setError("");
    setThumbFailed(false);
    getPart(partId)
      .then((data) => {
        if (!cancelled) setPart(data.part);
      })
      .catch((e) => {
        if (!cancelled) setError(extractErrorMessage(e));
      });
    return () => {
      cancelled = true;
    };
  }, [partId]);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>{partId}</h2>
          <button className="modal-close" onClick={onClose}>
            ×
          </button>
        </div>

        {error && <div className="banner banner-error">{error}</div>}

        {!part && !error && <p>Loading…</p>}

        {part && (
          <div className="modal-body">
            {part.thumbnail_url && !thumbFailed ? (
              <img
                src={partThumbnailUrl(partId)}
                alt={`${partId} preview`}
                className="modal-thumb-img"
                onError={() => setThumbFailed(true)}
              />
            ) : (
              <div className="modal-thumb-placeholder">
                <span>▢</span>
                <p>No reference geometry file found for this part</p>
              </div>
            )}

            <section>
              <h4>Classification</h4>
              <dl>
                <dt>Category</dt>
                <dd>{part.category}</dd>
                <dt>Family</dt>
                <dd>{part.family}</dd>
                <dt>Shape family</dt>
                <dd>{part.shape_family}</dd>
                <dt>Manufacturing process</dt>
                <dd>{part.manufacturing_process}</dd>
                <dt>Reuse candidate</dt>
                <dd>{part.reuse_candidate ? "Yes" : "No"}</dd>
              </dl>
            </section>

            <section>
              <h4>Material &amp; Sheet Metal</h4>
              <dl>
                <dt>Material</dt>
                <dd>{part.material}</dd>
                <dt>Gauge</dt>
                <dd>{part.sheet_metal?.gauge ?? "—"}</dd>
                <dt>Thickness</dt>
                <dd>
                  {part.sheet_metal?.thickness_in ?? "—"} in / {part.sheet_metal?.thickness_mm ?? "—"} mm
                </dd>
                <dt>Bend radius</dt>
                <dd>{part.sheet_metal?.bend_radius_in ?? "—"} in</dd>
                <dt>K-factor</dt>
                <dd>{part.sheet_metal?.k_factor ?? "—"}</dd>
              </dl>
            </section>

            <section>
              <h4>Geometry</h4>
              <dl>
                <dt>Bounding box (in)</dt>
                <dd>
                  {part.dimensions_in?.width} × {part.dimensions_in?.height} × {part.dimensions_in?.depth}
                </dd>
                <dt>Mass</dt>
                <dd>{part.mass_grams} g</dd>
                <dt>Holes</dt>
                <dd>
                  {part.holes?.count} total, {part.holes?.through_hole_count} through
                  {part.holes?.common_diameter_in ? ` (⌀ ${part.holes.common_diameter_in} in)` : ""}
                </dd>
                <dt>Faces / Edges / Vertices</dt>
                <dd>
                  {part.body?.face_count_approx} / {part.body?.edge_count_approx} /{" "}
                  {part.body?.vertex_count_approx}
                </dd>
              </dl>
            </section>

            {part.config_variants?.length > 0 && (
              <section>
                <h4>Configuration variants</h4>
                <table className="variant-table">
                  <thead>
                    <tr>
                      <th>Config</th>
                      <th>Description</th>
                      <th>Length (in)</th>
                      <th>Active</th>
                    </tr>
                  </thead>
                  <tbody>
                    {part.config_variants.map((v) => (
                      <tr key={v.config_name}>
                        <td>{v.config_name}</td>
                        <td>{v.description}</td>
                        <td>{v.length_in ?? "—"}</td>
                        <td>{v.is_active ? "✓" : ""}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            )}

            <section>
              <h4>Source file</h4>
              <p className="mono">{part.file_path}</p>
              <p>
                Last saved: {part.last_saved} by {part.author}
              </p>
            </section>

            <section>
              <h4>RAG summary</h4>
              <p>{part.rag_text}</p>
            </section>

            <div className="modal-actions">
              <a className="btn btn-primary" href={downloadPartUrl(partId)} target="_blank" rel="noreferrer">
                Open / Download source file
              </a>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
