import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": new URL("./src", import.meta.url).pathname } },
  build: { assetsInlineLimit: 0 }, // the Content-Security-Policy refuses fonts inlined as data: URLs
  server: { port: 5174, strictPort: true, proxy: { "/api": { target: "http://localhost:8765", changeOrigin: false } } },
});
