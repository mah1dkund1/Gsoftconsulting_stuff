import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, API calls are forwarded to the FastAPI server, so the backend needs no CORS settings.
const API_TARGET = process.env.API_URL || 'http://127.0.0.1:8001'

export default defineConfig({
  plugins: [react()],
  // the API serves this folder, see app/main.py
  build: { outDir: '../static', emptyOutDir: true },
  server: {
    port: 5174,
    proxy: { '/extract': API_TARGET, '/health': API_TARGET },
  },
  test: { environment: 'node' },
})
