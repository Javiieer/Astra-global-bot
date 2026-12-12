"""Plan a local first-hunt circuit from the verified bridge checkpoint."""
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
from bot.terrain_lab import classify, plan, read_items, read_region
from bot.rookgaard_training_memory import DB, recommend

def main():
    d=Path(sys.argv[1])/"data"
    items=read_items(d/"items/items.otb",d/"items/items.xml")
    mode=sys.argv[2] if len(sys.argv)==3 else "default"
    broad=mode=="cave-rotation"
    tiles=read_region(d/"world/OTMap-ClientID.otbm",(32058,32185,32130,32257) if broad else (32067,32198,32122,32251),[6,7,8,9] if broad else [6,7,8])
    for t in tiles.values():
        classify(t,items)
    bridge=(32075,32246,7)
    temple=(32097,32220,7)
    initial=plan(tiles,bridge,temple,0,avoid=[(32096,32219,7)],max_steps=100)
    if not initial:
        raise SystemExit("No verified path from bridge to temple")
    choices=[]
    spawns=((32090,32219,8),(32098,32210,8)) if len(sys.argv)==3 and sys.argv[2]=="west" else ((32090,32219,8),(32098,32210,8),(32107,32218,8),(32101,32233,8),(32117,32219,8))
    if broad:
        found=[]
        for group in ET.parse(d/"world/OTMap-spawn.xml").getroot():
            if "centerx" not in group.attrib: continue
            x,y,z=(int(group.get(k)) for k in ("centerx","centery","centerz"))
            if not (32058<=x<=32130 and 32185<=y<=32257 and z in (8,9)): continue
            for entry in group:
                n=entry.get("name","").lower()
                if entry.tag!="monster" or n not in {"rat","cave rat"}: continue
                point=(x+int(entry.get("x","0")),y+int(entry.get("y","0")),z)
                if point not in tiles or (z==8 and abs(point[0]-32117)+abs(point[1]-32219)<=5): continue
                found.append((point,n))
        spawns=tuple({p for p,_ in found})
        species=dict(found)
    else:
        species={p:"rat" for p in spawns}
    history={r["route"]:r for r in recommend(DB)} if broad else {}
    for spawn in spawns:
        remembered=history.get(species[spawn]+"@"+",".join(map(str,spawn)))
        if remembered and not remembered["repeat_allowed"]:
            # Do not retry a known bad/fragile route through automatic selection.
            # An operator can still run a separate supervised experiment.
            continue
        x,y,z=spawn
        for spot in ((x+1,y,z),(x-1,y,z),(x,y+1,z),(x,y-1,z)):
            a=plan(tiles,temple,spot,0,avoid=[spawn,(32096,32219,7)],max_steps=66 if broad else 46)
            b=plan(tiles,spot,temple,0,avoid=[spawn,(32096,32219,7)],max_steps=66 if broad else 46)
            if a and b:
                nearby=sum(1 for p in spawns if p[2]==z and abs(p[0]-x)+abs(p[1]-y)<=4)
                score=len(a)+len(b)-(8 if species[spawn]=="cave rat" else 0)-min(nearby,4)*3
                choices.append((score,spot,spawn,a,b))
    if not choices:
        raise SystemExit("No reversible route to a nearby rat spawn")
    _,spot,spawn,out,back=min(choices,key=lambda q:(q[0],q[1],q[2]))
    arr=lambda t:"{"+",".join(map(str,t))+"}"
    lines=["local villageRatSpot = "+arr(spot),"local villageRatSpawn = "+arr(spawn),
           'local villageHuntSpecies = "'+species[spawn]+'"']
    for name,edges in (("villageTemple",initial),("villageRatOut",out),("villageRatBack",back)):
        lines.append("local "+name+" = {")
        for e in edges:
            lines.append('  {"walk",'+arr(e["enter"])+","+arr(e["expected"])+"},")
        lines.append("}")
    print("\n".join(lines))

if __name__=="__main__":
    main()
