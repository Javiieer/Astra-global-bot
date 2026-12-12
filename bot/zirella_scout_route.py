"""Build a bounded, read-only scouting circuit to a tile beside Zirella."""
import sys
from pathlib import Path
from bot.terrain_lab import read_items, read_region, classify, plan

START = (32033, 32273, 6)
NEAR_ZIRELLA = (32058, 32270, 7)


def main():
    data = Path(sys.argv[1]) / "data"
    items = read_items(data / "items/items.otb", data / "items/items.xml")
    tiles = read_region(data / "world/OTMap-ClientID.otbm", (32022, 32259, 32069, 32287), [5, 6, 7, 8])
    for tile in tiles.values():
        classify(tile, items)
    lines = []
    for name, a, b in (("labZirellaOut", START, NEAR_ZIRELLA), ("labZirellaBack", NEAR_ZIRELLA, START)):
        route = plan(tiles, a, b, 0)
        if not route or not 20 <= len(route) <= 40 or route[-1]["expected"] != b:
            raise SystemExit("No bounded route to the verified checkpoint")
        lines.append(f"local {name} = {{")
        for edge in route:
            xyz = ["{" + ",".join(map(str,edge[field])) + "}" for field in ("from", "enter", "expected")]
            lines.append("  {" + ",".join(xyz) + "},")
        lines.append("}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
