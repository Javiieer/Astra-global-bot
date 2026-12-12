"""Persist observed scout events and refresh one global Markdown journal."""
import argparse
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

START="<!-- scout-live:start -->"
END="<!-- scout-live:end -->"
FIELDS={"START","HEARTBEAT","EDGE_OBSERVED","EDGE_BLOCKED","REPLAN","MILESTONE","HOLD","UNEXPECTED_POSITION","BLOCKER_COMBAT","BLOCKER_CLEARED","BLOCKER_ABORTED","TILE_PROBE"}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("session",type=Path)
    parser.add_argument("--stopped",action="store_true")
    args=parser.parse_args()
    s=json.loads(args.session.read_text(encoding="utf-8-sig"))
    run=s["run"]
    if not re.fullmatch(r"[0-9a-f]{32}",run) or s["stop_ram_mib"]!=500:
        raise SystemExit("Invalid lab session")
    marker=re.compile(r"QUESTQA run "+run+r" SCOUT (\{.*\})$")
    pts=[]
    ended=False
    end_marker="QUESTQA run "+run+" END "
    with Path(s["log"]).open(encoding="utf-8-sig",errors="replace") as handle:
        for line in handle:
            if end_marker in line: ended=True
            m=marker.search(line.rstrip())
            if m:
                try:
                    ev=json.loads(m[1])
                    if ev.get("event") in FIELDS: pts.append(ev)
                except ValueError: pass
    db=args.session.parent/"scout-global-evidence.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS observations (run TEXT, seq INTEGER, kind TEXT, body TEXT, PRIMARY KEY(run,seq))")
        conn.executemany("INSERT OR IGNORE INTO observations VALUES (?,?,?,?)",
                         ((run,i,p["event"],json.dumps(p)) for i,p in enumerate(pts)))
        counts=dict(conn.execute("SELECT kind,count(*) FROM observations WHERE run=? GROUP BY kind",(run,)))
    if args.stopped and s.get("map"):
        from contextlib import closing
        from bot.world_memory import open_memory, import_session
        with closing(open_memory()) as memory:
            import_session(memory,args.session)
    doc=Path("docs/BITACORA_GLOBAL_860.md")
    user=doc.read_text(encoding="utf-8")
    if user.count(START)!=1 or user.count(END)!=1: raise SystemExit("Journal markers changed")
    now=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    last_step=max((i for i,p in enumerate(pts) if p["event"]=="EDGE_OBSERVED"),default=-1)
    last_hold=next((p for p in reversed(pts[last_step+1:]) if p["event"] in {"HOLD","REPLAN"}),None)
    state="Desconectado del juego" if ended else ("Finalizada" if args.stopped else ("Conectado, sin avance" if last_hold or (pts and last_step<0) else ("Desplazamiento observado" if pts else "Esperando ingreso")))
    summary=[f"- Estado: **{state}**. Última comprobación: {now}.",
             f"- Corrida: `{run}`. Pasos confirmados: **{counts.get('EDGE_OBSERVED',0)}**. Bloqueos observados: **{counts.get('EDGE_BLOCKED',0)}**.",
             "- Explorar o llegar a un punto no acredita quest, comercio ni recompensa."]
    if pts:
        summary.append(f"- Despejes por combate: **{counts.get('BLOCKER_CLEARED',0)}**. Interrumpidos: **{counts.get('BLOCKER_ABORTED',0)}**.")
        last=pts[-1]
        summary.append(f"- Última observación: **{last['position']}**, {last['hp']} HP, {last['xp']} XP.")
        milestones=[p for p in pts if p["event"]=="MILESTONE"]
        if milestones:
            summary.append("- Llegadas de esta sesión: "+", ".join(p["tile"] for p in milestones)+".")
        recent={}
        for p in pts:
            if p["event"] not in {"EDGE_BLOCKED","REPLAN","HOLD","UNEXPECTED_POSITION","BLOCKER_COMBAT","BLOCKER_CLEARED","BLOCKER_ABORTED","TILE_PROBE"}:
                continue
            sig=tuple(p.get(key) for key in ("event","position","to","reason"))
            recent[sig]=p
        recent=list(recent.values())[-3:]
        for p in recent:
            extra=f" hacia {p['to']}" if "to" in p else ""
            if p.get("reason")=="cat" and p.get("event")=="HOLD":
                summary.append("- Detector de esta corrida: gato cercano; el lab lo define como no hostil. Esto no prueba que ocupe la casilla.")
            else:
                summary.append(f"- {p['event']}: {p['position']}{extra}; {p.get('reason','position observation')}.")
    head,tail=user.split(START,1)
    new=head+START+"\n"+"\n".join(summary)+"\n"+END+tail.split(END,1)[1]
    tmp=doc.with_suffix(".tmp")
    tmp.write_text(new,encoding="utf-8")
    tmp.replace(doc)

if __name__=="__main__":
    main()
