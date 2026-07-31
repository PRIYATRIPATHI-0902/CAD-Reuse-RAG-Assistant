import { useEffect, useState } from "react";
import GeometrySearch from "./components/GeometrySearch.jsx";
import ChatSearch from "./components/ChatSearch.jsx";
import PartDetailModal from "./components/PartDetailModal.jsx";
import { getHealth, runIngest, extractErrorMessage } from "./api.js";

export default function App() {
  const [tab, setTab] = useState("chat");
  const [health, setHealth] = useState(null);
  const [ingesting, setIngesting] = useState(false);
  const [ingestError, setIngestError] = useState("");
  const [selectedPartId, setSelectedPartId] = useState(null);

  const refreshHealth = async () => {
    try {
      const data = await getHealth();
      setHealth(data);
    } catch (e) {
      setHealth({ status: "unreachable" });
    }
  };

  useEffect(() => {
    refreshHealth();
  }, []);

  const handleBuildIndex = async () => {
    setIngesting(true);
    setIngestError("");
    try {
      await runIngest(false);
      await refreshHealth();
    } catch (e) {
      setIngestError(extractErrorMessage(e));
    } finally {
      setIngesting(false);
    }
  };

  const indexReady = health?.index_ready;

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand">
          <div className="brand-mark">⌬</div>
          <div>
            <h1>CAD Reuse Assistant</h1>
            <p className="subtitle">Find an existing model before you draw a new one</p>
          </div>
        </div>
        <div className="header-status">
          {health?.status === "unreachable" && (
            <span className="pill pill-danger">Backend unreachable</span>
          )}
          {health && health.status !== "unreachable" && (
            <>
              <span className={`pill ${indexReady ? "pill-good" : "pill-warn"}`}>
                {indexReady ? `Index ready · ${health.record_count} parts` : "Index not built"}
              </span>
              {!indexReady && (
                <button className="btn btn-primary" onClick={handleBuildIndex} disabled={ingesting}>
                  {ingesting ? "Building index (one-time)…" : "Build index"}
                </button>
              )}
            </>
          )}
        </div>
      </header>

      {ingestError && <div className="banner banner-error">{ingestError}</div>}

      {!indexReady && health?.status !== "unreachable" && (
        <div className="banner banner-info">
          The vector index hasn't been built yet. Click <b>Build index</b> above — this embeds all
          CAD records once via Gemini and is cached to disk, so it only needs to run a single time.
        </div>
      )}

      <nav className="tabs">
        <button className={tab === "chat" ? "tab active" : "tab"} onClick={() => setTab("chat")}>
          💬 Natural Language Search
        </button>
        <button className={tab === "geometry" ? "tab active" : "tab"} onClick={() => setTab("geometry")}>
          📐 Geometry Search (WRL)
        </button>
      </nav>

      <main className="app-main">
        {tab === "chat" && (
          <ChatSearch indexReady={!!indexReady} onOpenPart={setSelectedPartId} />
        )}
        {tab === "geometry" && (
          <GeometrySearch onOpenPart={setSelectedPartId} />
        )}
      </main>

      {selectedPartId && (
        <PartDetailModal partId={selectedPartId} onClose={() => setSelectedPartId(null)} />
      )}

      <footer className="app-footer">
        Retrieval-Augmented Generation over your CAD metadata repository · FAISS + Gemini
      </footer>
    </div>
  );
}
