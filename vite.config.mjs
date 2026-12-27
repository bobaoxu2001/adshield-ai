import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) return undefined;
          if (id.includes("/d3-") || id.includes("/victory-vendor/")) return "chart-scales";
          if (id.includes("/recharts/")) return "charts";
          if (id.includes("@phosphor-icons")) return "icons";
          return undefined;
        },
      },
    },
  },
  optimizeDeps: {
    include: ["react", "react-dom/client"],
  },
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
    warmup: {
      clientFiles: ["./src/main.jsx"],
    },
  },
  preview: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  plugins: [react()],
});
