"""Read-only terrain queries for the lab's TFS 8.60 ClientID map."""
from __future__ import annotations

import argparse
from collections import Counter, deque
from dataclasses import dataclass
import hashlib
import json
import mmap
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

Pos = tuple[int, int, int]
MARKERS = re.compile(rb"\xfd[\s\S]|\xfe[\s\S]|\xff")
ESCAPE = re.compile(rb"\xfd([\s\S])")
OFFSETS = {"north": (0, -1), "south": (0, 1), "west": (-1, 0),
           "east": (1, 0), "southalt": (0, 2), "eastalt": (2, 0)}


def decode(data):
    return ESCAPE.sub(rb"\1", data)


def node_events(data):
    """Yield node header properties before its children; preserve escaped bytes."""
    if len(data) < 7 or data[4] != 254:
        raise ValueError("Invalid OTB tree")
    stack = []
    for match in MARKERS.finditer(data, 4):
        idx = match.start()
        code = data[idx]
        if code == 253:
            continue
        if stack and stack[-1][1] is not None:
            kind, start = stack[-1]
            yield (len(stack), kind, start, idx)
            stack[-1] = (kind, None)
        if code == 254:
            if match.end() != idx + 2 or (not stack and idx != 4) or len(stack) >= 128:
                raise ValueError("Invalid OTB node nesting")
            stack.append((data[idx + 1], idx + 2))
        else:
            if not stack:
                raise ValueError("Unexpected OTB node end")
            stack.pop()
            if not stack and match.end() != len(data):
                raise ValueError("Trailing data after OTB root")
    if stack:
        raise ValueError("Unclosed OTB node")


@dataclass
class Item:
    name: str = ""
    ground: bool = False
    solid: bool = False
    path_block: bool = False
    kind: str = ""
    floors: tuple = ()


def read_items(otb, xml):
    catalog = {}
    data = otb.read_bytes()
    if data[:4] not in (b"\0"*4, b"OTBI"):
        raise ValueError("Invalid items.otb signature")
    for depth, group, a, b in node_events(data):
        props = decode(data[a:b])
        if depth == 1:
            if len(props) < 15 or struct.unpack_from("<II", props, 7) != (3, 20):
                raise ValueError("Expected 8.60 items.otb")
        if depth != 2:
            continue
        flags, = struct.unpack_from("<I", props)
        i = 4
        client_id = None
        while i < len(props):
            attr, size = struct.unpack_from("<BH", props, i)
            i += 3
            if i + size > len(props):
                raise ValueError("Truncated items.otb attribute")
            if attr == 17:
                if size != 2:
                    raise ValueError("Invalid client ID attribute length")
                client_id, = struct.unpack_from("<H", props, i)
            i += size
        if client_id:
            catalog[client_id] = Item(ground=group == 1, solid=bool(flags & 1),
                                      path_block=bool(flags & 4),
                                      kind={7: "teleport", 8: "magicfield", 13: "door"}.get(group, ""))
    for node in ET.parse(xml).getroot().iterfind("item"):
        if "id" in node.attrib:
            ids = (int(node.attrib["id"]),)
        elif "fromid" in node.attrib and "toid" in node.attrib:
            ids = range(int(node.attrib["fromid"]), int(node.attrib["toid"]) + 1)
        else:
            continue
        attrs = [(n.get("key", "").lower(), n.get("value", "").lower())
                 for n in node.findall("attribute")]
        for i in ids:
            if i not in catalog:
                continue  # an XML name is not a substitute for matching physics flags
            item = catalog[i]
            item.name = node.get("name", item.name)
            for key, value in attrs:
                if key == "floorchange" and value not in item.floors:
                    item.floors += (value,)
                elif key == "type":
                    item.kind = value
                elif key == "blocksolid":
                    item.solid = value in ("true", "1")
    return catalog


@dataclass
class Tile:
    ids: list
    house: bool = False
    unresolved: bool = False
    ground: Item | None = None
    flags: tuple = ()
    terrain: str = "unknown"
    conditioned: bool = False
    passable: bool = False


def inline_items(props, house):
    i = 6 if house else 2
    ids = []
    while i < len(props):
        attr = props[i]
        i += 1
        size = {3: 4, 9: 2}.get(attr)
        if size is None or i + size > len(props):
            return ids, False
        if attr == 9:
            ids.append(struct.unpack_from("<H", props, i)[0])
        elif props[i] & 64:
            # Zone lists are not part of this parser's supported subset.
            return ids, False
        i += size
    return ids, True


def read_region(path, bounds, levels):
    x0, y0, x1, y1 = bounds
    result = {}
    area = tile = None
    with path.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if data[:4] not in (b"\0"*4, b"OTBM"):
            raise ValueError("Invalid OTBM signature")
        for depth, kind, a, b in node_events(data):
            if depth == 1:
                if struct.unpack("<IHHII", decode(data[a:b]))[0::3] != (2, 3):
                    raise ValueError("Unsupported OTBM header")
                if struct.unpack_from("<I", decode(data[a:b]), 12)[0] != 20:
                    raise ValueError("Expected the 8.60 map header")
            elif depth == 2 and kind != 2:
                raise ValueError("Expected MAP_DATA")
            elif depth == 3:
                area = tile = None
                if kind == 4:
                    x, y, z = struct.unpack("<HHB", decode(data[a:b]))
                    if z in levels and x <= x1 and x + 255 >= x0 and y <= y1 and y + 255 >= y0:
                        area = (x, y, z)
            elif depth == 4:
                tile = None
                if area and kind in (5, 14):
                    props = decode(data[a:b])
                    dx, dy = struct.unpack_from("<BB", props)
                    pos = (area[0] + dx, area[1] + dy, area[2])
                    if x0 <= pos[0] <= x1 and y0 <= pos[1] <= y1:
                        if pos in result:
                            raise ValueError(f"Duplicate tile: {pos}")
                        ids, complete = inline_items(props, kind == 14)
                        tile = result[pos] = Tile(ids, kind == 14, not complete)
            elif depth == 5 and tile is not None:
                if kind == 6:
                    tile.ids.append(struct.unpack_from("<H", decode(data[a:b]))[0])
                elif kind != 19:
                    tile.unresolved = True
    return result


def classify(tile, items):
    stack = [items.get(i) for i in tile.ids]
    if tile.unresolved or any(i is None for i in stack):
        return
    ground = [i for i in stack if i.ground]
    if len(ground) > 1:
        return
    tile.ground = ground[0] if ground else None
    floor_sets = [i.floors for i in stack if i.floors]
    tile.flags = floor_sets[0] if len(floor_sets) == 1 else ()
    if len(floor_sets) > 1 or any(f not in OFFSETS and f != "down" for f in tile.flags):
        return
    kinds = {i.kind for i in stack}
    tile.conditioned = tile.house or bool(kinds & {"door", "teleport", "magicfield"})
    solid = any(i.solid for i in stack)
    tile.passable = bool(tile.ground) and not solid and not tile.conditioned
    if "teleport" in kinds:
        tile.terrain = "teleport"
    elif "door" in kinds:
        tile.terrain = "door"
    elif tile.flags:
        tile.terrain = "floor_change"
    elif "magicfield" in kinds:
        tile.terrain = "hazard"
    elif tile.house:
        tile.terrain = "house"
    elif not tile.ground:
        tile.terrain = "no_ground"
    elif solid:
        tile.terrain = "solid"
    elif any(i.path_block for i in stack):
        tile.terrain = "restricted"
    else:
        tile.terrain = "ground"


def destination(tiles, pos):
    """Conservative implementation of TFS Tile::queryDestination floor changes."""
    x, y, z = pos
    here = tiles[pos]
    if not here.passable or not here.flags:
        return None
    if "down" in here.flags:
        lower = z + 1
        south = tiles.get((x, y-1, lower))
        east = tiles.get((x-1, y, lower))
        if (south and south.terrain == "unknown") or (east and east.terrain == "unknown"):
            return None
        if south and "southalt" in south.flags:
            dest = (x, y-2, lower)
        elif east and "eastalt" in east.flags:
            dest = (x-2, y, lower)
        else:
            beneath = tiles.get((x, y, lower))
            if not beneath or beneath.terrain == "unknown":
                return None
            dx = sum(OFFSETS[f][0] for f in beneath.flags if f != "down")
            dy = sum(OFFSETS[f][1] for f in beneath.flags if f != "down")
            dest = (x-dx, y-dy, lower)
    else:
        dx = sum(OFFSETS[f][0] for f in here.flags)
        dy = sum(OFFSETS[f][1] for f in here.flags)
        dest = (x+dx, y+dy, z-1)
    landing = tiles.get(dest)
    # Exclude chained/ambiguous landings and scripted features from MVP routing.
    return dest if landing and landing.terrain == "ground" else None


def plan(tiles, start, goal, radius, *, avoid=(), max_steps=None, same_floor=False):
    if start not in tiles or tiles[start].terrain != "ground":
        return None
    avoid = frozenset(avoid)
    if start in avoid:
        return None
    queue, seen, depths = deque([start]), {start: None}, {start: 0}
    while queue:
        pos = queue.popleft()
        x, y, z = pos
        if z == goal[2] and max(abs(x-goal[0]), abs(y-goal[1])) <= radius:
            steps = []
            while seen[pos] is not None:
                prev, entered = seen[pos]
                steps.append({"from": prev, "enter": entered, "expected": pos})
                pos = prev
            return list(reversed(steps))
        if max_steps is not None and depths[pos] >= max_steps:
            continue
        for dx, dy in ((1,0), (0,1), (-1,0), (0,-1)):
            enter = (x+dx, y+dy, z)
            tile = tiles.get(enter)
            if not tile or enter in avoid:
                continue
            after = enter if tile.terrain == "ground" else (
                destination(tiles, enter) if tile.terrain == "floor_change" and not same_floor else None)
            if after is not None and after not in avoid and after not in seen:
                seen[after] = (pos, enter)
                depths[after] = depths[pos] + 1
                queue.append(after)
    return None


def route_detours(tiles, route):
    """Optional small same-floor routes that rejoin up to three edges later."""
    result = {}
    for i, edge in enumerate(route):
        for j in range(min(i + 3, len(route) - 1), i, -1):
            segment = route[i:j + 1]
            if any(step["enter"] != step["expected"] for step in segment):
                continue
            bypass = plan(tiles, edge["from"], route[j]["expected"], 0,
                          avoid=(edge["enter"],), max_steps=10, same_floor=True)
            if bypass:
                result[i + 1] = {"rejoin": j + 1, "route": bypass}
                break
    return result


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", required=True, type=Path, help="Isolated TFS runtime root")
    parser.add_argument("--map", default="OTMap-ClientID")
    parser.add_argument("--bounds", nargs=4, type=int, default=(32012, 32198, 32117, 32293))
    parser.add_argument("--floors", nargs="+", type=int, default=(5, 6, 7, 8))
    parser.add_argument("--start", nargs=3, type=int, default=(32097, 32219, 7))
    parser.add_argument("--goal", nargs=3, type=int, default=(32032, 32273, 6))
    parser.add_argument("--avoid", nargs=3, action="append", type=int, default=[])
    parser.add_argument("--radius", type=int, choices=(0, 1), default=1)
    parser.add_argument("--detours", action="store_true")
    parser.add_argument("--output", type=Path, help="New JSON report; never overwrites")
    args = parser.parse_args()
    x0, y0, x1, y1 = args.bounds
    if not (0 <= x0 <= x1 <= 65535 and 0 <= y0 <= y1 <= 65535
            and all(0 <= z < 16 for z in args.floors)
            and (x1-x0+1)*(y1-y0+1)*len(set(args.floors)) <= 160_000
            and re.fullmatch(r"[\w-]+", args.map)):
        parser.error("Invalid bounds, floor, map or region too large")
    path = args.lab / "data/world" / (args.map + ".otbm")
    if path.with_suffix(".otbm.item-ids.tsv").exists():
        parser.error("This map uses ID remapping, unsupported by the ClientID reader")
    otb = args.lab / "data/items/items.otb"
    xml = otb.with_suffix(".xml")
    hashes = {p.name: digest(p) for p in (path, otb, xml)}
    items = read_items(otb, xml)
    tiles = read_region(path, args.bounds, args.floors)
    if not tiles:
        parser.error("No tiles found inside requested region")
    for t in tiles.values():
        classify(t, items)
    if hashes != {p.name: digest(p) for p in (path, otb, xml)}:
        parser.error("Map or item definitions changed during analysis")
    transitions = [
        {"position": p, "destination": destination(tiles, p),
         "flags": t.flags, "ids": t.ids, "labels": [items[i].name for i in t.ids]}
        for p, t in sorted(tiles.items()) if t.terrain == "floor_change"]
    steps = plan(tiles, tuple(args.start), tuple(args.goal), args.radius, avoid=map(tuple, args.avoid))
    report = {"source": "OTBM_STATIC", "protocol": "8.60", "hashes": hashes,
              "bounds": args.bounds, "floors": args.floors, "counts": Counter(t.terrain for t in tiles.values()),
              "start": args.start, "goal": args.goal, "floor_changes": transitions,
              "route_status": "CANDIDATE" if steps is not None else "NOT_FOUND",
              "route": steps, "live": "NOT_RUN"}
    if args.detours and steps is not None:
        report["detours"] = route_detours(tiles, steps)
    if args.output:
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k not in ("floor_changes", "route", "detours")}
                     | {"floor_changes": len(transitions),
                        "resolved_floor_changes": sum(t["destination"] is not None for t in transitions),
                        "route_steps": len(steps) if steps is not None else None}))


if __name__ == "__main__":
    main()

