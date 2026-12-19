/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The backend (FastAPI) runs on 127.0.0.1:8000. During development, Vite forwards
// API and WebSocket requests to it, so the browser only ever talks to one origin.
const BACKEND = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': BACKEND,
      '/health': BACKEND,
      '/ws': { target: BACKEND, ws: true },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    // One jsdom per worker instead of one per test file; each file still runs in its own
    // fresh context, so tests stay isolated
    pool: 'vmThreads',
  },
})
