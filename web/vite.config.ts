import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// Warm the Supabase origin the auth gate talks to first. Added only when
// VITE_SUPABASE_URL is set: the local backend builds without it. CORS
// fetches need `crossorigin` on the preconnect to reuse the connection.
function supabasePreconnect(): Plugin {
  let url = "";
  return {
    name: "supabase-preconnect",
    configResolved(config) {
      url = config.env.VITE_SUPABASE_URL ?? "";
    },
    transformIndexHtml() {
      return url
        ? [{ tag: "link", attrs: { rel: "preconnect", href: url, crossorigin: "" }, injectTo: "head" }]
        : [];
    },
  };
}

export default defineConfig({
  // GitHub Pages serves this project under a path (e.g. `/upv-auto/`), so
  // every built asset URL must resolve under it (platform-operations spec:
  // GitHub Pages Hosting). Local dev and `serve --demo` never set
  // `VITE_BASE_PATH`, so this stays `/` there and the `/api` proxy below is
  // unaffected.
  base: process.env.VITE_BASE_PATH ?? "/",
  // Preact (via preact/compat) stands in for React: same components and
  // hooks, 8 KB of runtime instead of 45 KB gzipped. On a slow phone the
  // week showed 26 % sooner and the sign-in form 0.2 s sooner (PLAN.md,
  // T32). The code and its types keep importing "react"; only the bundle
  // changes.
  resolve: {
    alias: [
      { find: /^react-dom\/client$/, replacement: "preact/compat/client" },
      { find: /^react-dom$/, replacement: "preact/compat" },
      { find: /^react\/jsx-runtime$/, replacement: "preact/jsx-runtime" },
      { find: /^react\/jsx-dev-runtime$/, replacement: "preact/jsx-dev-runtime" },
      { find: /^react$/, replacement: "preact/compat" },
    ],
  },
  plugins: [react(), supabasePreconnect()],
  server: {
    // The Python adapter serves the API; `python -m upv_auto serve` runs it.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  build: {
    // Modern evergreen browsers only: no legacy transforms to pay for.
    target: "es2022",
    // Explicit: the initial chunks must be discoverable from the HTML,
    // not only after the entry module parses.
    modulePreload: true,
    rollupOptions: {
      output: {
        // Preact (aliased as React) and Supabase change far less often than app code: giving
        // them stable chunk names keeps their hashed URLs (and browser
        // cache entries) alive across app-only deploys. First-load bytes
        // are unchanged — verified by measuring with and without this.
        manualChunks(id) {
          if (id.includes("node_modules/preact/") || id.includes("node_modules/react-dom") || id.includes("node_modules/react/")) {
            return "vendor-react";
          }
          if (id.includes("node_modules/@supabase/")) {
            return "vendor-supabase";
          }
          return undefined;
        },
      },
    },
  },
});
