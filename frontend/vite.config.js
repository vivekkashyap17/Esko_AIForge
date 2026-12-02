import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// /api is proxied to the FastAPI backend (ARCHITECTURE.md §5).
// `npm run dev:mock` (mode "mock", see .env.mock) serves everything from src/mocks/ instead.
const backend = { '/api': { target: 'http://localhost:8000', changeOrigin: true } }

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy: backend },
  preview: { port: 4173, proxy: backend },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.js'],
    css: false,
    include: ['src/**/*.test.{js,jsx}'],
    env: { VITE_USE_MOCKS: '1' }, // tests run on src/mocks via src/mockApi.js
  },
})
