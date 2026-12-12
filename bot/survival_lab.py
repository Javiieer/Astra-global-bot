"""Local QA scenarios for supplies. Simulated receipts never enter scout history."""
from contextlib import closing
import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET

from . import world_memory as memory
from .world_routes import load, world
from .survival import State, Survival, OFFERS


def catalog(nav):
    root = world.LAB
    prices,weights = {},{}
    for shop in sorted({shop for shop,_ in OFFERS.values()}):
        path = root/"npc/crystalserver/shops/mixed"/(shop.lower()+".lua")
        nav.sources[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        for item,price in re.findall(r"clientId\s*=\s*(\d+),\s*buy\s*=\s*(\d+)",path.read_text(encoding="utf8")):
            prices[shop,int(item)] = int(price)
    for elem in ET.parse(root/"items/items.xml").getroot().iterfind("item"):
        item = int(elem.get("id","0"))
        if item in OFFERS:
            weights[item] = int(elem.find("attribute[@key='weight']").get("value"))
    return prices,weights


def approach(nav,origin,vendor):
    x,y,z = vendor
    adjacent = nav.plan(origin,vendor,budget=1200,radius=1)
    if "arrival" in adjacent:
        return adjacent,"adjacent"
    # A table is an interaction candidate only. Never route through it.
    for dx,dy in ((0,1),(1,0),(-1,0),(0,-1)):
        tile = nav.lookup((x+dx,y+dy,z))
        if not tile or tile["house"] is not None or tile["attributes"]:
            continue
        if not any(nav.physics.get(i,{}).get("name")=="table" for i in tile["ids"]):
            continue
        for offset in (0,1,-1):
            target = x+2*dx+offset*dy,y+2*dy+offset*dx,z
            leg = nav.plan(origin,target,budget=3000)
            if leg["status"]=="candidate":
                return leg,"counter"
    return adjacent,"adjacent"


def simulate(db,nav,prices,weights,state,origin):
    brain = Survival()
    plan = brain.tick(state,prices,weights)
    result = dict(mode="SIMULATED",observations="NOT_RUN",town=state.town,origin=origin,
                  level=state.level,vocation=state.vocation,reserve=state.reserve,initial_gold=state.gold,plan=plan,legs=[],receipts=[])
    if plan["action"]!="restock":
        return result
    here = origin
    vendor = None
    for order in plan["orders"]:
        shop,item = order["shop"],order["item"]
        if vendor!=shop:
            positions = db.execute("""SELECT x,y,z FROM spawns WHERE kind='npc' AND name=?
                AND z=? AND abs(x-?)<=100 AND abs(y-?)<=100""",
                (shop,origin[2],origin[0],origin[1])).fetchall()
            if len(positions)!=1:
                return dict(result,stop="ambiguous_spawn")
            pos = positions[0]
            nav.avoid.add(pos)
            leg,access = approach(nav,here,pos)
            result["legs"].append(dict(shop=shop,spawn=pos,approach=access,route=leg))
            if "arrival" not in leg:
                return dict(result,stop="route_unverified")
            here,vendor = leg["arrival"],shop
        request = brain.tick(state,prices,weights,trade=shop)
        if request["action"]!="buy" or request["item"]!=item or request["cost"]!=order["cost"]:
            return dict(result,stop="order_changed")
        # Synthetic next observation with stock, budget and capacity deltas.
        state.stock[item] = state.stock.get(item,0)+order["qty"]
        state.gold -= order["cost"]
        state.capacity -= order["weight"]
        state.slots -= order["qty"]
        state.now += 800
        receipt = brain.tick(state,prices,weights)
        result["receipts"].append(receipt)
        if receipt["action"]!="receipt":
            return dict(result,stop="missing_receipt")
    back = nav.plan(here,origin,budget=6000)
    result["legs"].append(dict(route=back))
    result.update(final_gold=state.gold,remaining_capacity=state.capacity,inventory=state.stock)
    if back.get("arrival")!=origin:
        return dict(result,stop="return_unverified")
    result["next"] = brain.tick(state,prices,weights)
    return result


def escape(nav, origin, refuge, occupied):
    """Never treat an unlocated attacker or missing refuge as a safe escape."""
    if not occupied or not refuge or origin==refuge:
        return dict(status="unverified",reason="insufficient_escape_data")
    old = nav.avoid.copy()
    try:
        nav.avoid.update(occupied)
        return nav.plan(origin,refuge,budget=4000)
    finally:
        nav.avoid = old


def main():
    with closing(sqlite3.connect((memory.ROOT/"world-860.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
        nav = load(db)
        prices,weights = catalog(nav)
        if memory.MEMORY.exists():
            with closing(sqlite3.connect(memory.MEMORY.as_uri()+"?mode=ro",uri=True)) as history:
                nav.observed = memory.hints(history,nav.sources[memory.MAP])
        trials = []
        cases = [
            (State("Rookgaard",150,150,gold=69,reserve=20,capacity=5000,slots=8),(32097,32220,7)),
            (State("Thais",220,220,50,50,vocation=1,level=15,gold=383,reserve=100,
                   capacity=7000,slots=10),(32369,32241,7)),
            (State("Thais",2015,2015,650,650,vocation=4,level=130,gold=1041,reserve=100,
                   capacity=7000,slots=10),(32369,32241,7))]
        for state,start in cases:
            nav.avoid.clear()
            nav.level = state.level
            trial = simulate(db,nav,prices,weights,state,start)
            trials.append(trial)
            print(state.town,state.level,trial.get("stop",trial.get("next")),trial.get("final_gold"),
                  [(leg.get("shop"),leg["route"].get("arrival"),len(leg["route"]["steps"])) for leg in trial["legs"]])
        # Reuse an actual indexed route and simulate a new threat on the next tile.
        nav.level = 1
        nav.avoid.clear()
        outbound = trials[0]["legs"][0]["route"]["steps"] if trials[0]["legs"] else []
        retreat = dict(status="unverified")
        if len(outbound)>10:
            scout = State("Rookgaard",125,150,threats=("rat","rat"),fighting=True)
            decision = Survival().tick(scout,prices,weights)
            if decision["action"]=="retreat":
                occupied = [outbound[10]["expected"]]
                retreat = escape(nav,outbound[10]["origin"],trials[0]["origin"],occupied)
                retreat.update(decision=decision,occupied=occupied)
        print("Retreat",retreat["status"],len(retreat.get("steps",[])))
        report = memory.ROOT/"survival-860.json"
        report.write_text(json.dumps(dict(mode="SIMULATED",sources=nav.sources,trials=trials,retreat=retreat),indent=2),encoding="utf8")
        if retreat["status"]!="candidate" or any(t.get("next",{}).get("action")!="resume" for t in trials):
            raise SystemExit("Check simulation report")


if __name__=="__main__":
    main()
