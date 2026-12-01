import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const api = "http://127.0.0.1:8000";

const apiProxy = {
  target: api,
  changeOrigin: true,
  bypass(req) {
    // Browser navigation / page refresh asks for HTML; serve the SPA shell instead of proxying to FastAPI.
    if (req.method === "GET" && req.headers.accept?.includes("text/html")) {
      return "/index.html";
    }
  },
};

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/health": { target: api, changeOrigin: true },
      "/auth": apiProxy,
      "/users": apiProxy,
      "/business": apiProxy,
      "/sales": apiProxy,
      "/forecast": apiProxy,
      "/inventory": apiProxy,
      "/evaluation": apiProxy,
      "/products": apiProxy,
      "/associations": apiProxy,
      "/analytics": apiProxy,
      "/agent-logs": apiProxy,
      "/simulate-disruption": apiProxy,
    },
  },
});
