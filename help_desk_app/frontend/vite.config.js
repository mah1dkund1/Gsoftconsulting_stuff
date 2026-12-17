import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, anything under /api is forwarded to the FastAPI server with the /api prefix removed.
// The browser only ever talks to one origin, so the backend needs no CORS settings.
const API_TARGET = process.env.API_URL || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: API_TARGET,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  test: {
    environment: 'node',
  },
})
