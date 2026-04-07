import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  esbuild: {
    jsx: "automatic",
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    include: ["**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      reporter: ["text", "json-summary"],
      include: ["app/**/*.{ts,tsx}", "components/**/*.{ts,tsx}", "lib/**/*.ts"],
      exclude: [
        "**/*.test.{ts,tsx}",
        "**/next.config.ts",
        "**/vitest.setup.ts",
        "**/vitest.config.ts",
        "**/lib/mkgrag-types.ts",
      ],
      thresholds: {
        lines: 99,
        statements: 99,
        functions: 99,
        // Bolt routes + merge helpers use heavy optional chaining; keep lines/functions strict.
        branches: 95,
      },
    },
  },
  resolve: {
    alias: { "@": path.resolve(__dirname, "./") },
  },
});
