import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The proxy forwards every request that starts with /api to the Python API (api.py on port 8001).
// So the React code can simply call fetch("/api/ask") with no CORS setup.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8001" },
  },
});
