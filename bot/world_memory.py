"""Offline, map-scoped evidence for Astra QA. No client commands or remote services."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from .world_snapshot import LAB


ROOT = LAB.parents[2]
MEMORY = ROOT / "scout-memory-860.sqlite"
MAP = "OTMap-ClientID.otbm"


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def point(v):
    if isinstance(v,str):
        v = list(map(int,v.split(",")))
    if len(v)!=3 or not all(type(x) is int and 0<=x<=limit for x,limit in zip(v,(65535,65535,15))):
        raise ValueError("Invalid position")
    return ",".join(map(str,v))


def revision(value):
    if not re.fullmatch("[a-fA-F0-9]{64}",value):
        raise ValueError("Missing map SHA-256")
    return value.lower()


def open_memory(path=MEMORY):
    db = sqlite3.connect(path,timeout=5)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS plans(
          id TEXT PRIMARY KEY, map TEXT, sources TEXT, profile TEXT, legs INTEGER,
          created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS predicted(
          plan TEXT, leg INTEGER, seq INTEGER, origin TEXT, via TEXT, target TEXT,
          action TEXT, requirement TEXT, PRIMARY KEY(plan,leg,seq)) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS history(
          run TEXT, seq INTEGER, map TEXT, scout TEXT, origin TEXT, target TEXT,
          actual TEXT, outcome TEXT, reason TEXT, evidence TEXT,
          imported TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(run,seq)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS directed ON history(map,origin,target,outcome);
    """)
    return db


def save_plan(db,doc):
    if doc["mode"]!="PLAN_ONLY" or not doc["legs"]:
        raise ValueError("Expected offline route")
    sha = revision(doc["sources"][MAP])
    rows = []
    for leg_no,leg in enumerate(doc["legs"]):
        if leg["observations"]!="NOT_RUN" or leg.get("count",len(leg["steps"]))!=len(leg["steps"]):
            raise ValueError("Only full unexecuted plans are supported")
        here = point(leg["start"])
        for n,s in enumerate(leg["steps"]):
            if point(s["origin"])!=here:
                raise ValueError("Discontinuous route")
            target = point(s["expected"])
            rows.append((leg_no,n,here,point(s["enter"]),target,s["action"],s.get("requirement")))
            here = target
        if leg["status"]=="candidate" and point(leg["arrival"])!=here:
            raise ValueError("Incomplete route")
    signature = [(l["start"],l["goal"],l["radius"],l["status"]) for l in doc["legs"]]
    pid = digest([doc["sources"],doc["profile"],signature,rows])
    with db:
        db.execute("INSERT OR IGNORE INTO plans(id,map,sources,profile,legs) VALUES(?,?,?,?,?)",
                   (pid,sha,json.dumps(doc["sources"]),json.dumps(doc["profile"]),len(signature)))
        db.executemany("INSERT OR IGNORE INTO predicted VALUES(?,?,?,?,?,?,?,?)",
                       ((pid,*row) for row in rows))
    return pid


def capture(db,session,events):
    """Accept only the continuous pilot's directed one-step protocol."""
    run,sha = session["run"],revision(session["map"])
    if not re.fullmatch("[a-f0-9]{32}",run):
        raise ValueError("Invalid run")
    last = None
    count = 0
    scout = session.get("scout") or "unknown"
    with db:
        for seq,e in enumerate(events):
            kind = e["event"]
            if kind=="START":
                if seq:
                    raise ValueError("Duplicate start")
                last = point(e["position"])
                continue
            if kind=="UNEXPECTED_POSITION":
                last = point(e["position"])
                continue
            if kind not in {"EDGE_OBSERVED","EDGE_BLOCKED"}:
                continue
            origin,target,actual = map(point,(e["from"],e["to"],e["position"]))
            x,y,z = map(int,origin.split(","))
            a,b,c = map(int,target.split(","))
            outcome,reason = "unverified",e.get("reason","position_mismatch")
            if kind=="EDGE_OBSERVED":
                count += 1
                if (origin==last and target==actual and e.get("count")==count
                        and z==c and max(abs(a-x),abs(b-y))==1):
                    outcome,reason = "observed","position_confirmed"
            last = actual
            row = (run,seq,sha,scout,origin,target,actual,outcome,reason,digest(e))
            inserted = db.execute("INSERT OR IGNORE INTO history VALUES(?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",row)
            if not inserted.rowcount:
                old = db.execute("SELECT map,evidence FROM history WHERE run=? AND seq=?",(run,seq)).fetchone()
                if old!=(sha,digest(e)):
                    raise ValueError("Conflicting run evidence")
    return count


def import_session(db,path):
    from .scout_continuous_journal import FIELDS
    session = json.loads(path.read_text(encoding="utf-8-sig"))
    journal = path.parent/"scout-global-evidence.sqlite"
    with closing(sqlite3.connect(journal.resolve().as_uri()+"?mode=ro",uri=True)) as source:
        rows = source.execute("SELECT seq,body FROM observations WHERE run=? ORDER BY seq",
                              (session["run"],)).fetchall()
    if not rows:
        raise ValueError("No matching journal")
    marker = "QUESTQA run "+session["run"]+" SCOUT "
    events = []
    with Path(session["log"]).open(encoding="utf-8-sig",errors="replace") as log:
        for line in log:
            if marker in line:
                event = json.loads(line.split(marker,1)[1])
                if event.get("event") in FIELDS:
                    events.append(event)
    if len(events)!=len(rows) or any(i!=seq or json.loads(body)!=events[i]
                                     for i,(seq,body) in enumerate(rows)):
        raise ValueError("Log differs from journal")
    return capture(db,session,events)


def oscillations(db,sha):
    # Require a single run with consecutive alternating observations. A well
    # travelled road is not itself a loop. Journal sequence may include heartbeats.
    rows = db.execute("""SELECT run,origin,target,outcome FROM history
        WHERE map=? ORDER BY run,seq""",(revision(sha),))
    prev, streak, peaks = None,0,{}
    for run,a,b,outcome in rows:
        if outcome!="observed":
            prev,streak = None,0
            continue
        streak = streak+1 if prev==(run,b,a) else 1
        prev = run,a,b
        if streak>=8:
            pair = tuple(sorted((a,b)))
            peaks[pair] = max(peaks.get(pair,0),streak)
    return peaks


def hints(db,sha):
    # Past walks can break a tie. They never grant access or add edges.
    suspect = oscillations(db,sha)
    return {(tuple(map(int,a.split(","))),tuple(map(int,b.split(","))))
            for a,b in db.execute("""SELECT DISTINCT origin,target FROM history
                WHERE map=? AND outcome='observed' ORDER BY origin,target LIMIT 50000""",(revision(sha),))
            if tuple(sorted((a,b))) not in suspect}


def summary(db,sha):
    sha = revision(sha)
    def query(sql):
        return db.execute(sql,(sha,)).fetchone()[0]
    return dict(map=sha,oscillations=[(*k,v) for k,v in oscillations(db,sha).items()],
                plans=query("SELECT count(*) FROM plans WHERE map=?"),
                predicted_steps=query("SELECT count(*) FROM predicted JOIN plans ON plan=id WHERE map=?"),
                outcomes=dict(db.execute("SELECT outcome,count(*) FROM history WHERE map=? GROUP BY outcome",(sha,))),
                distinct_observed=query("""SELECT count(*) FROM
                  (SELECT DISTINCT origin,target FROM history WHERE map=? AND outcome='observed')"""),
                repeated=db.execute("""SELECT origin,target,count(*) AS visits FROM history
                   WHERE map=? AND outcome='observed' GROUP BY origin,target
                   HAVING count(*)>=10 ORDER BY visits DESC LIMIT 5""",(sha,)).fetchall())


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--plans",type=Path,nargs="+",default=[])
    p.add_argument("--session",type=Path)
    args=p.parse_args()
    with closing(sqlite3.connect((ROOT/"world-860.sqlite").as_uri()+"?mode=ro",uri=True)) as index:
        sha=json.loads(index.execute("SELECT body FROM summary").fetchone()[0])["sha256"][MAP]
    with closing(open_memory()) as db:
        for path in args.plans:
            save_plan(db,json.loads(path.read_text(encoding="utf-8-sig")))
        if args.session:
            import_session(db,args.session)
        print(json.dumps(summary(db,sha),indent=2))


if __name__=="__main__":
    main()
