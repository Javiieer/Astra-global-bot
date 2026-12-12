/**
 * Cliente del panel hacia el supervisor del laboratorio (lab_server.py).
 * Expone endpoints REST para consultar estado y arrancar/detener servicios.
 * Lee el puerto del supervisor de ports.json (única fuente de puertos).
 */

export type ServiceName = 'mariadb' | 'tfs_login' | 'tfs_game' | 'bot_api' | 'panel' | 'lab_supervisor'

interface ServiceStatus {
  port: number
  listening: boolean
}

interface SupervisorStatus {
  ram_free_mb: number
  ram_ok: boolean
  services: Record<ServiceName, ServiceStatus>
  launcher_pid: number
}

interface StartResult {
  mariadb?: string
  tfs?: string
  bot_api?: string
}

class LauncherClient {
  private baseUrl: string

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl ?? '/supervisor'
  }

  async status(): Promise<SupervisorStatus> {
    const res = await fetch(`${this.baseUrl}/status`, { signal: AbortSignal.timeout(3000) })
    if (!res.ok) throw new Error(`Supervisor HTTP ${res.status}`)
    return res.json()
  }

  async start(): Promise<StartResult> {
    const res = await fetch(`${this.baseUrl}/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(30000),
    })
    if (!res.ok) throw new Error(`Supervisor HTTP ${res.status}`)
    return res.json()
  }

  async stop(): Promise<{ status: string }> {
    const res = await fetch(`${this.baseUrl}/stop`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(10000),
    })
    if (!res.ok) throw new Error(`Supervisor HTTP ${res.status}`)
    return res.json()
  }
}

export const launcher = new LauncherClient()
export type { SupervisorStatus, ServiceStatus }
