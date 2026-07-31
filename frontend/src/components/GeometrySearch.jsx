import { useRef, useState } from "react";
import { searchGeometry, extractErrorMessage } from "../api.js";
import ResultCard from "./ResultCard.jsx";

export default function GeometrySearch({ onOpenPart }) {
  const [file, setFile] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [response, setResponse] = useState(null);
  const inputRef = useRef(null);

  const pickFile = (f) => {
    if (!f) return;
    if (!/\.(wrl|vrml)$/i.test(f.name)) {
      setError("Please upload a .wrl or .vrml file.");
      return;
    }
    setError("");
    setResponse(null);
    setFile(f);
  };

  const runSearch = async () => {
    if (!file) return;
    setLoading(true);
    setError("");
    setResponse(null);
    try {
      const data = await searchGeometry(file);
      setResponse(data);
    } catch (e) {
      setError(extractErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="geometry-panel">
      <div
        className={`dropzone ${dragOver ? "dropzone-active" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          pickFile(e.dataTransfer.files?.[0]);
        }}
        onClick={() => inputRef.current?.click()}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".wrl,.vrml"
          style={{ display: "none" }}
          onChange={(e) => pickFile(e.target.files?.[0])}
        />
        {response?.uploaded_thumbnail_base64 ? (
          <img
            src={`data:image/png;base64,${response.uploaded_thumbnail_base64}`}
            alt="Uploaded geometry preview"
            className="upload-thumb-img"
          />
        ) : (
          <div className="dropzone-icon">📐</div>
        )}
        {file ? (
          <p>
            <b>{file.name}</b> selected — {(file.size / 1024).toFixed(1)} KB
          </p>
        ) : (
          <>
            <p>Drag & drop a WRL (VRML) file here, or click to browse.</p>
            <p className="hint">
              Geometry is compared against the repository by bounding box, vertex count, and face
              count — orientation-independent.
            </p>
          </>
        )}
      </div>

      <div className="geometry-actions">
        <button className="btn btn-primary" onClick={runSearch} disabled={!file || loading}>
          {loading ? "Analyzing geometry…" : "Find similar CAD models"}
        </button>
        {file && (
          <button
            className="btn btn-outline"
            onClick={() => {
              setFile(null);
              setResponse(null);
              setError("");
            }}
            disabled={loading}
          >
            Clear
          </button>
        )}
      </div>

      {error && <div className="banner banner-error">{error}</div>}

      {response && (
        <>
          {response.warnings?.length > 0 && (
            <div className="banner banner-info">{response.warnings.join(" ")}</div>
          )}

          <div className="parsed-features">
            <h4>Extracted geometry</h4>
            <div className="feature-chips">
              <span className="chip chip-static">
                Vertices: {response.parsed_features.vertex_count}
              </span>
              <span className="chip chip-static">Faces: {response.parsed_features.face_count}</span>
              <span className="chip chip-static">
                Bounding box (in): {response.parsed_features.bbox_in_sorted?.join(" × ")}
              </span>
              <span className="chip chip-static">
                Diagonal: {response.parsed_features.diagonal_in} in
              </span>
            </div>
          </div>

          <div className="chat-bubble">
            <div className="chat-role">Assistant</div>
            <div className="chat-text">{response.assistant_message}</div>
          </div>

          <div className="results-grid">
            {response.results.map((r) => (
              <ResultCard key={r.part.part_id} result={r} onOpenPart={onOpenPart} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
