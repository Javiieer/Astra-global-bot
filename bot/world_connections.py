"""Read-only transition inventory for the indexed QA map, written as JSON lines."""
from collections import Counter
import json
import sqlite3
import zlib

from .world_routes import load, world, SPECIAL


def inventory(db, nav):
    for z,sx,sy,body in db.execute("SELECT z,sx,sy,body FROM sectors"):
        for slot, values in json.loads(zlib.decompress(body)).items():
            terrain, ids = values[:2]
            if terrain not in ("floor_change","door","teleport") and SPECIAL.isdisjoint(ids):
                continue
            dy,dx = divmod(int(slot),16)
            pos = (sx*16+dx,sy*16+dy,z)
            tile = nav.lookup(pos)
            target, action, req = nav.transition(pos,tile)
            yield dict(pos=pos,terrain=terrain,ids=ids,attributes=tile["attributes"],
                       action=action,expected=target,requirement=req,
                       status="candidate" if target else "unverified")


def main():
    path = world.LAB.parents[2]/"world-860.sqlite"
    db = sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        nav = load(db,rope=True)
        print(json.dumps(dict(mode="PLAN_ONLY",sources=nav.sources,level=1,rope=True,keys=[])))
        counts = Counter()
        for row in inventory(db,nav):
            counts[row["action"] or "unverified"] += 1
            print(json.dumps(row))
        print(json.dumps(dict(totals=counts)))
    finally:
        db.close()


if __name__ == "__main__":
    main()
