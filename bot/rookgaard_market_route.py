"""Generate a village-only market circuit from the pinned map and NPC spawns."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from bot.terrain_lab import classify, plan, read_items, read_region

def main():
    d = Path(sys.argv[1]) / "data"
    academy = len(sys.argv)>2 and sys.argv[2]=="academy"
    berries = len(sys.argv)>2 and sys.argv[2]=="berries"
    supplies_return = len(sys.argv)>2 and sys.argv[2]=="supply-return"
    bounds = (32028, 32138, 32163, 32267) if supplies_return else ((32042, 32168, 32139, 32255) if berries else (32070, 32185, 32124, 32234))
    tiles = read_region(d/"world/OTMap-ClientID.otbm", bounds, [7])
    items = read_items(d/"items/items.otb", d/"items/items.xml")
    for tile in tiles.values():
        classify(tile, items)
    temple = (32097,32220,7)
    npc = {}
    avoid = set()
    for zone in ET.parse(d/"world/OTMap-spawn.xml").getroot():
        if zone.get("centerz") != "7":
            continue
        x,y = (int(zone.get(k)) for k in ("centerx","centery"))
        for entry in zone:
            name = entry.get("name","").lower()
            p = (x+int(entry.get("x","0")),y+int(entry.get("y","0")),7)
            if p not in tiles:
                continue
            if entry.tag=="npc":
                avoid.add(p)
                if name in {"obi","tom","seymour"}:
                    if name in npc: raise ValueError("multiple eligible "+name)
                    npc[name]=p
            elif entry.tag=="monster" and name not in {"chicken","rabbit","deer","sheep","pig"}:
                avoid.update((p[0]+a,p[1]+b,7) for a in (-1,0,1) for b in (-1,0,1))
    pos = temple
    legs=[]
    if academy and npc.get("seymour")!=(32103,32195,7):
        raise SystemExit("Seymour spawn changed")
    stops=(("academy",(32103,32196,7),0),) if academy else (("marketObi",npc["obi"],2),("marketTom",npc["tom"],2))
    if berries:
        candidates=[]
        for bush,tile in tiles.items():
            if 3699 not in tile.ids or bush in avoid: continue
            for dx,dy in ((1,0),(0,1),(-1,0),(0,-1)):
                action_tile=(bush[0]+dx,bush[1]+dy,7)
                a=plan(tiles,temple,action_tile,0,same_floor=True,avoid=avoid|{bush},max_steps=65)
                b=plan(tiles,action_tile,temple,0,same_floor=True,avoid=avoid|{bush},max_steps=65)
                if a and b: candidates.append((len(a)+len(b),bush,action_tile))
        if not candidates: raise SystemExit("No safe surface route to a fruiting blueberry bush")
        _,bush,action_tile=min(candidates)
        avoid.add(bush)
        stops=(("berryPatch",action_tile,0),)
        print("local marketBerryBush = {"+",".join(map(str,bush))+"}")
    if supplies_return:
        pos=(32099,32186,7)
        avoid.add((32098,32186,7))
        stops=()
        print("local marketSupplyReturn = true")
    for name,target,radius in (*stops,("marketBack",temple,0)):
        path=plan(tiles,pos,target,radius,same_floor=True,avoid=avoid,max_steps=135 if supplies_return else 80)
        if not path and supplies_return:
            # No verified detour exists here. Allow a live occupancy check at
            # the old bottleneck, not a blind retry of a blocked tile.
            print("local marketRecheckBottleneck = true")
            path=plan(tiles,pos,target,radius,same_floor=True,avoid=avoid-{(32098,32186,7)},max_steps=75)
        if not path:
            raise SystemExit("No movement-only surface route for "+name)
        pos=path[-1]["expected"]
        legs.append((name,path))
    print("local marketAcademyOnly = "+str(academy).lower())
    print("local marketRoutes = {")
    for name,path in legs:
        print(name+"={")
        for edge in path:
            point=",".join(map(str,edge["expected"]))
            print("{"+point+"},")
        print("},")
    print("}")

if __name__ == "__main__":
    main()
