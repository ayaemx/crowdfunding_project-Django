import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"

export default defineConfig({
  plugins: [react()],
  // In production Django serves the build from /static/, on the same origin as the API.
  base: process.env.NODE_ENV === "production" ? "/static/" : "/",
  build: { sourcemap: false, assetsInlineLimit: 0 },
  server: {
    port: 5173,
    // Same-origin in development too, so session cookies and CSRF work exactly as in production.
    proxy: { "/api": "http://localhost:8000", "/media": "http://localhost:8000", "/admin": "http://localhost:8000" },
  },
  test: { environment: "jsdom", setupFiles: ["./src/test-setup.js"], css: false },
})
