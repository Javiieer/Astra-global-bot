"""Compile routes for the clean, bounded Rookgaard first-chest scenario."""
import sys
from pathlib import Path
from bot.terrain_lab import read_items, read_region, classify, plan

def main():
    d=Path(sys.argv[1])/"data"
    items=read_items(d/"items/items.otb",d/"items/items.xml")
    tiles=read_region(d/"world/OTMap-ClientID.otbm",(31967,32260,32043,32286),[5,6,7,8])
    for tile in tiles.values():
        classify(tile,items)
    phase=sys.argv[2] if len(sys.argv)==3 else "beach"
    if phase=="after_chest":
        route=plan(tiles,(32031,32270,6),(32033,32273,6),0,max_steps=24,
                   avoid=[(32031,32271,6),(32032,32274,6)])
        if not route: raise SystemExit("No route to Santiago after chest")
        print("local labAfterFirstChest = {")
        for e in route:
            print("  {"+",".join("{"+",".join(map(str,e[k]))+"}" for k in ("from","enter","expected"))+"},")
        print("}")
        return
    resumed=phase=="resume"
    start=(32032,32273,6) if resumed else (31976,32277,7)
    greeting=start if resumed else (32033,32273,6)
    nodes=[start,greeting,(32032,32277,5),greeting]
    avoid=[(32032,32274,6),(32033,32273,6)] if resumed else []
    out=[]
    for name,a,b,size in zip(("labBeach","labFirstChest","labFirstReturn"),nodes,nodes[1:],(60,6,6)):
        route=[] if a==b else plan(tiles,a,b,0,max_steps=146,avoid=avoid)
        if route is None or (len(route)>30 if resumed else len(route)!=size) or (route and route[-1]["expected"]!=b):
            raise SystemExit(f"Unexpected clean tutorial route: {name}")
        out.append("local "+name+" = {")
        for e in route:
            out.append("  {"+",".join("{"+",".join(map(str,e[k]))+"}" for k in ("from","enter","expected"))+"},")
        out.append("}")
    print("\n".join(out))

if __name__=="__main__":
    main()
