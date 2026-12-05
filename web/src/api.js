// All calls to the Python API live here, so the pages don't repeat fetch code.
//
// JS concepts used:
//   async / await   -> wait for a network request without freezing the page
//   fetch()         -> the browser's built-in function for HTTP requests
//   throw new Error -> stop and report a problem; the caller catches it with try / catch

// Shared helper: if the server answered with an error status (400, 500, ...),
// read its message and throw it, so every page handles errors the same way.
async function handleResponse(response) {
  const body = await response.json().catch(() => null); // body may be empty or not JSON
  if (!response.ok) {
    // FastAPI puts the error text in "detail"
    const message = typeof body?.detail === "string" ? body.detail : `Request failed (${response.status})`;
    throw new Error(message);
  }
  return body;
}

// GET /api/documents -> [{ filename, chunks, uploaded_by }, ...]
export async function getDocuments() {
  const response = await fetch("/api/documents");
  return handleResponse(response);
}

// POST /api/ingest with the file. FormData is how browsers send files (multipart/form-data).
// strategy: "auto" | "fixed" | "section"
export async function uploadDocument(file, uploadedBy, strategy) {
  const form = new FormData();
  form.append("file", file);
  form.append("uploaded_by", uploadedBy);
  form.append("strategy", strategy);

  const response = await fetch("/api/ingest", { method: "POST", body: form });
  return handleResponse(response);
}

// GET /api/models -> { models: ["gemini-...", ...], default: "gemini-..." }
export async function getModels() {
  const response = await fetch("/api/models");
  return handleResponse(response);
}

// POST /api/ask with JSON -> { answer, sources, model }
export async function askQuestion(sessionId, question, model) {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, question: question, model: model }),
  });
  return handleResponse(response);
}
