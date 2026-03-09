import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Docker: BACKEND=backend  |  local dev: BACKEND=localhost
const BACKEND = process.env.VITE_BACKEND_HOST ?? 'localhost'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 3000,
    proxy: {
      '/api': {
        target: `http://${BACKEND}:8001`,
        changeOrigin: true,
      },
      '/ws': {
        target: `ws://${BACKEND}:8001`,
        ws: true,
      },
    },
  },
})
