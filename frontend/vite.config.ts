import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
  },
  test: {
    environment: "jsdom",
    environmentOptions: {
      jsdom: { url: "http://localhost:5173" },
    },
    setupFiles: ["./src/test/setup.ts"],
    clearMocks: true,
    // The component tests run against the offline mock API.
    env: { VITE_USE_MOCK: "true" },
  },
});
