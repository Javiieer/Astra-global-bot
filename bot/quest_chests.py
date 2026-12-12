"""Offline cache of direct container children. The terrain index omits these by design."""
import hashlib
import json
import mmap
import struct
import tempfile
from pathlib import Path

from .terrain_lab import node_events, decode
from .world_snapshot import LAB
from .world_memory import ROOT

CHESTS = {64119,64120,64130,64131,64100,64135,64117,50080}


def scan(data):
    found = {}
    area = pos = current = None
    for depth, kind, a, b in node_events(data):
        if depth==3:
            area = struct.unpack("<HHB",decode(data[a:b])) if kind==4 else None
            current = pos = None
        elif depth==4 and area:
            current = None
            if kind not in (5,14):
                pos = None
                continue
            dx,dy = decode(data[a:b])[:2]
            pos = (area[0]+dx,area[1]+dy,area[2])
        elif depth==5 and pos:
            current = None
            if kind!=6 or b-a<5:
                continue
            props = decode(data[a:b])
            attrs = props[2:]
            if attrs[:1]==b"\x04":
                attrs = attrs[3:]
            if len(attrs)<3 or attrs[0]!=5:
                continue
            uid = struct.unpack_from("<H",attrs,1)[0]
            if uid not in CHESTS:
                continue
            if str(uid) in found:
                raise ValueError(f"Duplicate reward UID {uid}")
            current = dict(pos=pos,container=int.from_bytes(props[:2],"little"),children=[],nested=[])
            found[str(uid)] = current
        elif depth==6 and current and kind==6:
            current["children"].append(struct.unpack_from("<H",decode(data[a:b]))[0])
        elif depth==7 and current and kind==6:
            current["nested"].append(struct.unpack_from("<H",decode(data[a:b]))[0])
    return found


def containers(sha):
    path = ROOT/"quest-chests-860.json"
    if path.exists():
        cache = json.loads(path.read_text())
        if cache.get("version")==2 and cache.get("map")==sha and cache.get("uids")==sorted(CHESTS):
            return cache["records"]
    with (LAB/"world/OTMap-ClientID.otbm").open("rb") as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        if hashlib.sha256(data).hexdigest()!=sha:
            raise ValueError("Map revision changed")
        records = scan(data)
    raw = json.dumps(dict(version=2,map=sha,uids=sorted(CHESTS),records=records))
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        tmp = Path(folder)/"cache.json"
        tmp.write_text(raw)
        tmp.replace(path)
    return json.loads(raw)["records"]
