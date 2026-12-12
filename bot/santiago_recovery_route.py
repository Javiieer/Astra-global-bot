"""Compile the bounded, normal walking and ladder route from the saved cave position."""
import sys
from pathlib import Path
from bot.terrain_lab import classify, digest, plan, read_items, read_region

def main():
    base = Path(sys.argv[1])
    world = base / "data"
    m = world / "world/OTMap-ClientID.otbm"
    otb = world / "items/items.otb"
    xml = otb.with_suffix(".xml")
    files = {
        m: "e28aca8065b44d8910c9fb20790d2ef5b54590c1ab2cd1985a576967a3dbfc4a",
        otb: "fbba97522dc39cc927a765c4d7ea916df29c9f3cf49a652e1402956904f0c45e",
        xml: "5f91390201f3c4c8548e99bd4ea7a8cc6e4cf8e31d92d97ccb941417f6a9bac7",
        world / "scripts/actions/others/teleport.lua": "ba001b604d77868ecf9c9269e74746b31175421f8927ee7109c1b669464ee90a",
    }
    if any(digest(f) != h for f, h in files.items()):
        raise ValueError("recovery input mismatch")
    items = read_items(otb, xml)
    tiles = read_region(m,(32022,32269,32052,32302),range(5,10))
    for tile in tiles.values():
        classify(tile,items)
    a=(32038,32295,9)
    out=["local labRecoveryRoute = {"]
    def arr(p):
        return "{"+",".join(map(str,p))+"}"
    for goal,dest in [((32035,32285,9),(32035,32286,8)),
                      ((32038,32273,8),(32038,32274,7)),
                      ((32033,32273,6),None)]:
        route=plan(tiles,a,goal,0,max_steps=30)
        if not route:
            raise ValueError("no exact recovery route")
        for edge in route:
            out.append("  {"+",".join(arr(edge[k]) for k in ("from","enter","expected"))+"},")
        if dest:
            if 1948 not in tiles[goal].ids or tiles[dest].terrain!="ground":
                raise ValueError("unverified ladder or landing tile")
            out.append("  {"+arr(goal)+","+arr(goal)+","+arr(dest)+",ladder=true},")
        a=dest
    if any(digest(f) != h for f, h in files.items()):
        raise ValueError("recovery inputs changed")
    print("\n".join(out+["}"]))
if __name__=="__main__":
    main()
