"""Offline regression tests for the 8.60 world snapshot."""
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest

from bot import world_snapshot as world
from bot.world_index import create_indexer


def node(kind, props, *children):
    escaped = b"".join((b"\xfd" if v >= 253 else b"")+bytes([v]) for v in props)
    return bytes([254, kind])+escaped+b"".join(children)+b"\xff"


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root/"data"
        self.out = self.root/"test.sqlite"
        self.map, otb, xml, spawn, houses = world.sources(self.data)
        otb.parent.mkdir(parents=True)
        self.map.parent.mkdir()
        otb.write_bytes(b"OTBI"+node(0,bytes(7)+struct.pack("<II",3,20),
                        node(1,struct.pack("<IBHH",0,17,2,254)),
                        node(13,struct.pack("<IBHH",1,17,2,1632))))
        xml.write_text('<items><item id="254" name="floor"/></items>')
        spawn.write_text('<spawns><spawn centerx="100" centery="100" centerz="7">'
                         '<npc name="Test" x="-1" y="2" z="7"/></spawn></spawns>')
        houses.write_text('<houses><house houseid="13"/></houses>')
        self.write_map(2)

    def write_map(self, offset):
        def area(x, *children):
            return node(4,struct.pack("<HHB",32000,32000,7),
                        node(5,struct.pack("<BBBH",x,0,9,254),*children))
        door = node(6,struct.pack("<HBH",1632,4,1001),node(6,b"xx"))
        self.map.write_bytes(b"OTBM"+node(0,struct.pack("<IHHII",2,65535,65535,3,20),
                             node(2,b"",area(1),area(offset,door))))

    def test_sector_fragments_attributes_and_missing(self):
        result = world.build(self.data,self.out)
        self.assertEqual(result["terrain"],{"door":1,"ground":1})
        db = sqlite3.connect(self.out)
        self.addCleanup(db.close)
        tiles = world.sector(db,2000,2000,7)
        self.assertEqual(tiles[32002,32000,7]["ids"],[254,1632])
        self.assertEqual(tiles[32002,32000,7]["attributes"],[[1,"04e903"]])
        self.assertEqual(world.sector(db,2000,2000,8),{})
        self.assertEqual(db.execute("SELECT x,y,z FROM spawns").fetchone(),(99,102,7))

    def test_failed_refresh_preserves_previous(self):
        world.build(self.data,self.out)
        before = self.out.read_bytes()
        self.write_map(1)
        with self.assertRaises(ValueError):
            world.build(self.data,self.out)
        self.assertEqual(before,self.out.read_bytes())

    def test_legacy_export(self):
        path,otb,_,spawn,houses = world.sources(self.data)
        tsv = self.data/"items.tsv"
        tsv.write_text("254\tfloor\n")
        index = create_indexer(path,spawn,houses,tsv,otb,self.root/"legacy.db")
        self.addCleanup(index.close_db)
        stats = index.index_all_sectors()
        self.assertEqual(stats.tiles_indexed,2)
        self.assertEqual(stats.conditional_tiles,1)
        self.assertEqual(stats.errors,[])
