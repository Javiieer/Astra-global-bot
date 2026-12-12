import { useCallback, useEffect, useRef, useState } from 'react'
import './astra-viewer.css'

type Mode = 'off' | 'picking' | 'live'

function release(stream: MediaStream | null) {
  stream?.getTracks().forEach(track => track.stop())
}

export function AstraViewer({ connected }: { connected: boolean }) {
  const [mode, setMode] = useState<Mode>('off')
  const [notice, setNotice] = useState('')
  const player = useRef<HTMLVideoElement>(null)
  const active = useRef<MediaStream | null>(null)
  const selection = useRef(0)
  const available = typeof navigator.mediaDevices?.getDisplayMedia === 'function'

  const stop = useCallback((message = '') => {
    selection.current += 1
    release(active.current)
    active.current = null
    if (player.current) player.current.srcObject = null
    setMode('off')
    setNotice(message)
  }, [])

  useEffect(() => {
    if (!connected && (active.current || mode === 'picking')) {
      stop('Vista detenida: se perdió la telemetría del laboratorio.')
    }
  }, [connected, mode, stop])

  useEffect(() => () => {
    selection.current += 1
    release(active.current)
    active.current = null
  }, [])

  async function start() {
    if (!available || !connected || mode !== 'off' || !player.current) return
    const request = ++selection.current
    setMode('picking')
    setNotice('')
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({
        audio: false,
        video: { displaySurface: 'window', frameRate: { ideal: 12, max: 15 } },
      })
      if (request !== selection.current || !player.current) {
        release(stream)
        return
      }
      const track = stream.getVideoTracks()[0]
      if (!track || track.readyState !== 'live' || track.getSettings().displaySurface !== 'window') {
        release(stream)
        stop('Elige una ventana de Astra, no una pestaña ni toda la pantalla.')
        return
      }
      active.current = stream
      track.addEventListener('ended', () => {
        if (active.current === stream) stop('La ventana dejó de compartirse.')
      }, { once: true })
      player.current.srcObject = stream
      await player.current.play()
      if (request === selection.current) setMode('live')
    } catch {
      if (request === selection.current) stop('No se abrió la vista. Puedes volver a elegir la ventana.')
    }
  }

  return (
    <section className="console-card astra-viewer" aria-labelledby="astra-viewer-title">
      <header className="card-header">
        <div>
          <span className="eyebrow">CLIENTE REAL · SOLO LECTURA</span>
          <h2 id="astra-viewer-title">Astra en vivo</h2>
        </div>
        <span className={`badge ${mode === 'live' ? 'telemetry-activa' : ''}`} role="status">
          {mode === 'live' ? 'En vivo' : mode === 'picking' ? 'Seleccionando' : 'Sin transmisión'}
        </span>
      </header>
      <div className="astra-viewer-stage">
        <video ref={player} hidden={mode !== 'live'} muted playsInline aria-label="Vista local de la ventana de Astra" />
        {mode !== 'live' && <p>{mode === 'picking' ? 'Elige la ventana del juego en el selector del navegador.' : 'La imagen del juego aparecerá aquí.'}</p>}
      </div>
      <div className="astra-viewer-tools">
        <button type="button" className="button-start-lab" disabled={!connected || !available || mode !== 'off'} onClick={start}>Compartir ventana de Astra</button>
        <button type="button" className="button-stop-lab" disabled={mode === 'off'} onClick={() => stop()}>Detener vista</button>
      </div>
      <p className="telemetry-note">
        {notice || (!available
          ? 'Abre el panel en Chrome o Edge en la PC donde corre Astra.'
          : !connected
            ? 'Entra al laboratorio con TestQA para habilitar la vista.'
            : 'Selecciona solo la ventana de Astra con TestQA. No se graba, no se envía audio y no sale de este navegador. Detén la vista antes de iniciar otra sesión.')}
      </p>
    </section>
  )
}
