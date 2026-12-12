import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { spawn } from 'node:child_process'
import { resolve } from 'node:path'

// Puerto del panel definido en ports.json del repo (5173 por defecto)
const PANEL_PORT = 5173
// Puerto del backend API del bot definido en ports.json del repo (8091)
const BOT_API_PORT = 8091
// Puerto del supervisor del laboratorio definido en ports.json del repo (8092)
const SUPERVISOR_PORT = 8092

export default defineConfig({
  plugins: [react(), {
    name: 'astra-local-upgrade',
    async configureServer(server) {
      // A running 8091 may still be serving the previous version. Use a
      // loopback helper for the prompt and dashboard until Vite shuts down.
      const check = await fetch('http://127.0.0.1:8091/api/bot/nvidia',
        { signal: AbortSignal.timeout(1500) }).catch(() => null)
      if (check?.status !== 404) return
      const child = spawn('python', ['-B', '-m', 'bot.panel_upgrade'], {
        cwd: resolve(__dirname, '..'), windowsHide: true, stdio: ['pipe','pipe','inherit']
      })
      child.on('error', () => server.config.logger.error('No se pudo iniciar el puente local'))
      server.httpServer?.once('close', () => child.stdin.end())
      const port = await new Promise<number>((done) => {
        const timer = setTimeout(() => done(0), 5000)
        child.stdout.once('data', data => { clearTimeout(timer); done(Number(data.toString().trim())) })
        child.once('exit', () => { clearTimeout(timer); done(0) })
      })
      if (!port || !server.config.server.proxy) { child.stdin.end(); return }
      const endpoint = 'http://127.0.0.1:' + port
      const proxy = server.config.server.proxy
      const original = proxy['/api']
      delete proxy['/api']
      proxy['^/api/bot/(nvidia|overview)$'] = {
        target:endpoint, changeOrigin:true,
        bypass: () => child.exitCode === null && !child.signalCode ? undefined : false,
      }
      proxy['/api'] = original
      child.once('exit', () => { delete proxy['^/api/bot/(nvidia|overview)$'] })
    }
  }],
  build: { copyPublicDir: false },
  server: {
    host: '127.0.0.1',
    cors: false,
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
