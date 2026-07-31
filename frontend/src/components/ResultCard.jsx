import { useState } from "react";
import { downloadPartUrl, partThumbnailUrl } from "../api.js";

function scoreClass(pct) {
  if (pct >= 80) return "score-high";
  if (pct >= 50) return "score-mid";
  return "score-low";
}

function Thumbnail({ partId, thumbnailUrl }) {
  const [failed, setFailed] = useState(false);
  const showImage = thumbnailUrl && !failed;

  return (
    <div className="thumb-box">
      {showImage ? (
        <img
          src={partThumbnailUrl(partId)}
          alt={`${partId} preview`}
          className="thumb-img"
          onError={() => setFailed(true)}
        />
      ) : (
        <span className="thumb-placeholder">▢</span>
      )}
    </div>
  );
}

export default function ResultCard({ result, onOpenPart }) {
  const { part, similarity_pct } = result;
  const sm = part.sheet_metal || {};
  const dims = part.dimensions_in || {};
  const holes = part.holes || {};
  const variants = part.config_variants || [];
  const lengths = [...new Set(variants.map((v) => v.length_in).filter((v) => v != null))].sort(
    (a, b) => a - b
  );

  return (
    <div className="result-card">
      <div className="result-card-top">
        <Thumbnail partId={part.part_id} thumbnailUrl={part.thumbnail_url} />
        <div className={`score-badge ${scoreClass(similarity_pct)}`}>
          {similarity_pct.toFixed(1)}%
        </div>
        <div className="result-title">
          <h3>{part.part_id}</h3>
          <span className="result-subtitle">
            {part.category} · {part.family}
          </span>
        </div>
      </div>

      <div className="result-grid">
        <div>
          <span className="label">Material</span>
          <span className="value">{part.material || "—"}</span>
        </div>
        <div>
          <span className="label">Gauge / Thickness</span>
          <span className="value">
            {sm.gauge ? `${sm.gauge} GA` : "—"} {sm.thickness_in ? `(${sm.thickness_in} in)` : ""}
          </span>
        </div>
        <div>
          <span className="label">Dimensions (in)</span>
          <span className="value">
            {dims.width ?? "—"} × {dims.height ?? "—"} × {dims.depth ?? "—"}
          </span>
        </div>
        <div>
          <span className="label">Holes</span>
          <span className="value">
            {holes.count ?? 0} {holes.common_diameter_in ? `(⌀ ${holes.common_diameter_in} in)` : ""}
          </span>
        </div>
        {lengths.length > 1 && (
          <div className="span-2">
            <span className="label">Available length variants (in)</span>
            <span className="value">{lengths.join(", ")}</span>
          </div>
        )}
        <div className="span-2">
          <span className="label">File location</span>
          <span className="value mono">{part.file_path || "—"}</span>
        </div>
      </div>

      <div className="result-actions">
        <button className="btn btn-secondary" onClick={() => onOpenPart(part.part_id)}>
          View details
        </button>
        <a className="btn btn-outline" href={downloadPartUrl(part.part_id)} target="_blank" rel="noreferrer">
          Open / Download
        </a>
      </div>
    </div>
  );
}
