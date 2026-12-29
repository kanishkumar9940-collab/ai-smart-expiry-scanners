import { readFileSync } from "node:fs";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const httpsPfxPath = process.env.LOCAL_HTTPS_PFX;
const httpsPassphrase = process.env.LOCAL_HTTPS_PASSPHRASE;
if (Boolean(httpsPfxPath) !== Boolean(httpsPassphrase)) {
  throw new Error("LOCAL_HTTPS_PFX and LOCAL_HTTPS_PASSPHRASE must be set together.");
}

const localHttps = httpsPfxPath && httpsPassphrase
  ? { pfx: readFileSync(httpsPfxPath), passphrase: httpsPassphrase }
  : undefined;

const apiProxy = {
  "/api": {
    target: "http://127.0.0.1:8010",
    changeOrigin: true,
    xfwd: true,
  },
};

const allowedHosts = ["localhost", "127.0.0.1"];

export default defineConfig({
  plugins: [react()],
  build: {
    sourcemap: false,
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    allowedHosts,
    proxy: apiProxy,
  },
  preview: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    allowedHosts,
    ...(localHttps ? { https: localHttps } : {}),
    proxy: apiProxy,
  },
});
