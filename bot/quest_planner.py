"""Compile named 8.60 Rookgaard scenarios; never start a game or issue commands."""
import argparse
from contextlib import closing
import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET

from . import quest_catalog, world_memory as memory
from .field_quest import HOME, REWARDS
from .quest_chests import containers
from .quest_inventory import normalized
from .survival import State
from .survival_lab import catalog, simulate
from .world_routes import load, world

MISSIONS = {**REWARDS, "rapier":(64120,3272), "short-sword":(64130,2821),
            "studded-legs":(64131,2984), "present":(64117,2854),
            "rookgaard-torch":(64100,2920), "the-beginning":(50080,2853)}
TRADES = {
    "short-sword":("Amber","buy/amber",2821,3294,["hi","book","yes"]),
    "studded-legs":("Lee'Delle","mixed/lee_delle",2984,3362,["hi","honey flower"]),
    "present":("Seymour","buy/seymour",2856,3374,["hi","box","yes"]),
}
ALIASES = {"santiago":"the-beginning","tutorial":"the-beginning","torch":"rookgaard-torch",
           "antorcha":"rookgaard-torch","espada corta":"short-sword","regalo":"present",
           "cuchillo de combate":"combat-knife","libro del estudiante":"student-book"}
BEACH = (31976,32277,7)


def resolve(name):
    key = normalized(name)
    slug = ALIASES.get(key,key.replace(" ","-"))
    wiki = json.loads((quest_catalog.ROOT/"discovery/tibiawiki-reference-860.json").read_text("utf8"))
    matches = [q for q in wiki["entries"] if normalized(q["title"])==key]
    if any(q["classification"]=="EXCLUDED_POST_860" for q in matches):
        return "EXCLUDED_POST_860"
    if slug in MISSIONS:
        return slug
    references = json.loads((quest_catalog.ROOT/"discovery/lab-global-860.json").read_text("utf8"))
    known = any(normalized(q["name"])==key for q in references["candidates"])
    return "NEEDS_PLAN" if known or matches else "UNKNOWN_NAME"


class Pending(ValueError):
    pass


def require(condition,why):
    if not condition:
        raise Pending(why)


def check_chest(slug,record,tile,lua):
    uid,item = MISSIONS[slug]
    require(record and tile and not tile["incomplete"] and tile["house"] is None,"missing_chest")
    raw = "05"+uid.to_bytes(2,"little").hex()
    require(any(tile["ids"][slot]==record["container"] and attr in (raw,"04d007"+raw)
                for slot,attr in tile["attributes"]),"uid_or_container_mismatch")
    require(record["children"]==[item],"reward_mismatch")
    pos = "Position("+", ".join(map(str,record["pos"]))+")"
    if slug=="the-beginning":
        spec = f"[{uid}] = {{position = {pos}, item = {item}, contents = 3562}}"
        require(record["container"]==7757 and record["nested"]==[3562],"tutorial_contents")
    else:
        spec = f'[{uid}] = {{quest = "{slug}", item = {item}, position = {pos}}}'
        require(record["container"] in (2472,2473),"unexpected_container")
        require(not record["nested"] or slug=="present","unexpected_contents")
    active = re.sub(r"--[^\n]*", "", lua)
    require(active.count(spec)==1 and "action:uid(uid)" in active,"reward_script_mismatch")
    require(":set(key, true)" in active and ":get(key)" in active,"claim_guard_changed")
    if slug in TRADES:
        require(TRADES[slug][2] in record["children"]+record["nested"],"exchange_item_missing")


class Planner:
    def __init__(self,db):
        self.db = db
        self.nav = load(db)
        sha = self.nav.sources[memory.MAP]
        self.chests = containers(sha)
        if memory.MEMORY.exists():
            with closing(sqlite3.connect(memory.MEMORY.as_uri()+"?mode=ro",uri=True)) as history:
                self.nav.observed = memory.hints(history,sha)
        self.prices,self.weights = catalog(self.nav)
        self.items = {}
        for e in ET.parse(world.LAB/"items/items.xml").getroot().findall("item"):
            weight = e.find("attribute[@key='weight']")
            if weight is not None and e.get("id"):
                self.items[int(e.get("id"))] = (e.get("name"),int(weight.get("value")))

    def compile(self,slug,*,rope=False,empty=False,gold=49,reserve=0,capacity=10000,slots=10):
        require(resolve(slug)==slug,"unsupported_quest")
        tutorial = slug=="the-beginning"
        start = BEACH if tutorial else HOME
        nav = self.nav
        nav.avoid.clear()
        nav.rope = rope and not tutorial
        plan = dict(mode="PLAN_ONLY",observations="NOT_RUN",quest=slug,status="unverified",
                    client_version="8.60", historical_validation="NOT_ASSESSED",
                    scope="Santiago journal 0 to 3 only" if tutorial else "reward and return",
                    start=start,sources=dict(nav.sources),objectives=[],guards=["unclaimed","test_character"],
                    profile=dict(rope=nav.rope,gold=gold,reserve=reserve,capacity=capacity,slots=slots,
                                 stock={} if tutorial or empty else {7876:2,3600:3}))
        steps = plan["objectives"]
        here = start

        def source(path):
            raw = (world.LAB/path).read_bytes()
            plan["sources"][path] = hashlib.sha256(raw).hexdigest()
            return raw.decode("utf-8-sig")

        def travel(goal,radius=0):
            nonlocal here
            leg = nav.plan(here,goal,budget=30000,radius=radius)
            steps.append(dict(action="travel",route=leg))
            require("arrival" in leg,"route_"+leg.get("reason","unverified"))
            here = leg["arrival"]

        def npc(name):
            rows = self.db.execute("SELECT x,y,z FROM spawns WHERE kind='npc' AND name=?",(name,)).fetchall()
            require(len(rows)==1,"missing_or_ambiguous_npc")
            nav.avoid.add(rows[0])
            return rows[0]

        try:
            uid,item = MISSIONS[slug]
            chest = self.chests.get(str(uid))
            require(chest,"missing_uid")
            goal = tuple(chest["pos"])
            script = "tutorial_chests" if tutorial else "edron_rewards"
            check_chest(slug,chest,nav.lookup(goal),source("scripts/quests/alkurius/"+script+".lua"))
            nav.avoid.add(goal)
            trade = TRADES.get(slug)
            required = [item,*chest["nested"]]
            if trade:
                name,file,consume,reward,words = trade
                text = source("npc/crystalserver/shops/"+file+".lua")
                keyword = ", ".join(json.dumps(w) for w in words[1].split())
                require(f"addKeyword({{ {keyword} }}" in text,"dialogue_changed")
                require(re.search(rf"requiredItem\s*=\s*{consume},\s*rewardItem\s*=\s*{reward},",text),
                        "exchange_rule_changed")
                require("function StdModule.exchangeItem" in source("npc/lib/npcsystem/modules.lua"),
                        "exchange_handler_missing")
                required.append(reward)  # NPC grants before removing the old item
                merchant = npc(name)
            require(all(i in self.items for i in required),"unknown_reward_weight")
            weight = sum(self.items[i][1] for i in required)
            plan.update(reward=dict(id=required[-1] if trade else item,
                                    name=self.items[required[-1] if trade else item][0]),
                        required_free_capacity=weight,required_slots=1+bool(trade))
            if slug=="studded-legs":
                plan["guards"].extend(["rope","verify_premium_area_access"])
                require(nav.rope,"missing_rope")
            if tutorial:
                q = quest_catalog.load_catalog()["the_beginning_v1"]
                contract = q["lab_contract"]
                source(contract["npc_source"].removeprefix("data/"))
                require(plan["sources"][memory.MAP]==contract["world_sha256"]
                        and plan["sources"]["OTMap-spawn.xml"]==contract["spawn_xml_sha256"]
                        and plan["sources"][contract["npc_source"][5:]]==contract["npc_lua_sha256"],
                        "tutorial_revision_changed")
                mentor = npc(q["npc_name"])
                require(mentor==tuple(q["start_position"][k] for k in "xyz"),"npc_spawn_changed")
                plan["guards"].extend(contract["guards"])
                require(slots>=1 and capacity>=weight,"reward_space")
                travel((32033,32273,6))
                steps.append(dict(action="dialogue",npc="Santiago",spawn=mentor,words=["hi","yes","yes"],
                                  journal=[0,1,1,2],kv=contract["quest_kv"]))
            else:
                state = State("Rookgaard",150,150,stock=plan["profile"]["stock"].copy(),
                              gold=gold,reserve=reserve,capacity=capacity,slots=slots)
                supply = simulate(self.db,nav,self.prices,self.weights,state,start)
                plan["supplies"] = supply
                require(not supply.get("stop") and supply.get("next",supply["plan"])["action"]=="resume",
                        supply.get("stop") or supply["plan"].get("reason","supplies_pending"))
                require(state.capacity>=weight and state.slots>=plan["required_slots"],"reward_space")
            if tutorial:
                travel((32032,32277,5))
            else:
                travel(goal,1)
            steps.append(dict(action="claim_once",uid=uid,chest=chest,delta={item:1},
                              kv=[slug,"chests" if tutorial else "chest",str(uid)],expected=True))
            steps.append(dict(action="repeat_check",uid=uid,delta={item:0},
                              message="The chest is empty." if tutorial else "You have already claimed this reward."))
            if trade:
                if consume in chest["nested"]:
                    steps.append(dict(action="inspect_container",container=item,required_item=consume))
                if slug=="studded-legs":
                    counter = (merchant[0]+1,merchant[1],merchant[2])
                    table = nav.lookup(counter)
                    require(table and table["house"] is None and not table["attributes"]
                            and any(nav.physics.get(i,{}).get("name")=="table" for i in table["ids"]),
                            "counter_unverified")
                    travel((merchant[0]+2,merchant[1],merchant[2]))
                    steps.append(dict(action="verify_counter_focus",table=counter,npc=name))
                else:
                    travel(merchant,1)
                steps.append(dict(action="exchange",npc=name,spawn=merchant,words=words,
                                  delta={consume:-1,reward:1},require_focus=True))
            if tutorial:
                travel((32033,32273,6))
                steps.append(dict(action="dialogue",npc="Santiago",words=["hi"],journal=[2,3],
                                  inventory={3562:1},kv=contract["quest_kv"]))
            else:
                travel(start)
                steps.append(dict(action="verify_return",position=start,reward_delta=1,
                                  item=plan["reward"]["id"],combat_lock=False))
            plan["status"]="candidate"
        except Pending as exc:
            plan["reason"]=str(exc)
        return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline QA mission planner")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("name",nargs="?")
    target.add_argument("--all",action="store_true")
    parser.add_argument("--rope",action="store_true")
    parser.add_argument("--empty",action="store_true",help="No starting health potions or bread")
    parser.add_argument("--gold",type=int,default=49)
    parser.add_argument("--reserve",type=int,default=0)
    parser.add_argument("--capacity",type=int,default=10000,help="Free capacity in hundredths of oz")
    parser.add_argument("--slots",type=int,default=10)
    args=parser.parse_args(argv)
    if min(args.gold,args.reserve,args.capacity,args.slots)<0 or args.gold<args.reserve:
        parser.error("Invalid capacity or reserve")
    names = [resolve(k) for k in MISSIONS] if args.all else [resolve(args.name)]
    if any(k not in MISSIONS for k in names):
        print(json.dumps(dict(status=next(k for k in names if k not in MISSIONS),supported=list(MISSIONS),observations="NOT_RUN")))
        return 2
    directory = memory.ROOT/"quest-plans"
    directory.mkdir(exist_ok=True)
    pending = False
    reports = []
    with closing(sqlite3.connect((memory.ROOT/"world-860.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
        planner = Planner(db)
        for slug in names:
            q = planner.compile(slug,rope=args.rope,empty=args.empty,gold=args.gold,
                                reserve=args.reserve,capacity=args.capacity,slots=args.slots)
            path = directory/(slug+"-"+memory.digest(q)[:16]+".json")
            path.write_text(json.dumps(q,indent=2,ensure_ascii=False),encoding="utf8")
            pending |= q["status"]!="candidate"
            reports.append(dict(quest=slug,status=q["status"],scope=q["scope"],reason=q.get("reason"),
                                  observations=q["observations"],reward=q.get("reward"),
                                  steps=sum(len(o["route"]["steps"]) for o in q["objectives"] if "route" in o),
                                  report=path.name))
            print(json.dumps(reports[-1]))
    if args.all:
        (directory/"batch-860.json").write_text(json.dumps(dict(
            mode="PLAN_ONLY", observations="NOT_RUN", reports=reports),indent=2),encoding="utf8")
    return 2 if pending else 0


if __name__=="__main__":
    raise SystemExit(main())
