// App: picks which page to show from the URL hash, so each team gets its own link:
//   http://localhost:5173/#/ingest  -> employees who upload documents
//   http://localhost:5173/#/ask     -> employees who ask questions
//
// JS / React concepts used:
//   useState    -> a value React remembers; changing it redraws the component
//   useEffect   -> run code after the component appears (here: listen for URL changes)
//   cleanup     -> the function returned from useEffect removes the listener when not needed
import { useEffect, useState } from "react";
import IngestPage from "./pages/IngestPage.jsx";
import AskPage from "./pages/AskPage.jsx";

// Read "#/ingest" -> "ingest". Anything else falls back to "ask".
function currentPage() {
  return window.location.hash === "#/ingest" ? "ingest" : "ask";
}

export default function App() {
  const [page, setPage] = useState(currentPage());

  useEffect(() => {
    const onHashChange = () => setPage(currentPage());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []); // [] = run once, when App first appears

  return (
    <div className="app">
      <header className="topbar">
        <h1>Knowledge Base System</h1>
        <nav>
          {/* className changes when the link is the current page, so CSS can highlight it */}
          <a href="#/ask" className={page === "ask" ? "active" : ""}>Ask</a>
          <a href="#/ingest" className={page === "ingest" ? "active" : ""}>Upload documents</a>
        </nav>
      </header>

      {/* Conditional rendering: show one page or the other */}
      {page === "ingest" ? <IngestPage /> : <AskPage />}
    </div>
  );
}
