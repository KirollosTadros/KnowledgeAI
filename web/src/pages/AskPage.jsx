// Ask page: a chat where employees ask questions and get answers from the indexed documents.
//
// JS / React concepts used:
//   useState with an array       -> the list of chat messages
//   spread syntax [...a, b]      -> make a NEW array with one more item (never change state in place)
//   functional update            -> setMessages(prev => ...) uses the latest value safely
//   useRef                       -> keep a value (session id, scroll target) without redrawing
//   crypto.randomUUID()          -> random id so the server keeps a separate conversation per tab
//   optional chaining ?.         -> only call scrollIntoView if the element exists
//   destructuring { a, b } = obj -> pull fields out of the server's answer
import { useEffect, useRef, useState } from "react";
import { askQuestion, getModels } from "../api.js";

export default function AskPage() {
  const [messages, setMessages] = useState([]); // [{ role: "user" | "bot" | "error", text, sources }]
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [models, setModels] = useState([]); // model names for the dropdown
  const [model, setModel] = useState("");   // the chosen one ("" until the list arrives)

  const sessionId = useRef(crypto.randomUUID()); // same id for the whole visit = follow-up questions work
  const bottomRef = useRef(null);                // invisible div at the end of the chat

  // Load the model list from the server. If the chosen model is no longer in it
  // (the server drops models that turn out to be unavailable), fall back to the default.
  async function loadModels() {
    try {
      const { models, default: defaultModel } = await getModels();
      setModels(models);
      setModel((current) => (models.includes(current) ? current : defaultModel));
    } catch {
      setModels([]); // no list: the server simply uses its default model
    }
  }

  // Load the list once when the page opens.
  useEffect(() => {
    loadModels();
  }, []);

  // Every time messages change, scroll to the newest one.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSubmit(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text || busy) return;

    setMessages((prev) => [...prev, { role: "user", text }]);
    setQuestion("");
    setBusy(true);

    try {
      const result = await askQuestion(sessionId.current, text, model || null);
      setMessages((prev) => [
        ...prev,
        { role: "bot", text: result.answer, sources: result.sources, model: result.model },
      ]);
    } catch (error) {
      setMessages((prev) => [...prev, { role: "error", text: error.message }]);
      loadModels(); // the server may have removed a model that doesn't work
    } finally {
      setBusy(false);
    }
  }

  function newChat() {
    sessionId.current = crypto.randomUUID(); // server starts a fresh conversation
    setMessages([]);
  }

  return (
    <main className="page">
      <section className="card chat">
        <div className="chat-header">
          <h2>Ask the knowledge base</h2>
          <div className="chat-actions">
            {/* Only show the dropdown once the list has loaded */}
            {models.length > 0 && (
              <select
                value={model}
                onChange={(event) => setModel(event.target.value)}
                disabled={busy}
                title="If a model is busy, pick another one. The conversation continues."
              >
                {models.map((name) => (
                  <option key={name} value={name}>{name}</option>
                ))}
              </select>
            )}
            <button className="secondary" onClick={newChat} disabled={busy}>New chat</button>
          </div>
        </div>

        <div className="messages">
          {messages.length === 0 && (
            <p className="hint">Ask anything covered by the uploaded documents, e.g. "How many leave days do I get?"</p>
          )}

          {/* index is fine as key here: messages are only ever added at the end */}
          {messages.map((msg, index) => (
            <div key={index} className={`bubble ${msg.role}`}>
              <p>{msg.text}</p>
              {msg.sources?.length > 0 && (
                <p className="sources">Searched: {msg.sources.join(", ")}</p>
              )}
              {msg.model && <p className="sources">Answered by {msg.model}</p>}
            </div>
          ))}

          {busy && <div className="bubble bot thinking">Searching documents...</div>}
          <div ref={bottomRef} />
        </div>

        <form onSubmit={handleSubmit} className="ask-form">
          <input
            type="text"
            placeholder="Type your question..."
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            disabled={busy}
            autoFocus
          />
          <button type="submit" disabled={busy || !question.trim()}>Ask</button>
        </form>
      </section>
    </main>
  );
}
