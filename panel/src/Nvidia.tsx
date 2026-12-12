import { useEffect, useRef, useState } from 'react'

type Provider = { saved: boolean; checked?: number; error?: string; model: string }
const errors: Record<string,string> = {
  prompt:'Escribe una solicitud de hasta 1,500 caracteres.', verify_first:'Vuelve a comprobar la clave.',
  secret:'Usa el campo de clave API para las credenciales.',
  invalid:'NVIDIA rechazó la clave.', access:'La cuenta no tiene acceso a este modelo.',
  model:'El modelo no está disponible.', quota:'Límite de uso de NVIDIA alcanzado. Intenta más tarde.',
  network:'No se pudo conectar con NVIDIA.', provider:'NVIDIA no confirmó la solicitud.',
  empty:'El modelo no devolvió texto. Vuelve a comprobar.',
  storage:'Windows no pudo acceder a la clave local. Revisa tu perfil o reemplaza la clave.',
  format:'Revisa el formato de la clave.', local:'Configura la clave desde el panel local de la PC.',
  missing:'No hay una clave guardada.', busy:'Ya hay una operación en curso.',
  api:'No se obtuvo confirmación del motor local. Actualiza el estado antes de reintentar.'
}
const url='/api/bot/nvidia'

export function Nvidia(){
  const [info,set]=useState<Provider|null>(null)
  const [busy,wait]=useState('')
  const [message,notify]=useState('')
  const [editing,edit]=useState(false)
  const [confirm,ask]=useState(false)
  const key=useRef<HTMLInputElement>(null)
  const [prompt,write]=useState('')
  const [answer,reply]=useState('')
  async function refresh(){
    try {
      const res=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(5000)})
      if(!res.ok)throw Error()
      set(await res.json())
    }catch{set(null);notify(errors.api)}
  }
  useEffect(()=>{void refresh()},[])
  async function change(action:string){
    if(busy)return
    wait(action);notify('')
    reply('')
    const body=JSON.stringify({action,key:action==='activate'?key.current?.value.trim():undefined,
      prompt:action==='prompt'?prompt.trim():undefined})
    if(key.current)key.current.value=''
    try{
      const res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-Astra-Local':'1'},body,cache:'no-store',signal:AbortSignal.timeout(40000)})
      const data=await res.json()
      if(!res.ok){
        await refresh()
        notify((errors[data.error]||errors.api)+(action==='activate' && info?.saved?' Se conserva la clave anterior.':''))
        return
      }
      const {answer:result,...provider}=data
      set(provider);edit(false);ask(false)
      if(action==='prompt'){reply(result);return}
      if(action==='remove')write('')
      notify(action==='remove'?'Clave eliminada de esta PC.':action==='verify'?'Nemotron respondió correctamente.':'Conexión verificada. Clave cifrada y guardada.')
    }catch{notify(errors.api)}
    finally{wait('')}
  }
  const active=info?.saved && info.checked && !info.error
  return <section className="card ai">
    <div className="line"><span className="kicker">Motor de IA</span><span className={'chip '+(active?'ok':'')}>{!info?'Sin datos':active?'Verificado':info.saved?'Por verificar':'Sin configurar'}</span></div>
    <h2><span className="nmark" aria-hidden="true">◈</span> NVIDIA Nemotron</h2>
    <p>Nemotron 3 Super · 120B · API en la nube</p>
    {info?.checked && <p>Última respuesta correcta · {new Date(info.checked*1000).toLocaleString('es-MX')}</p>}
    {!info?<button onClick={()=>{notify('');void refresh()}}>Actualizar estado</button>:confirm?
      <><p>¿Eliminar la clave de esta PC? Seguirá vigente en NVIDIA.</p><div className="actions"><button disabled={!!busy} onClick={()=>change('remove')}>Eliminar clave</button><button disabled={!!busy} onClick={()=>ask(false)}>Cancelar</button></div></>:
      info.saved&&!editing?<><div className="actions"><button className="accent" disabled={!!busy} onClick={()=>change('verify')}>Comprobar</button><button disabled={!!busy} onClick={()=>{notify('');edit(true)}}>Cambiar</button><button disabled={!!busy} onClick={()=>{notify('');ask(true)}}>Eliminar</button></div></>:
      <form onSubmit={e=>{e.preventDefault();void change('activate')}}>
        <div className="line"><label htmlFor="provider">{editing?'Nueva clave API':'Clave API'}</label><a href="https://build.nvidia.com/" target="_blank" rel="noreferrer">Obtener clave ↗</a></div>
        <input type="password" ref={key} id="provider" autoComplete="off" spellCheck={false} required minLength={12} maxLength={2048} placeholder="nvapi-…" disabled={!!busy}/>
        <div className="actions"><button disabled={!!busy} className="accent" type="submit">Comprobar y guardar</button>
        {editing&&<button type="button" disabled={!!busy} onClick={()=>edit(false)}>Cancelar</button>}</div>
      </form>}
    {!editing&&!confirm&&<form className="prompt" onSubmit={e=>{e.preventDefault();if(active&&prompt.trim())void change('prompt')}}>
      <div className="line"><label htmlFor="instruction">Prompt de QA</label><span>{prompt.length} / 1500</span></div>
      <textarea id="instruction" rows={4} maxLength={1500} disabled={!active||!!busy}
        value={prompt} onChange={e=>write(e.target.value)}
        placeholder={active?'Prepara una prueba de ida y vuelta para la puerta de Xodet…':'Verifica tu clave para escribir aquí.'}/>
      <button className="accent" disabled={!active||!!busy||!prompt.trim()}>Enviar a Nemotron</button>
      <small>Cada consulta es independiente. Se envía tu texto y la lista de encargos. La respuesta no ejecuta acciones en Astra.</small>
    </form>}
    <div role="status">{busy?(busy==='remove'?'Eliminando…':'Esperando respuesta de NVIDIA…'):message||errors[info?.error||'']}</div>
    {answer&&<article className="answer" aria-live="polite"><b>Respuesta de Nemotron</b><p>{answer}</p></article>}
    <small>Windows cifra la clave para tu usuario fuera del repositorio. La comprobación envía un mensaje breve a NVIDIA y puede consumir cuota.</small>
  </section>
}
