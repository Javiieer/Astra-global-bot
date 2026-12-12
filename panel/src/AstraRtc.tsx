import { useEffect, useRef, useState } from 'react'
import { services } from '../../ports.json'

const base = import.meta.env.BASE_URL === '/panel/' ? '/astra' : 'http://127.0.0.1:' + services.astra_rtc
const wait = (ms: number) => new Promise<void>(resolve => setTimeout(resolve, ms))

export function AstraRtc({ onPlaying }: { onPlaying: (playing: boolean) => void }) {
  const video = useRef<HTMLVideoElement>(null)
  const peer = useRef<RTCPeerConnection | null>(null)
  const lease = useRef<string | null>(null)
  const [status, setStatus] = useState('')
  const [busy, setBusy] = useState(false)
  const [playing, setPlaying] = useState(false)

  async function request(route: string, body?: unknown) {
    return fetch(base + route, {
      method: body ? 'POST' : 'GET',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(3500),
      cache: 'no-store',
    })
  }

  function release(id: string) {
    void fetch(base + '/release', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }), keepalive: true,
    }).catch(() => {})
  }

  function cleanup() {
    const p = peer.current
    peer.current = null
    p?.close()
    if (lease.current) release(lease.current)
    lease.current = null
  }

  useEffect(() => {
    window.addEventListener('pagehide', cleanup)
    return () => {
      window.removeEventListener('pagehide', cleanup)
      cleanup()
    }
  }, [])

  function stop(message = '') {
    cleanup()
    if (video.current) video.current.srcObject = null
    setStatus(message)
    setPlaying(false)
    setBusy(false)
    onPlaying(false)
  }

  async function start() {
    if (peer.current) return
    if (typeof RTCPeerConnection !== 'function') {
      setStatus('Este navegador no admite WebRTC. Siguen las capturas.')
      return
    }
    const p = new RTCPeerConnection({ iceServers: [] })
    const current = () => peer.current === p
    peer.current = p
    setBusy(true)
    setStatus('Conectando video…')
    p.addTransceiver('video', { direction: 'recvonly' })
    p.ontrack = event => {
      if (!current() || !video.current) return
      video.current.srcObject = event.streams[0] ?? new MediaStream([event.track])
      void video.current.play().catch(() => {})
    }
    p.onconnectionstatechange = () => {
      if (current() && p.connectionState === 'failed') stop('Video desconectado. Mostrando capturas.')
    }
    try {
      await p.setLocalDescription(await p.createOffer())
      for (let i = 0; i < 30 && current() && p.iceGatheringState !== 'complete'; i++) await wait(100)
      if (!current()) return
      let reply = await request('/offer', { offer: p.localDescription })
      if (!reply.ok) throw Error(reply.status === 409 ? 'El visor ya está abierto en otro dispositivo. Cierra esa vista para usar WebRTC aquí.' : 'Emisor WebRTC no disponible. Mostrando capturas.')
      const { id } = await reply.json() as { id: string }
      if (!current()) { release(id); return }
      lease.current = id
      let answer: RTCSessionDescriptionInit | undefined
      for (let i = 0; i < 24 && current(); i++) {
        reply = await request('/answer?id=' + encodeURIComponent(id))
        if (!reply.ok) throw Error('Se perdió el emisor. Mostrando capturas.')
        answer = (await reply.json()).answer
        if (answer) break
        await wait(500)
      }
      if (!current()) return
      if (!answer) throw Error('El emisor no respondió. Mostrando capturas.')
      await p.setRemoteDescription(answer)
      for (let i = 0; i < 36 && current() && !video.current?.videoWidth; i++) await wait(350)
      if (!current()) return
      if (!video.current?.videoWidth) throw Error('No llegó video. Mostrando capturas.')
      setPlaying(true)
      onPlaying(true)
      setStatus('Video en directo · WebRTC')
      while (current()) {
        await wait(3000)
        if (!current()) return
        reply = await request('/answer?id=' + encodeURIComponent(id))
        if (!reply.ok) throw Error('Se perdió la señal. Mostrando capturas.')
        const { fresh } = await reply.json()
        if (!current()) return
        if (!fresh) throw Error('Sin mapa reciente. Volviendo al respaldo.')
      }
    } catch (error) {
      if (current()) stop(error instanceof Error ? error.message : 'WebRTC no disponible. Mostrando capturas.')
    }
  }

  return <>
    <div className="astra-viewer-tools">
      {busy
        ? <button type="button" onClick={() => stop()}>Volver a capturas</button>
        : <button type="button" onClick={() => void start()}>Ver por WebRTC</button>}
      <span role="status">{status}</span>
    </div>
    <video ref={video} hidden={!playing} playsInline muted autoPlay aria-label="Video del mapa de TestQA" />
  </>
}

