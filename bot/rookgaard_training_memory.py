"""Evidence-backed local memory for the isolated Rookgaard scout."""
import argparse
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

WORLD = "e28aca8065b44d8910c9fb20790d2ef5b54590c1ab2cd1985a576967a3dbfc4a"
SERVER_SHA = "7D4911334A86E293CD9EEBDDFB7A38D7888668ADA48C51D24DC6B11D242568EC"
SCOPE = f"127.0.0.1:7171/8.60/{WORLD}/{SERVER_SHA.lower()}"
SCOUT = "Rook Campaign Scout"
TEMPLE = "32097,32220,7"
MIN_RETURN_HP = 115
DB = Path(__file__).resolve().parent.parent / "data" / "rookgaard-training.sqlite"
DDL = """CREATE TABLE IF NOT EXISTS hunt (
    scope TEXT NOT NULL, run_id TEXT NOT NULL, route TEXT NOT NULL,
    result TEXT NOT NULL, xp_delta INT, end_hp INT NOT NULL,
    end_position TEXT NOT NULL, saw_target INT NOT NULL, reason TEXT NOT NULL,
    evidence_at_ns INT NOT NULL, PRIMARY KEY(scope,run_id)
)"""

def connect(db):
    db.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(db,timeout=5)
    conn.execute(DDL)
    return conn

def ingest(db, report):
    report=report.resolve()
    run=report.stem
    if not re.fullmatch(r"[0-9a-f]{32}",run):
        raise ValueError("unexpected run identity")
    data=json.loads(report.read_text(encoding="utf-8-sig"))
    provenance=data.get("Server") or {}
    if data.get("Run")!=run or provenance.get("Sha256")!=SERVER_SHA or provenance.get("Registration")!="pinned-lab" or str(provenance.get("Protocol"))!="860":
        raise ValueError("report is not from the pinned 8.60 lab")
    log=report.with_suffix(".log").read_text(encoding="utf-8-sig")
    coords=(report.parent.parent/"routes.lua").read_text(encoding="utf-8-sig")
    if "local villageRatSpawn" not in coords:
        return False
    site=re.search(r"(?m)^local villageRatSpawn = \{(\d+,\d+,\d+)\}\s*$",coords)
    target=re.search(r'(?m)^local villageHuntSpecies = "(rat|cave rat)"\s*$',coords)
    if not site:
        raise ValueError("missing scoped spawn")
    route=f"{target[1] if target else 'rat'}@{site[1]}"
    cases=data.get("Cases")
    if not isinstance(cases,list) or len(cases)!=1 or cases[0].get("name")!=SCOUT:
        raise ValueError("unknown test character")
    case=cases[0]
    hp=case.get("health")
    pos=case.get("position")
    if not isinstance(hp,int) or not isinstance(pos,str) or not re.fullmatch(r"\d+,\d+,\d+",pos):
        raise ValueError("missing position or health")
    prefix=f"QUESTQA {SCOUT} "
    lines=[l.removeprefix(prefix) for l in log.splitlines() if l.startswith(prefix)]
    samples={tuple(map(int,m.groups())) for l in lines if (m:=re.fullmatch(r"VILLAGE_XP (\d+) -> (\d+)",l))}
    if len(samples)>1:
        raise ValueError("conflicting XP evidence")
    xp=next(iter(samples),None)
    delta=xp[1]-xp[0] if xp else None
    if delta is not None and delta<=0:
        raise ValueError("nonpositive XP evidence")
    seen=any(l.startswith("VILLAGE_RAT_SEEN ") for l in lines)
    # A return position alone is not a confirmed completed hunt.
    proof=data.get("Status")==case.get("status")=="PASS" and pos==TEMPLE and delta is not None and seen and any(l.startswith("OK Confirmar regreso al templo con la XP ganada") for l in lines)
    result=("VERIFIED" if hp>=MIN_RETURN_HP else "VERIFIED_LOW_MARGIN") if proof else "INCOMPLETE"
    reason=str(case.get("reason") or case.get("step") or ("low_return_hp" if result.endswith("LOW_MARGIN") else ""))
    record=(result,delta,hp,pos,int(seen),reason)
    with closing(connect(db)) as conn, conn:
        prior=conn.execute("SELECT result,xp_delta,end_hp,end_position,saw_target,reason FROM hunt WHERE scope=? AND run_id=?",(SCOPE,run)).fetchone()
        if prior is not None:
            if prior!=record:
                raise ValueError("run ID has conflicting evidence")
            return False
        conn.execute("INSERT INTO hunt VALUES(?,?,?,?,?,?,?,?,?,?)",(SCOPE,run,route,*record,report.stat().st_mtime_ns))
    return True

def recommend(db, scope=SCOPE):
    with closing(connect(db)) as conn:
        rows=conn.execute("SELECT route,result,xp_delta,end_hp FROM hunt WHERE scope=? ORDER BY evidence_at_ns DESC,run_id DESC",(scope,)).fetchall()
    routes={}
    for route,result,xp,hp in rows:
        routes.setdefault(route,[]).append((result,xp,hp))
    return [{"route":route,"runs":len(history),"last_result":history[0][0],
             "last_xp":history[0][1],"last_hp":history[0][2],
             "repeat_allowed":len(history)>=3 and all(e[0]=="VERIFIED" for e in history[:3])}
            for route,history in routes.items()]

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report",type=Path,nargs="?")
    cli.add_argument("--db",type=Path,default=DB)
    args=cli.parse_args()
    if args.report:
        ingest(args.db,args.report)
    print(json.dumps(recommend(args.db),ensure_ascii=False))

if __name__=="__main__":
    main()
