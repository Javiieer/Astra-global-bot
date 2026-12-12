import { useEffect, useState } from 'react'
import './quest-catalog.css'

const statusLabels = {
  PENDING_LIVE: 'Sin verificar', IN_PROGRESS: 'En prueba',
  COMPLETE: 'Completa', PILOT_VERIFIED: 'Piloto verificado',
  FAILED: 'Falla verificada', BLOCKED: 'Bloqueada',
} as const
type Candidate = { name: string; source: string }
type Mission = {
  id: string; name: string; area: string; npc_name: string; status: keyof typeof statusLabels; detail: string | null
  wiki_verified?: boolean; last_attempt?: string | null
  start_position: { x: number; y: number; z: number }
  milestones: { id: string; before: number; after: number; dialogue_hint: string }[]
}
type WikiTitle = { id: number; title: string }
type WikiReference = { historical: WikiTitle[]; unknown: WikiTitle[]; excluded_count: number }
type Catalog = { target: '8.60'; mode: 'READ_ONLY'; quests: Mission[]; discovery: Candidate[]; wiki_reference?: WikiReference | { error: string } | null }

export function QuestCatalog() {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let current: AbortController | null = null
    let mounted = true
    async function refresh() {
      if (current || !mounted || document.hidden) return
      const request = new AbortController()
      current = request
      const timeout = setTimeout(() => request.abort(), 4000)
      try {
        const response = await fetch(import.meta.env.BASE_URL === '/panel/' ? '/panel/api/bot/quests' : '/api/bot/quests', { signal: request.signal, cache: 'no-store' })
        if (!response.ok) throw Error('catalog unavailable')
        const data = await response.json() as Catalog
        if (data.target !== '8.60' || data.mode !== 'READ_ONLY' ||
            !Array.isArray(data.quests) || !Array.isArray(data.discovery)) throw Error('invalid catalog')
        if (mounted) { setCatalog(data); setError(false) }
      } catch {
        if (mounted) setError(true)
      } finally {
        clearTimeout(timeout)
        current = null
      }
    }
    void refresh()
    const interval = setInterval(refresh, 30000)
    return () => { mounted = false; clearInterval(interval); current?.abort() }
  }, [])
  const [wikiFilter, setWikiFilter] = useState('')
  const matches = (rows: WikiTitle[]) => rows.filter(row => row.title.toLowerCase().includes(wikiFilter.trim().toLowerCase()))
  const wiki = catalog?.wiki_reference
  return (
    <section className="console-card side-card" aria-labelledby="quest-catalog-title">
      <span className="eyebrow">CATÁLOGO LOCAL · 8.60</span>
      <h2 id="quest-catalog-title">Misiones</h2>
      {error ? <p role="status">Catálogo no disponible.</p> : !catalog ? <p role="status">Cargando misiones…</p> : <>
        {catalog.quests.map(quest => <article key={quest.id}>
          <h3>{quest.name} · {quest.npc_name}</h3>
          <p>{quest.area} · {quest.start_position.x}, {quest.start_position.y}, piso {quest.start_position.z}</p>
          <p><span className={"badge " + (quest.status === 'COMPLETE' && quest.wiki_verified
            ? 'quest-result-green' : quest.status === 'FAILED'
              ? 'quest-result-red' : 'quest-result-pending')}>{quest.status === 'COMPLETE' && !quest.wiki_verified ? 'Falta respaldo 8.60' : statusLabels[quest.status]}</span></p>
          {quest.detail && <p className="muted">{quest.detail}</p>}
          {quest.last_attempt && <p className="muted">Ultima corrida: {quest.last_attempt}</p>}
          <ol>{quest.milestones.map(m => <li key={m.id}>{m.dialogue_hint} ({m.before} → {m.after})</li>)}</ol>
        </article>)}
        <details>
          <summary>{catalog.discovery.length} candidatos del datapack por revisar</summary>
          <ul>{catalog.discovery.map((row, i) => <li key={i}>{row.name} ({row.source})</li>)}</ul>
        </details>
        {wiki && ('error' in wiki ? <p className="muted">Referencias de TibiaWiki no disponibles.</p> :
          <details>
            <summary>TibiaWiki: {wiki.historical.length} referencias históricas · {wiki.unknown.length} por fechar</summary>
            <p className="muted">El índice de referencia no habilita misiones. {wiki.excluded_count} entradas posteriores a 8.60 excluidas.</p>
            <label>Buscar referencia <input value={wikiFilter} onChange={e => setWikiFilter(e.target.value)} /></label>
            <details><summary>Históricas ({matches(wiki.historical).length})</summary>
              <ul>{matches(wiki.historical).map(row => <li key={row.id}>{row.title}</li>)}</ul>
            </details>
            <details><summary>Versión sin confirmar ({matches(wiki.unknown).length})</summary>
              <ul>{matches(wiki.unknown).map(row => <li key={row.id}>{row.title}</li>)}</ul>
            </details>
          </details>)}
      </>}
    </section>
  )
}

