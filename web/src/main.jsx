// Entry point: React takes over the <div id="root"> from index.html and draws <App /> inside it.
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(<App />);
