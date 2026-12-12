"""Generate isolated Blood Brothers fixtures from QA spawns and ClientID terrain."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from bot.terrain_lab import read_items, read_region, classify
from bot.field_map import graph, shop_positions

def storage(name, root="Storage.Quest.U8_4.BloodBrothers."):
    value = 500000000
    for byte in (root + name).encode():
        value = (value * 131 + byte) % 1000000000
    return 500000000 + value

def main(data, merchant=False):
    spawns = ET.parse(data / "world/OTMap-spawn.xml")
    catalog = read_items(data / "items/items.otb", data / "items/items.xml")
    bounds, levels = ((32322,32193,32408,32235), [6,7]) if merchant else ((32823,31269,32917,31496), [7])
    tiles = read_region(data / "world/OTMap-ClientID.otbm", bounds, levels)
    if merchant:
        for tile in tiles.values():
            classify(tile, catalog)
    positions = {}
    for name in (("Black Bert",) if merchant else ("Julius", "A Wandering Soul")):
        (center,) = [tuple(int(sp.get("center"+k)) + (int(n.get(k)) if k!="z" else 0)
                           for k in "xyz") for sp in spawns.findall("spawn")
                     for n in sp.findall("npc") if n.get("name")==name]
        x,y,z = center
        for pos in ((x,y+1,z),(x-1,y,z),(x+1,y,z),(x,y-1,z)):
            tile = tiles.get(pos)
            if tile:
                if not merchant:
                    classify(tile, catalog)
                if tile.terrain == "ground":
                    positions[name] = pos
                    break
        else:
            raise ValueError("No safe adjacent tile for "+name)
    if merchant:
        positions.update(shop_positions(data, tiles))
    print(json.dumps(dict(positions=positions, navigation=graph(data, tiles, shops=True) if merchant else "",
                          guild=storage("Questline", "Storage.Quest.U8_2.TheThievesGuildQuest."),
                          quest=storage("QuestLine"), mission=storage("Mission05"))))

if __name__ == "__main__":
    main(Path(sys.argv[1]), "--merchant" in sys.argv[2:])
