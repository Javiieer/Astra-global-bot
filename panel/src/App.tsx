import { AstraScene } from './AstraScene'
import { QuestCatalog } from './QuestCatalog'
import { useCallback, useEffect, useState } from 'react'
import './field-console.css'
import './astra-viewer.css'
import { type SupervisorStatus } from './launcher'

const prefix = import.meta.env.BASE_URL === '/panel/' ? '/panel' : ''
const API_BASE = prefix + '/api'
const SUPERVISOR_BASE = prefix + '/supervisor'

interface LabServiceRow {
  name: string
  port: number
  listening: boolean
  label: string
}

interface TelemetryView {
  x: number | null
  y: number | null
  z: number | null        // z es el piso
  floor: number | null
  stale: boolean
  updated_at: number | null
  status: 'sin_datos' | 'activa' | 'desactualizada'
}

export default function App() {
  const [telemetry, setTelemetry] = useState<TelemetryView>({
    x: null,
    y: null,
    z: null,
    floor: null,
    stale: true,
    updated_at: null,
    status: 'sin_datos',
  })

  // Estado del laboratorio (supervisor Python -> servicios del lab)
  const [labStatus, setLabStatus] = useState<SupervisorStatus | null>(null)
  const [labMessage, setLabMessage] = useState<string | null>(null)

  const serviceRows = useCallback((): LabServiceRow[] => {
    if (!labStatus) return []
    const labels: Record<string, string> = {
      mariadb: 'MariaDB (3307)',
      tfs_login: 'TFS login (7171)',
      tfs_game: 'TFS game (7172)',
      bot_api: 'Bot API (8091)',
      panel: 'Panel (5173)',
      lab_supervisor: 'Supervisor (8092)',
    }
    return Object.entries(labStatus.services).map(([name, s]) => ({
      name,
      port: s.port,
      listening: s.listening,
      label: labels[name] ?? name,
    }))
  }, [labStatus])

  const fetchLabStatus = useCallback(async () => {
    try {
      const controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), 3000)
      const res = await fetch(`${SUPERVISOR_BASE}/status`, { signal: controller.signal })
      clearTimeout(timeout)
      if (!res.ok) {
        setLabStatus(null)
        setLabMessage(`Supervisor HTTP ${res.status}`)
        return
      }
      const data = await res.json()
      setLabStatus(data)
      setLabMessage(null)
    } catch {
      setLabStatus(null)
      setLabMessage('Supervisor no disponible (loopback 8092)')
    }
  }, [])

  useEffect(() => {
    let stopped = false
    let lastReply = -Infinity
    let timer: ReturnType<typeof setTimeout> | undefined
    let request: AbortController | undefined

    async function pollTelemetry() {
      request = new AbortController()
      const timeout = setTimeout(() => request?.abort(), 2500)
      try {
        const res = await fetch(`${API_BASE}/bot/position`, {
          signal: request.signal,
          cache: 'no-store',
        })
        if (!res.ok) throw new Error('Telemetry request failed')
        const { position: pos } = await res.json()
        if (stopped) return
        lastReply = performance.now()
        if (!pos) {
          setTelemetry(prev => ({ ...prev, status: prev.updated_at === null ? 'sin_datos' : 'desactualizada', stale: true }))
          return
        }
        const isStale = pos.stale === true
        setTelemetry({
          x: pos.x ?? null,
          y: pos.y ?? null,
          z: pos.z ?? null,
          floor: pos.floor ?? null,
          stale: isStale,
          updated_at: pos.updated_at ?? null,
          status: isStale ? 'desactualizada' : 'activa',
        })
      } catch {
        // A missed mobile request does not mean Astra has logged out.
        if (!stopped && performance.now() - lastReply >= 5000) {
          setTelemetry(prev => ({ ...prev, status: prev.updated_at === null ? 'sin_datos' : 'desactualizada', stale: true }))
        }
      } finally {
        clearTimeout(timeout)
        if (!stopped) timer = setTimeout(pollTelemetry, 1000)
      }
    }
    void pollTelemetry()
    return () => {
      stopped = true
      clearTimeout(timer)
      request?.abort()
    }
  }, [])

  useEffect(() => {
    void fetchLabStatus()
    const labTimer = setInterval(fetchLabStatus, 5000)
    return () => clearInterval(labTimer)
  }, [fetchLabStatus])

  const connected = telemetry.status === 'activa'
  const time = telemetry.updated_at === null ? '—' : new Date(telemetry.updated_at * 1000).toLocaleTimeString('es-MX')

  return (
    <main className="field-console">
      <header className="console-header">
        <div className="console-brand">
          <div className="crest" aria-hidden="true">A</div>
          <div><span className="eyebrow">LABORATORIO LOCAL · PROTOCOLO 8.60</span><h1>Astra Global Bot</h1></div>
        </div>
        <div className="header-flags">
          <span className="badge">TestQA · Solo lectura</span>
        </div>
      </header>
      <div className="console-layout">
        <AstraScene connected={connected} />
        <aside className="console-side" aria-label="Telemetría y servicios">
                    <section className="console-card side-card telemetry-card" aria-labelledby="telemetry-title">
            <span className="eyebrow">POSICIÓN REAL DE ASTRA</span>
            <h2 id="telemetry-title">Telemetría del cliente</h2>
            <span className={`badge telemetry-${telemetry.status}`}>
              {telemetry.status === 'activa' ? 'Conectado' : telemetry.status === 'desactualizada' ? 'Desactualizada' : 'Sin datos'}
            </span>
            <div className="telemetry-position">{telemetry.x === null || telemetry.y === null || telemetry.z === null
              ? '— / — / —' : `${telemetry.x} / ${telemetry.y} / ${telemetry.z}`}</div>
            <div className="muted">X / Y / Z · Último pulso: {time}</div>
            <p className="telemetry-note">Conectado indica que Astra envió un pulso reciente desde el laboratorio.</p>
          </section>

          <QuestCatalog />
          <section className="console-card side-card lab-control-card" aria-labelledby="lab-control-title">
            <span className="eyebrow">CONTROL DEL LABORATORIO</span>
            <h2 id="lab-control-title">Servicios del lab</h2>
            {labStatus ? (
              <>
                <div className="lab-ram">
                  <span className="detail-label">RAM libre</span>
                  <span className={`ram-${labStatus.ram_ok ? 'ok' : 'low'}`}>
                    {labStatus.ram_free_mb} MB {labStatus.ram_ok ? '✓' : '✗ (mínimo 1024 MB)'}
                  </span>
                </div>
                <div className="lab-services">
                  {serviceRows().map((row) => (
                    <div key={row.name} className="lab-service-row">
                      <span className="lab-service-name">{row.label}</span>
                      <span className={`lab-service-dot ${row.listening ? 'up' : 'down'}`} aria-hidden="true">•</span>
                      <span className="lab-service-status">{row.listening ? 'Listo' : 'Caído'}</span>
                    </div>
                  ))}
                </div>
                <div className="lab-actions">
                  <span className="lab-action-disabled">
                    Modo de observación · Solo lectura
                  </span>
                  <p className="lab-note">
                    Este panel no permite iniciar ni detener servicios. Use
                    lab_server.py directamente para administrar el laboratorio.
                  </p>
                </div>
                {labMessage && <p className="lab-note">{labMessage}</p>}
                <p className="lab-note">
                  Para ver la escena en directo se requiere una sesión
                  del personaje QA verificada en AstraClient.
                </p>
              </>
            ) : (
              <>
                <div className="lab-services">
                  <span className="lab-service-status">Supervisor no disponible</span>
                </div>
                <p className="lab-note">
                  Inicie el supervisor Python (lab_server.py) en el puerto 8092
                  para administrar servicios. Este panel solo consulta estado.
                </p>
              </>
            )}
          </section>
        </aside>
      </div>
      <footer className="console-footer"><span>Astra 8.60 · Laboratorio local</span><span>Vista de solo lectura</span></footer>
    </main>
  )
}
