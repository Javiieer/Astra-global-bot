import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Puerto del panel definido en ports.json del repo (5173 por defecto)
const PANEL_PORT = 5173
// Puerto del backend API del bot definido en ports.json del repo (8091)
const BOT_API_PORT = 8091
// Puerto del supervisor del laboratorio definido en ports.json del repo (8092)
const SUPERVISOR_PORT = 8092

export default defineConfig({
  plugins: [react()],
  server: {
    port: PANEL_PORT,
    strictPort: true,
    // Proxy mismo-origen: el panel llama a /api/bot/* y /supervisor/* y Vite los reenvía
    // al backend y al supervisor en el mismo origen, evitando CORS abierto.
    proxy: {
      '/api': {
        target: `http://127.0.0.1:${BOT_API_PORT}`,
        changeOrigin: true,
        secure: false,
      },
      '/supervisor': {
        target: `http://127.0.0.1:${SUPERVISOR_PORT}`,
        changeOrigin: true,
        secure: false,
      },
    },
  },
})
