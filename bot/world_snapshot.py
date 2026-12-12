"""Offline 8.60 terrain snapshots. Never contacts the client or server."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
import mmap
from pathlib import Path
import sqlite3
import struct
import tempfile
import xml.etree.ElementTree as ET
import zlib

from .terrain_lab import Tile, classify, decode, inline_items, node_events, read_items

LAB = Path(__file__).resolve().parents[3] / "runtime-local/mariadb-lab/tfs-run/data"
FORMAT = 1


def areas(path):
    """Stream one 256x256 OTBM area at a time. Container contents are not terrain."""
    with path.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if data[:4] not in (b"OTBM", bytes(4)):
            raise ValueError("Invalid map signature")
        area = current = None
        rows = []
        for depth, kind, a, b in node_events(data):
            if depth == 1:
                version, _, _, major, minor = struct.unpack("<IHHII", decode(data[a:b]))
                if (version, major, minor) != (2, 3, 20):
                    raise ValueError("Expected 8.60 ClientID map")
            elif depth == 2 and kind != 2:
                raise ValueError("Invalid MAP_DATA")
            elif depth == 3:
                if rows:
                    yield rows
                    rows = []
                area = current = None
                if kind == 4:
                    area = struct.unpack("<HHB", decode(data[a:b]))
            elif depth == 4 and area is not None:
                if kind not in (5, 14):
                    raise ValueError(f"Unexpected area child {kind}")
                p = decode(data[a:b])
                x, y, z = area[0]+p[0], area[1]+p[1], area[2]
                if x > 65535 or y > 65535 or z > 15:
                    raise ValueError("Invalid tile coordinates")
                house = struct.unpack_from("<I", p, 2)[0] if kind == 14 else None
                ids, complete = inline_items(p, kind == 14)
                current = [x, y, z, ids, house, not complete, []]
                rows.append(current)
            elif depth == 5 and current is not None:
                if kind == 6:
                    props = decode(data[a:b])
                    current[3].append(struct.unpack_from("<H", props)[0])
                    if len(props) > 2:
                        current[6].append((len(current[3])-1, props[2:].hex()))
                elif kind != 19:
                    current[5] = True
        if rows:
            yield rows


def classifier(items):
    @lru_cache(16384)
    def describe(ids, house, incomplete):
        tile = Tile(list(ids), house, incomplete)
        classify(tile, items)
        return tile.terrain, tile.flags
    return describe


def hashes(paths):
    result = {}
    for path in paths:
        with path.open("rb") as f:
            result[path.name] = hashlib.file_digest(f, "sha256").hexdigest()
    return result


def sources(data):
    world = data / "world"
    return (world/"OTMap-ClientID.otbm", data/"items/items.otb", data/"items/items.xml",
            world/"OTMap-spawn.xml", world/"OTMap-house.xml")


def populate(db, paths, revision):
    otbm, otb, xml, spawn, houses = paths
    items = read_items(otb, xml)
    describe = classifier(items)
    db.executescript("""
    PRAGMA cache_size=-8192;
    CREATE TABLE sectors(z INTEGER,sx INTEGER,sy INTEGER,n INTEGER,body BLOB,
                         PRIMARY KEY(z,sx,sy)) WITHOUT ROWID;
    CREATE TABLE items(id INTEGER PRIMARY KEY,properties TEXT);
    CREATE TABLE spawns(kind TEXT,name TEXT COLLATE NOCASE,x INTEGER,y INTEGER,z INTEGER,radius INTEGER);
    CREATE INDEX by_name ON spawns(name);
    CREATE TABLE houses(id INTEGER PRIMARY KEY,properties TEXT);
    CREATE TABLE summary(body TEXT);
    """)
    db.executemany("INSERT INTO items VALUES(?,?)",
                   ((i, json.dumps(vars(v))) for i,v in items.items()))
    counts, floors = Counter(), Counter()
    for rows in areas(otbm):
        sectors = defaultdict(dict)
        for x,y,z,ids,house,incomplete,attrs in rows:
            terrain, flags = describe(tuple(ids), house is not None, incomplete)
            bucket = sectors[z,x//16,y//16]
            slot = (y%16)*16+x%16
            if slot in bucket:
                raise ValueError(f"Duplicate tile {x,y,z}")
            bucket[slot] = (terrain, ids, house, flags, attrs, incomplete)
            counts[terrain] += 1
            floors[z] += 1
        for key, sector in sectors.items():
            prior = db.execute("SELECT body FROM sectors WHERE z=? AND sx=? AND sy=?",key).fetchone()
            if prior:
                for slot, tile in json.loads(zlib.decompress(prior[0])).items():
                    if int(slot) in sector:
                        raise ValueError(f"Duplicate sector position {key} {slot}")
                    sector[int(slot)] = tile
            raw = json.dumps(sector, separators=(",",":")).encode()
            db.execute("INSERT OR REPLACE INTO sectors VALUES(?,?,?,?,?)",
                       (*key, len(sector), zlib.compress(raw, 1)))
    if not floors:
        raise ValueError("Empty map")
    del rows, sectors
    entities = Counter()
    with spawn.open("rb") as stream:
        for _, node in ET.iterparse(stream):
            if node.tag != "spawn":
                continue
            for entry in node:
                if entry.tag not in ("npc", "monster"):
                    continue
                pos = [int(node.attrib["center"+axis])+int(entry.get(axis,0)) for axis in "xy"]
                db.execute("INSERT INTO spawns VALUES(?,?,?,?,?,?)",
                           (entry.tag,entry.attrib["name"],*pos,int(node.attrib["centerz"]),int(node.get("radius",0))))
                entities[entry.tag] += 1
            node.clear()
    for house in ET.parse(houses).getroot().findall("house"):
        db.execute("INSERT INTO houses VALUES(?,?)", (int(house.attrib["houseid"]),json.dumps(house.attrib)))
        entities["houses"] += 1
    if revision != hashes(paths):
        raise ValueError("QA inputs changed during indexing")
    result = dict(version=FORMAT, sha256=revision, floors=floors, terrain=counts,
                  entities=entities, items=len(items), tiles=sum(floors.values()),
                  sectors=db.execute("SELECT count(*) FROM sectors").fetchone()[0])
    db.execute("INSERT INTO summary VALUES(?)",(json.dumps(result),))
    db.commit()
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("Invalid SQLite index")
    return result


def build(data, output):
    paths = sources(data)
    if output.suffix != ".sqlite" or output.resolve().is_relative_to(data.resolve()):
        raise ValueError("Use a separate .sqlite file outside server data")
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():
        previous = sqlite3.connect(output.resolve().as_uri()+"?mode=ro",uri=True)
        try:
            info = json.loads(previous.execute("SELECT body FROM summary").fetchone()[0])
            if "OTMap-ClientID.otbm" not in info.get("sha256",{}):
                raise ValueError("Not a world snapshot")
        finally:
            previous.close()
    revision = hashes(paths)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        tmp = Path(temp)/"index.sqlite"
        db = sqlite3.connect(tmp)
        try:
            summary = populate(db, paths, revision)
        finally:
            db.close()
        tmp.replace(output)
    return summary


def sector(db, sx, sy, z):
    row = db.execute("SELECT body FROM sectors WHERE z=? AND sx=? AND sy=?", (z,sx,sy)).fetchone()
    if not row:
        return {}
    result = {}
    for slot, values in json.loads(zlib.decompress(row[0])).items():
        dy,dx = divmod(int(slot),16)
        result[sx*16+dx,sy*16+dy,z] = dict(zip(
            ("terrain","ids","house","flags","attributes","incomplete"), values, strict=True))
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action",choices=("build","status","tile"))
    p.add_argument("--data",type=Path,default=LAB)
    p.add_argument("--output",type=Path,default=LAB.parents[2]/"world-860.sqlite")
    p.add_argument("--pos",nargs=3,type=int)
    args = p.parse_args()
    if args.action == "build":
        result = build(args.data,args.output)
    else:
        db = sqlite3.connect(args.output.resolve().as_uri()+"?mode=ro",uri=True)
        try:
            result = json.loads(db.execute("SELECT body FROM summary").fetchone()[0])
            if result["version"] != FORMAT or result["sha256"] != hashes(sources(args.data)):
                p.error("Stale snapshot, rebuild first")
            if args.action == "tile":
                if not args.pos:
                    p.error("Use --pos X Y Z")
                x,y,z = args.pos
                result = sector(db,x//16,y//16,z).get((x,y,z),{"terrain":"unverified"})
        finally:
            db.close()
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
