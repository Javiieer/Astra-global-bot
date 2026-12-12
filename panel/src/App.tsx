import {useEffect, useState} from 'react'
import {QuestCatalog} from './QuestCatalog'
import {Nvidia} from './Nvidia'
import type {SupervisorStatus} from './launcher'
import './field-console.css'

const prefix=import.meta.env.BASE_URL==='/panel/'?'/panel':''
const local=!prefix && ['127.0.0.1','localhost'].includes(location.hostname) && location.port==='5173'
type Position={character:string;x:number;y:number;z:number;stale:boolean;updated_at:number}
type Report={run:string;task:string;status:string;when:number;step:string;count:number;position:string}
type Summary={memory:{total:number;free:number}|null;reports:Report[]}
const tasks:Record<string,string>={'door-probe':'Puerta de Xodet','student-book':'Student Book','combat-knife':'Combat Knife','black-bert':'Black Bert','santiago-pilot.lua':'Piloto de Astra'}
const labels:Record<string,string>={mariadb:'MariaDB',tfs_login:'Acceso TFS',tfs_game:'Mundo TFS',bot_api:'Motor del bot',panel:'Panel React',lab_supervisor:'Supervisor'}
const date=(s:number)=>new Date(s*1000).toLocaleString('es-MX',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})
function useFeed<T>(url:string,delay:number){
  const [data,set]=useState<T|null>(null)
  useEffect(()=>{
    let timer:number,closed=false
    async function refresh(){
      if(!document.hidden){
        try{
          const res=await fetch(prefix+url,{cache:'no-store',signal:AbortSignal.timeout(4200)})
          if(!res.ok)throw Error()
          const value=await res.json()
          if(!closed)set(value)
        }catch{if(!closed)set(null)}
      }
      if(!closed)timer=window.setTimeout(refresh,delay)
    }
    void refresh()
    return ()=>{closed=true;clearTimeout(timer)}
  },[url,delay])
  return data
}
function History({reports,full}:{reports?:Report[];full:boolean}){
  const [filter,select]=useState('')
  const rows=reports?.filter(r=>!filter||r.status===filter).slice(0,full?50:5)
  return <section className="card history">
    <div className="line"><h2>{full?'Historial de pruebas':'Pruebas recientes'}</h2>
    <select aria-label="Filtrar resultados" value={filter} onChange={e=>select(e.target.value)}><option value="">Todos</option><option value="PASS">Correctas</option><option value="FAIL">Fallidas</option></select></div>
    {!reports?<p>Los informes locales no están disponibles.</p>:!rows?.length?<p>Sin informes para esta selección.</p>:rows.map(r=>
      <details key={r.run}><summary><span className={'signal '+(r.status==='PASS'?'ok':r.status==='FAIL'?'bad':'')}>●</span>
      <b>{tasks[r.task]||r.task}</b><time>{date(r.when)}</time><span className={'chip '+(r.status==='PASS'?'ok':r.status==='FAIL'?'bad':'')}>{r.status==='PASS'?'Correcta':r.status==='FAIL'?'Fallida':r.status}</span></summary>
      <p>{r.count} casos · Primer caso {r.step||'sin paso registrado'} {r.position&&' · '+r.position}</p><code>{r.run}</code></details>)}
    <small>Últimos 50 informes locales. Un fallo de prueba puede deberse al entorno o al scout.</small>
  </section>
}
export default function App(){
  const [tab,open]=useState('Resumen')
  const info=useFeed<Summary>('/api/bot/overview',15000)
  const lab=useFeed<SupervisorStatus>('/supervisor/status',30000)
  const pos=useFeed<{position?:Position}>('/api/bot/position',6500)?.position
  const free=info?.memory?.free??lab?.ram_free_mb
  const reports=info?.reports
  const online=pos&&!pos.stale
  const tabs=['Resumen','Misiones','Historial',...(local?['NVIDIA']:[])]
  const summary=tab==='Resumen'
  return <><header><div className="wrap top">
    <div className="brand"><svg viewBox="0 0 44 44" width="38" height="38" aria-hidden="true"><path fill="currentColor" d="M22 1 42 40 22 30 2 40Zm0 13-8 17 8-5 8 5Z" fillRule="evenodd"/><circle cx="22" cy="22" r="2" fill="currentColor"/></svg>Astra <span>Global Bot</span></div>
    <nav>{tabs.map(t=><button key={t} aria-current={tab===t?'page':undefined} onClick={()=>open(t)}>{t}</button>)}</nav>
    <span className="meta">{local?'QA LOCAL':'CONSULTA'} · 8.60</span>
  </div></header>
  <main className="wrap">
    <div className="title"><div><span className="kicker">Mateuz TFS 1.8 &nbsp; / &nbsp; Global 8.60</span><h1>{summary?'Centro de pruebas':tab==='NVIDIA'?'Conexión de IA':tab}</h1></div>
    <span className={'chip '+(info?'ok':'')}>● &nbsp;{info?'Motor disponible':'Sin enlace al motor'}</span></div>
    <div className={summary?'grid':'single'}>
      {summary&&<section className="card scout">
        <svg className="map" viewBox="0 0 360 230" aria-hidden="true">
          {Array.from({length:22},(_,i)=><path key={i} transform={'translate('+i*9+' '+i*2+')'} d="M-40 240 Q-12 140 98 151 C216 158 95 39 197 30 S270 1 306 -70"/>)}
          <g transform="translate(236 110) rotate(22)"><circle r="70"/><circle r="55"/><circle r="63" strokeDasharray="1 5"/><path d="M-90 0H90M0-90V90M-34-34 34 34M-34 34 34-34"/><path fill="#48d9bc" d="M0-58 13 0 0-8-13 0Z"/><path fill="#163936" d="M0 58 13 0 0 8-13 0Z"/></g>
        </svg>
        <span className="kicker">Explorador</span><h2>{pos?.character||'Sin scout conectado'}</h2>
        <p>{pos?(online?'Posición recibida':'Última posición guardada')+' · '+date(pos.updated_at):'Esperando telemetría de Astra'}</p>
        <div className="coords">{(['x','y','z'] as const).map(k=><span key={k}>{k.toUpperCase()} <b>{pos?.[k]??'—'}</b></span>)}</div>
      </section>}
      {local&&<div className="provider" hidden={!summary&&tab!=='NVIDIA'}><Nvidia/></div>}
      {summary&&<section className="card ram"><div className="line"><h2>Memoria libre</h2><strong className={free!=null&&free<500?'bad':''}>{free==null?'—':free.toLocaleString('es-MX')+' MiB'}</strong></div>
        {info?.memory&&<progress aria-label="Memoria disponible" value={info.memory.free} max={info.memory.total}/>}
        <small>Perfil ligero · Corte a 500 MiB libres</small></section>}
      {(summary||tab==='Historial')&&<History reports={reports} full={!summary}/>}
      {summary&&<section className="card services"><h2>Servicios del laboratorio</h2>
        {lab?.services?Object.entries(lab.services).map(([key,s])=><div className="line service" key={key}><span>{labels[key]||key} <code>{s.port}</code></span><span className={s.listening?'ok':''}>{s.listening?'En línea':'Inactivo'}</span></div>):<p>Supervisor sin conexión. No hay datos de los puertos del laboratorio.</p>}</section>}
      {tab==='Misiones'&&<QuestCatalog/>}
    </div>
  </main></>
}
