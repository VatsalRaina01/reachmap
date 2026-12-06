/** @type {import('vite').UserConfigFn} */
module.exports = ({ command }) => ({
  // In production builds (`vite build`), Vite's built-in esbuild handles automatic JSX
  // without loading `@vitejs/plugin-react`'s CJS wrapper (eliminating Vite CJS deprecation warnings
  // while keeping CJS config loading in-memory for read-only directories).
  plugins: command === "serve" ? [require("@vitejs/plugin-react")()] : [],
  esbuild: {
    jsx: "automatic",
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
