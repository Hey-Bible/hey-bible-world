import { defineConfig } from 'vite';

// The viewer is a static site: `npm run viewer:build` writes viewer/dist/, which Cloudflare serves
// as static assets (see wrangler.jsonc). Runtime data comes from public/data/ (npm run viewer:data).
export default defineConfig({
  base: './',
  build: { outDir: 'dist', emptyOutDir: true, target: 'es2022', chunkSizeWarningLimit: 1000 },
  server: { port: 5173 },
});
