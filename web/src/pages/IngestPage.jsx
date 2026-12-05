// Ingest page: employees upload .pdf / .md / .txt files and see what is already indexed.
//
// JS / React concepts used:
//   several useState values  -> file, name, status message, list of documents
//   useEffect                -> load the document list once when the page opens
//   event handlers           -> onChange (input changed), onSubmit (form sent)
//   event.preventDefault()   -> stop the browser's default full-page reload on submit
//   try / catch / finally    -> handle success, errors, and "always do this at the end"
//   array.map()              -> turn an array of data into an array of table rows
//   object lookup            -> STRATEGY_HELP[strategy] picks the help text for the chosen option
import { useEffect, useState } from "react";
import { getDocuments, uploadDocument } from "../api.js";

// Help text shown under the dropdown. An object maps each option value to its description.
const STRATEGY_HELP = {
  auto: "Section-based for Markdown and PDFs with a table of contents, fixed size otherwise.",
  section: "One chunk per section (Markdown headings or PDF bookmarks). Best for structured documents.",
  fixed: "Equal 200-word pieces with 50 words of overlap. Works for any document, ignores structure.",
};

export default function IngestPage() {
  const [file, setFile] = useState(null);         // the chosen File object, or null
  const [name, setName] = useState("");           // who is uploading
  const [strategy, setStrategy] = useState("auto"); // chunking strategy
  const [documents, setDocuments] = useState([]); // list shown in the table
  const [busy, setBusy] = useState(false);        // true while uploading -> disables the button
  const [message, setMessage] = useState(null);   // { type: "ok" | "error", text: "..." }

  // Load the list from the server. Used on page open and after each upload.
  async function loadDocuments() {
    try {
      setDocuments(await getDocuments());
    } catch (error) {
      setMessage({ type: "error", text: error.message });
    }
  }

  useEffect(() => {
    loadDocuments();
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!file) return; // nothing chosen yet

    setBusy(true);
    setMessage(null);
    try {
      const result = await uploadDocument(file, name || "unknown", strategy);
      // The server may fall back to "fixed" if it finds no sections, so tell the user what really happened
      const fellBack = strategy === "section" && result.strategy !== "section";
      setMessage({
        type: fellBack ? "error" : "ok",
        text: `"${result.filename}" indexed in ${result.chunks} chunks using ${result.strategy} chunking.` +
          (fellBack ? " No sections were found, so fixed size was used instead." : ""),
      });
      setFile(null);
      event.target.reset(); // clear the file input in the form
      await loadDocuments();
    } catch (error) {
      setMessage({ type: "error", text: error.message });
    } finally {
      setBusy(false); // runs after success AND after an error
    }
  }

  return (
    <main className="page">
      <section className="card">
        <h2>Upload a document</h2>
        <p className="hint">PDF, Markdown or text. Uploading a file with the same name replaces it.</p>

        <form onSubmit={handleSubmit} className="upload-form">
          <input
            type="text"
            placeholder="Your name"
            value={name}                                   // controlled input: React holds the value
            onChange={(event) => setName(event.target.value)}
          />
          <select value={strategy} onChange={(event) => setStrategy(event.target.value)}>
            <option value="auto">Auto</option>
            <option value="section">Section-based</option>
            <option value="fixed">Fixed size</option>
          </select>
          <input
            type="file"
            accept=".pdf,.md,.txt"
            onChange={(event) => setFile(event.target.files[0] ?? null)}
          />
          <button type="submit" disabled={!file || busy}>
            {busy ? "Indexing..." : "Upload"}
          </button>
        </form>
        <p className="hint">{STRATEGY_HELP[strategy]}</p>

        {/* && = only render the message when there is one */}
        {message && <p className={`message ${message.type}`}>{message.text}</p>}
      </section>

      <section className="card">
        <h2>Indexed documents ({documents.length})</h2>
        {documents.length === 0 ? (
          <p className="hint">No documents yet.</p>
        ) : (
          <table>
            <thead>
              <tr><th>File</th><th>Chunks</th><th>Chunking</th><th>Uploaded by</th></tr>
            </thead>
            <tbody>
              {/* key helps React track each row when the list changes */}
              {documents.map((doc) => (
                <tr key={doc.filename}>
                  <td>{doc.filename}</td>
                  <td>{doc.chunks}</td>
                  <td>{doc.strategy}</td>
                  <td>{doc.uploaded_by}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
  );
}
