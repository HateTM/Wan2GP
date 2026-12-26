import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "node:path";

const devTarget = process.env.WANGP_DEV_TARGET || "http://127.0.0.1:7860";

export default defineConfig({
  plugins: [react()],
  base: "./",
  build: {
    outDir: path.resolve(import.meta.dirname, "../web/spa"),
    emptyOutDir: true,
    sourcemap: false,
  },
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": {
        target: devTarget,
        changeOrigin: true,
        rewrite: (requestPath) => `/cockpit${requestPath}`,
      },
    },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts", "src/**/*.test.tsx"],
  },
});
