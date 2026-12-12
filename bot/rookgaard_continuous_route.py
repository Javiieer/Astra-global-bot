"""Emit a pinned surface-only map for the continuous local scout."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from bot.terrain_lab import classify, read_items, read_region

def main():
    d=Path(sys.argv[1])/"data"
    tiles=read_region(d/"world/OTMap-ClientID.otbm",(32066,32174,32125,32240),[7])
    items=read_items(d/"items/items.otb",d/"items/items.xml")
    denied=set()
    for zone in ET.parse(d/"world/OTMap-spawn.xml").getroot():
        if zone.get("centerz")!="7": continue
        x,y=int(zone.get("centerx")),int(zone.get("centery"))
        for child in zone:
            if child.tag!="monster" or child.get("name","").lower() in {"rabbit","deer","chicken","sheep","pig","cat"}: continue
            a,b=x+int(child.get("x","0")),y+int(child.get("y","0"))
            denied.update((a+dx,b+dy,7) for dx in range(-2,3) for dy in range(-2,3))
    def arr(p):
        return "{"+",".join(map(str,p))+"}"
    ground=[]
    for p,t in sorted(tiles.items()):
        classify(t,items)
        if t.terrain=="ground" and p not in denied: ground.append(p)
    if (32098,32186,7) not in ground or (32097,32220,7) not in ground:
        raise SystemExit("Expected scout checkpoint or temple outside safe map")
    # Locations are objectives, not pre-programmed lists of moves.
    goals=((32097,32220,7),(32083,32201,7),(32107,32205,7),(32103,32196,7),
           (32097,32215,7),(32104,32214,7),(32101,32213,7),(32092,32208,7),
           (32100,32203,7),(32089,32203,7),(32100,32193,7),(32104,32198,7))
    print("local continuousGround = {")
    for p in ground: print(arr(p)+",")
    print("}\nlocal continuousGoals = {")
    for p in goals:
        if p in ground: print(arr(p)+",")
    print("}")

if __name__=="__main__":
    main()
