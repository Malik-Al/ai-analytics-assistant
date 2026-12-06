import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // dev only: the browser calls /api on the Vite server, Vite forwards it to FastAPI
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
