import { useRef, useState } from "react";
import { sendChat, extractErrorMessage } from "../api.js";
import ResultCard from "./ResultCard.jsx";

const EXAMPLES = [
  "I need a 40-inch stiffener made of SS304 with 18 GA thickness.",
  "Looking for an aluminum mounting bracket around 30 inches long.",
  "Do we have a galvanized steel channel with 8 holes already?",
];

export default function ChatSearch({ indexReady, onOpenPart }) {
  const [messages, setMessages] = useState([]); // {role, content, results?}
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const listRef = useRef(null);

  const scrollToBottom = () => {
    requestAnimationFrame(() => {
      listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
    });
  };

  const send = async (text) => {
    const query = (text ?? input).trim();
    if (!query || loading) return;
    if (!indexReady) {
      setError("Build the vector index first (see banner above).");
      return;
    }

    setError("");
    const history = messages.map((m) => ({ role: m.role, content: m.content }));
    const userMsg = { role: "user", content: query };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);
    scrollToBottom();

    try {
      const data = await sendChat(query, history, 5);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.assistant_message, results: data.results },
      ]);
    } catch (e) {
      setError(extractErrorMessage(e));
    } finally {
      setLoading(false);
      scrollToBottom();
    }
  };

  return (
    <div className="chat-panel">
      {messages.length === 0 && (
        <div className="chat-empty">
          <p>Describe the component you need in plain English.</p>
          <div className="example-chips">
            {EXAMPLES.map((ex) => (
              <button key={ex} className="chip" onClick={() => send(ex)}>
                {ex}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="chat-list" ref={listRef}>
        {messages.map((m, i) => (
          <div key={i} className={`chat-turn chat-turn-${m.role}`}>
            <div className="chat-bubble">
              <div className="chat-role">{m.role === "user" ? "You" : "Assistant"}</div>
              <div className="chat-text">{m.content}</div>
            </div>
            {m.results?.length > 0 && (
              <div className="results-grid">
                {m.results.map((r) => (
                  <ResultCard key={r.part.part_id} result={r} onOpenPart={onOpenPart} />
                ))}
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div className="chat-turn chat-turn-assistant">
            <div className="chat-bubble chat-bubble-loading">
              <div className="chat-role">Assistant</div>
              <div className="chat-text typing">Searching the repository…</div>
            </div>
          </div>
        )}
      </div>

      {error && <div className="banner banner-error">{error}</div>}

      <form
        className="chat-input-row"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <input
          type="text"
          placeholder="e.g. I need a 40-inch stiffener made of SS304 with 18 GA thickness."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={loading}
        />
        <button className="btn btn-primary" type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
