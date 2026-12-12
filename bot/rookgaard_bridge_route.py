"""Resolve the audited tutorial waypoints against this lab's 8.60 OTBM."""
import json
import sys
from dataclasses import replace
from pathlib import Path
from bot.terrain_lab import classify, plan, read_items, read_region

def main():
    d=Path(sys.argv[1])/"data"
    routes=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig"))["routes"]
    items=read_items(d/"items/items.otb",d/"items/items.xml")
    phase=sys.argv[3] if len(sys.argv)==4 else "start"
    full=phase=="full"
    after_cart=phase=="after-cart"
    if phase not in {"full","start","after-cart"}:
        raise SystemExit("Unknown tutorial phase")
    tiles=read_region(d/"world/OTMap-ClientID.otbm",
                      (31967,32239,32117,32299) if full else (32022,32239,32104,32299),
                      [5,6,7,8,9])
    for tile in tiles.values():
        classify(tile,items)
    output=["local beginningRoutes = {"]
    partial=None
    selected=list(routes.items()) if full else list(routes.items())[3:]
    for index,(key,spec) in enumerate(selected):
        a,b=tuple(spec["start"]),tuple(spec["end"])
        if key=="cockroachCellar": a,b=(32034,32273,6),(32034,32278,8)
        if key=="toCockroachTrapdoor": a=(32034,32278,8)
        if key=="fromCockroachTrapdoor": b=(32038,32273,8)
        if key=="cellarToSantiago": a,b=(32038,32274,7),(32034,32273,6)
        if key=="santiagoToZirella": a=(32034,32273,6)
        avoid=set()
        if index >= (3 if full else 0):
            avoid={(32031,32271,6),(32032,32274,6),(32033,32273,6),(32059,32270,7),(32082,32267,7)}
        if key in {"coatChest", "coatToSantiago"}:
            # Astra hit the south-west archway tile from this angle; approach via its east side.
            avoid.add((32034,32275,6))
        if key=="cartToZirella":
            if after_cart: a=(32060,32271,7)
            avoid.add((32060,32270,7))
        avoid.update(map(tuple,spec.get("avoid",[])))
        overrides={}
        for xyz in map(tuple,spec.get("open",[])):
            tile=tiles[xyz]
            if xyz!=(32058,32266,7) or tile.terrain!="door" or not tile.ground:
                raise SystemExit(f"Unexpected conditional door for {key}")
            overrides[xyz]=replace(tile,terrain="ground",passable=True)
        use_tiles={**tiles,**overrides} if overrides else tiles
        edges=plan(use_tiles,a,b,0,avoid=avoid,max_steps=100)
        if not edges:
            if key in {"cockroachCellar","toCockroachTrapdoor","fromCockroachTrapdoor","cellarToSantiago"}:
                raise SystemExit(f"No 8.60 route for {key}: {a} -> {b}")
            partial=key
            break
        output.append(f"  {key} = {{")
        for edge in edges:
            pos=lambda k:"{"+",".join(map(str,edge[k]))+"}"
            output.append('    {"walk",'+pos("enter")+","+pos("expected")+"},")
        output.append("  },")
    output.append("}")
    output.append('local labBridgeStaticLimit = '+(json.dumps(partial) if partial else "nil"))
    print("\n".join(output))

if __name__=="__main__":
    main()
