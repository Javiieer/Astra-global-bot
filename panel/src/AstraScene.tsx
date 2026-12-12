import { AstraRtc } from './AstraRtc'
import { useEffect, useState } from 'react'
import { services } from '../../ports.json'

const LOCAL = window.location.hostname === '127.0.0.1'
const TAILNET = import.meta.env.BASE_URL === '/panel/'
const endpoint = TAILNET ? '/frame.png' : 'http://127.0.0.1:' + services.astra_scene + '/api/astra/scene'

export function AstraScene({ connected }: { connected: boolean }) {
  const [rtcPlaying, setRtcPlaying] = useState(false)
  const [frame, setFrame] = useState<string | null>(null)

  useEffect(() => {
    setFrame(null)
    if (!connected || (!LOCAL && !TAILNET) || rtcPlaying) return
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    let current: AbortController
    let objectUrl: string | null = null
    let expiry: ReturnType<typeof setTimeout> | undefined
    const clear = () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl)
      objectUrl = null
      setFrame(null)
    }
    async function poll() {
      current = new AbortController()
      const timeout = setTimeout(() => current.abort(), 1500)
      try {
        const reply = await fetch(endpoint, { signal: current.signal, cache: 'no-store' })
        const blob = reply.status === 200 && reply.headers.get('content-type') === 'image/png' ? await reply.blob() : null
        if (!stopped) {
          if (blob) {
            clearTimeout(expiry)
            expiry = setTimeout(clear, 2000)
            const previous = objectUrl
            objectUrl = URL.createObjectURL(blob)
            setFrame(objectUrl)
            if (previous) URL.revokeObjectURL(previous)
          }
        }
      } catch {
        // Keep the last frame only until its short expiry.
      } finally {
        clearTimeout(timeout)
        if (!stopped) timer = setTimeout(poll, TAILNET ? 420 : 250)
      }
    }
    void poll()
    return () => {
      stopped = true
      current.abort()
      clearTimeout(timer)
      clearTimeout(expiry)
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [connected, rtcPlaying])

  return (
    <section className="console-card astra-viewer" aria-labelledby="astra-scene-title">
      <header className="card-header">
        <div><span className="eyebrow">MAPA DEL CLIENTE · SOLO LECTURA</span><h2 id="astra-scene-title">Escena de TestQA</h2></div>
        <span className="badge" role="status">{rtcPlaying ? 'WebRTC' : frame && connected ? 'Capturas en vivo' : 'Sin imagen'}</span>
      </header>
      {(LOCAL || TAILNET) && <AstraRtc onPlaying={setRtcPlaying} />}
      {!rtcPlaying && <div className="astra-viewer-stage">
        {frame && connected ? <img className="astra-scene-frame" src={frame} alt="Escena real de TestQA capturada por Astra" />
          : <p>{!LOCAL && !TAILNET ? 'Este visor solo está disponible en el panel local (127.0.0.1).' : connected ? 'Esperando una imagen enviada por Astra.' : 'Entra al laboratorio con TestQA para ver la escena del juego.'}</p>}
      </div>}
      <p className="telemetry-note">Astra envía el área de juego del mismo TestQA. No abre otra sesión ni captura el escritorio.</p>
    </section>
  )
}

