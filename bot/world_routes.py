"""Bounded offline scout navigation. Never sends client commands."""
import argparse
from contextlib import closing
from collections import Counter
from functools import lru_cache
import hashlib
import heapq
import json
import re
import sqlite3
import struct

from . import world_snapshot as world
from .terrain_lab import Tile, destination

# Reviewed Mateuz QA semantics. Changes require a new review, never execute Lua here.
RULES = {
    "lib/core/doors.lua": "b553ab22c33e938ce88607df28c1c505a4da224d00576294c76224742c33997f",
    "lib/core/position.lua": "14760283ba2294cc115f5bbd9f51856b04118ce311f2550c59422056e26dde99",
    "lib/core/tile.lua": "56a3e9a1d7e5ca5fd941883c17fa87b9229e6449c94db7d61dfd3d6ab799f401",
    "lib/core/actionids.lua": "c4e0796af8a1680485d6e4ba1b55a29ef04a885dee83ec7ccc46ac7fda3be2c3",
    "scripts/actions/others/doors.lua": "643db1658cffd6349839d6b9645633adb925aa81dbdc7cc182cdabec9b36e91d",
    "scripts/actions/others/teleport.lua": "ba001b604d77868ecf9c9269e74746b31175421f8927ee7109c1b669464ee90a",
    "scripts/lib/register_actions.lua": "38cd54fa6e558330c9e5b4d50db4fedaaeb1a76fb7c911f4feb046fa3ee56071",
    "scripts/movements/system/forge_instance_portal.lua": "f7400d4c0bc6af654a487b5cb903950fd92137cb888a01d77f990cb017a42a76",
}
UP = {1948,1968,5542,20474,20475,31262,34243,48493,48494,50122,50123}
DOWN = {435,1931}
ROPE = {386,421,7762,12202,12936,14238,17238,23363,21965,21966,21967,21968,14435,12935}
SPECIAL = UP | DOWN | ROPE
DIRS = ((1,0),(0,1),(-1,0),(0,-1))


def door_table(text):
    result = {}
    for family in ("Key","Custom","Quest","Level"):
        body = text.split(family+"DoorTable = {",1)[1].split("\n}",1)[0]
        for state, number in re.findall(r"(locked|closed|open)Door\s*=\s*(\d+)",body):
            result[int(number)] = family, state
    return result


def plain(t):
    return (t and t["terrain"] == "ground" and t["house"] is None
            and not t["attributes"] and not t["incomplete"])


class Navigator:
    def __init__(self, lookup, doors, *, level=1, keys=(), rope=False, avoid=()):
        self.lookup, self.doors = lookup, doors
        self.level, self.keys, self.rope = level, set(keys), rope
        self.avoid = set(avoid)
        self.physics = {}
        self.observed = set()

    def get(self, pos):
        # Adapter for the existing TFS floor-change resolver.
        t = self.lookup(pos)
        if not t:
            return None
        allowed = not t["attributes"] and t["house"] is None and not t["incomplete"]
        solid = any(self.physics.get(i,{}).get("solid") for i in t["ids"])
        return Tile(t["ids"], terrain=t["terrain"] if allowed else "unknown",
                    flags=tuple(t["flags"]), passable=allowed and not solid)

    __getitem__ = get

    def door(self, p, t):
        if self.physics and not any(self.physics.get(k,{}).get("ground") for k in t["ids"]):
            return None, "door_ground_unverified"
        matches = [(i, self.doors[k]) for i,k in enumerate(t["ids"]) if k in self.doors]
        if len(matches) != 1:
            return None, "door_unmapped"
        idx, (family,state) = matches[0]
        if any(self.physics.get(k,{}).get("solid") for i,k in enumerate(t["ids"]) if i != idx):
            return None, "door_obstruction"
        aid = 0
        if t["attributes"]:
            if len(t["attributes"]) != 1:
                return None, "door_attributes"
            slot, raw = t["attributes"][0]
            if slot != idx or len(raw) != 6 or not raw.startswith("04"):
                return None, "door_attributes"
            aid = int.from_bytes(bytes.fromhex(raw[2:]),"little")
        if aid == 1001:
            if p == (32396,32225,7) and t["ids"][idx] in (1632,1633):
                return "xodet_door", "forge_exception:1633"
            return None, "forge_aid:1001"
        if family == "Quest":
            return None, f"quest_access:{aid}"
        if family == "Level":
            if aid <= 1000 or aid == 1020 or aid >= 2000:
                return None, f"special_level_access:{aid}"
            return ("level_door" if self.level >= aid-1000 else None), f"level:{aid-1000}"
        if state == "locked":
            return ("unlock" if aid and aid in self.keys else None), f"key:{aid}"
        if aid:
            return None, f"scripted_door:{aid}"
        return ("enter_door" if state == "open" else "open_door"), "public_door"

    def transition(self, p, t):
        """Return tentative landing, action, requirement or reason for withholding."""
        x,y,z = p
        kind = t["terrain"]
        if t["house"] is not None or t["incomplete"]:
            return None, None, "private_or_incomplete"
        if kind == "door":
            action, reason = self.door(p,t)
            return (p if action else None), action, reason
        if kind == "teleport":
            attrs = t["attributes"]
            if len(attrs) != 1 or not re.fullmatch("08[0-9a-f]{10}",attrs[0][1]):
                return None, None, "portal_script_or_unknown"
            if self.physics and self.physics.get(t["ids"][attrs[0][0]],{}).get("kind") != "teleport":
                return None, None, "portal_item_unknown"
            target = struct.unpack("<HHB", bytes.fromhex(attrs[0][1][2:]))
            if not all(target[:2]) or target[2] > 15:
                return None, None, "portal_destination_missing"
            action, requirement = "teleport", "static_destination"
        elif t["attributes"]:
            return None, None, "unreviewed_attributes"
        elif kind == "floor_change":
            target = destination(self,p)
            action, requirement = "floor_change", "floor_flags"
        elif kind in ("ground","solid","restricted") and not SPECIAL.isdisjoint(t["ids"]):
            if not DOWN.isdisjoint(t["ids"]):
                target, action, requirement = (x,y,z+1),"use_down","use"
            else:
                needs_rope = not ROPE.isdisjoint(t["ids"])
                if needs_rope and not self.rope:
                    return None, None, "rope"
                target = (x,y+1,z-1)
                action, requirement = ("use_rope","rope") if needs_rope else ("use_up","use")
        else:
            return None, None, kind
        if not target or not plain(self.lookup(target)):
            return None, None, "landing_unverified"
        return target, action, requirement

    def edges(self, pos, seen):
        x,y,z = pos
        for dx,dy in (*DIRS,(0,0)):
            enter = (x+dx,y+dy,z)
            if enter in self.avoid:
                continue
            t = self.lookup(enter)
            if not t:
                yield enter,None,None,"not_indexed"
            elif plain(t):
                if enter not in seen:
                    yield enter,enter,"walk",None
                # A ladder or rope spot can be used even if already visited on foot.
                if not SPECIAL.isdisjoint(t["ids"]):
                    yield enter,*self.transition(enter,t)
            elif enter not in seen:
                yield enter,*self.transition(enter,t)

    def plan(self, start, goal, budget=100000, radius=0):
        """Goal-directed best-first search. No optimality or reachability guarantee."""
        reasons, examples = Counter(), {}
        report = dict(start=start, goal=goal, radius=radius, status="unverified", expanded=0,
                      observations="NOT_RUN", frontier=reasons, examples=examples, steps=[])
        if not plain(self.lookup(start)) or start in self.avoid:
            return dict(report, reason="start_unverified")
        if not radius and (not plain(self.lookup(goal)) or goal in self.avoid):
            return dict(report, reason="goal_unverified")
        gx,gy,gz = goal
        queue = [(0,0,0,start)]
        seen = {start:None}
        while queue:
            if report["expanded"] >= budget:
                return dict(report,reason="budget_exhausted")
            _, _, cost, pos = heapq.heappop(queue)
            report["expanded"] += 1
            x,y,z = pos
            if z == gz and max(abs(x-gx),abs(y-gy)) <= radius and plain(self.lookup(pos)):
                steps = []
                while seen[pos]:
                    prev, enter, action, req = seen[pos]
                    step = dict(origin=prev, enter=enter, expected=pos, action=action)
                    if action == "walk" and (prev,pos) in self.observed:
                        step["historical_walk"] = True
                    if action != "walk":
                        step.update(requirement=req, evidence=self.lookup(enter))
                    steps.append(step)
                    pos = prev
                return dict(report,status="candidate",steps=steps[::-1],arrival=(x,y,z))
            for enter,after,action,req in self.edges(pos,seen):
                if not after:
                    if req != "solid":
                        reasons[req] += 1
                        examples.setdefault(req,enter)
                    continue
                if after in seen or after in self.avoid:
                    continue
                seen[after] = (pos,enter,action,req)
                dist = abs(after[0]-gx)+abs(after[1]-gy)+12*abs(after[2]-gz)
                step_cost = cost + (1 if action=="walk" else 3)
                known = action == "walk" and (pos,after) in self.observed
                heapq.heappush(queue,(step_cost+2*dist,int(not known),step_cost,after))
        return dict(report,reason="no_candidate")


def load(db, data=world.LAB, **profile):
    meta = json.loads(db.execute("SELECT body FROM summary").fetchone()[0])
    if meta["version"] != world.FORMAT or meta["sha256"] != world.hashes(world.sources(data)):
        raise ValueError("Stale snapshot. Run python -m bot.world_snapshot build")
    for path, digest in RULES.items():
        if hashlib.sha256((data/path).read_bytes()).hexdigest() != digest:
            raise ValueError("Review changed rule: "+path)
    doors = door_table((data/"lib/core/doors.lua").read_text(encoding="utf8"))
    @lru_cache(96)
    def cached(sx,sy,z):
        return world.sector(db,sx,sy,z)

    def lookup(pos):
        x,y,z = pos
        return cached(x//16,y//16,z).get(pos)
    nav = Navigator(lookup,doors,**profile)
    nav.physics = {k:json.loads(v) for k,v in db.execute("SELECT id,properties FROM items")
                   if '"ground": true' in v or '"solid": true' in v or '"kind": "teleport"' in v}
    nav.sources = dict(meta["sha256"], **RULES)
    return nav


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start",nargs=3,type=int,required=True)
    p.add_argument("--goal",nargs=3,type=int)
    p.add_argument("--round-trip",action="store_true")
    p.add_argument("--rope",action="store_true")
    p.add_argument("--key",type=int,action="append",default=[])
    p.add_argument("--level",type=int,default=1)
    p.add_argument("--avoid",nargs=3,type=int,action="append",default=[])
    p.add_argument("--budget",type=int,default=100000)
    p.add_argument("--radius",type=int,choices=(0,1),default=0)
    p.add_argument("--no-memory",action="store_true")
    p.add_argument("--full",action="store_true")
    args = p.parse_args()
    if not 1 <= args.budget <= 100000:
        p.error("budget must be 1..100000")
    path = world.LAB.parents[2]/"world-860.sqlite"
    db = sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        start = tuple(args.start)
        profile = dict(level=args.level,rope=args.rope,keys=args.key,avoid=list(map(tuple,args.avoid)))
        nav = load(db,**profile)
        result = dict(mode="PLAN_ONLY",profile=profile,sources=nav.sources)
        if args.goal:
            from . import world_memory as memory
            if not args.no_memory and memory.MEMORY.exists():
                with closing(sqlite3.connect(memory.MEMORY.as_uri()+"?mode=ro",uri=True)) as history:
                    nav.observed = memory.hints(history,nav.sources[memory.MAP])
            outbound = nav.plan(start,tuple(args.goal),args.budget,args.radius)
            legs = [outbound]
            if args.round_trip and "arrival" in outbound:
                legs.append(nav.plan(outbound["arrival"],start,args.budget))
            result["legs"] = legs
            if not args.no_memory:
                with closing(memory.open_memory()) as history:
                    result["plan_id"] = memory.save_plan(history,result)
            for leg in legs:
                leg["historical_walks"] = sum(bool(s.get("historical_walk")) for s in leg["steps"])
                leg["count"] = len(leg["steps"])
                if not args.full:
                    leg["steps"] = [s for s in leg["steps"] if s["action"] != "walk"]
        else:
            tile = nav.lookup(start)
            result.update(pos=start,tile=tile,transition=nav.transition(start,tile) if tile else None)
        print(json.dumps(result,indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
