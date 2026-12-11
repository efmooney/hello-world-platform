import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    // `npm run dev` talks to `wrangler dev` / `pywrangler dev` running the API locally
    proxy: { "/api": "http://localhost:8787" },
  },
});
