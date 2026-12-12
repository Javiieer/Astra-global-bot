"""Bounded Astra navigation graph. Export only ordinary ground and mapped transitions."""
import re
import xml.etree.ElementTree as ET

from bot.terrain_lab import destination


def key(pos):
    x, y, z = pos
    return x + 65536 * (y + 65536 * z)


def graph(data, tiles, *, shops=False):
    doors = {}
    if shops:
        source = (data / "lib/core/doors.lua").read_text(encoding="utf-8")
        doors = {int(a): int(b) for a, b in re.findall(
            r"lockedDoor\s*=\s*\d+,\s*closedDoor\s*=\s*(\d+),\s*openDoor\s*=\s*(\d+)", source)}
    result = []
    for pos, tile in tiles.items():
        if tile.house or tile.unresolved:
            continue
        if tile.terrain == "ground":
            value = "1"
        elif tile.terrain == "floor_change" and (landing := destination(tiles, pos)):
            value = str(key(landing))
        elif tile.terrain == "door" and len(tile.ids) == 2 and tile.ids[-1] in doors:
            value = str(-tile.ids[-1])
        elif tile.terrain == "door" and len(tile.ids) == 2 and tile.ids[-1] in doors.values():
            value = "1"
        else:
            continue
        result.append(f"[{key(pos)}]={value}")
    return "local labGround={" + ",".join(result) + "}"


def shop_positions(data, tiles, names=("Xodet", "Frodo")):
    vendors = {}
    for spawn in ET.parse(data / "world/OTMap-spawn.xml").getroot().findall("spawn"):
        for npc in spawn.findall("npc"):
            name = npc.get("name")
            if name not in names:
                continue
            pos = tuple(int(spawn.get("center"+k)) + int(npc.get(k)) for k in "xy") + (int(npc.get("z")),)
            if pos in tiles:
                if name in vendors:
                    raise ValueError(f"Ambiguous shop spawn for {name}")
                vendors[name] = pos
    if set(vendors) != set(names):
        raise ValueError("Missing local shop spawns")
    return vendors
