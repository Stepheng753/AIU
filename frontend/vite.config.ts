import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // scripts/system.sh --dev runs the backend on 3001
    proxy: {
      '/api': { target: 'http://127.0.0.1:3001', ws: true },
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
  },
})

