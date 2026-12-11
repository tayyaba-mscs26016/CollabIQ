import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// The dev server forwards /api to the FastAPI backend, so the browser only ever talks to one address.
// The Windows launcher (start-collabiq.bat) sets TV_API_PORT and TV_WEB_PORT.
// host: true lets teammates on the same WiFi open http://<your-laptop-ip>:<port>.
const apiPort = process.env.TV_API_PORT || '8799';
const webPort = process.env.TV_WEB_PORT;

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: webPort ? Number(webPort) : 5299,
    strictPort: Boolean(webPort),
    proxy: {
      '/api': `http://127.0.0.1:${apiPort}`,
    },
  },
});
