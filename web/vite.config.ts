import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the React app runs on :5174 and forwards /api to FastAPI on :8000.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: { "/api": "http://localhost:8000" },
  },
});
