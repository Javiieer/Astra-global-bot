import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from bot.terrain_lab import Item, Tile, classify, destination, plan, read_region, read_items, route_detours


def node(kind, payload, *children):
    escaped = bytes(v for b in payload for v in ((253, b) if b >= 253 else (b,)))
    return bytes((254, kind)) + escaped + b"".join(children) + bytes((255,))


class TerrainLabTest(TestCase):
    def test_binary_region_filters_and_decodes(self):
        inline = b"\x09" + struct.pack("<H", 254)
        def area(z):
            return node(4, struct.pack("<HHB", 100, 200, z),
                        node(5, b"\x01\x02" + inline, node(6, struct.pack("<H", 509))),
                        node(14, b"\x03\x02" + struct.pack("<I", 7) + inline))
        data = b"\0"*4 + node(0, struct.pack("<IHHII", 2, 512, 512, 3, 20),
                              node(2, b"", area(6), area(7)))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.otbm"
            path.write_bytes(data)
            tiles = read_region(path, (100, 200, 102, 205), (7,))
        self.assertEqual(set(tiles), {(101, 202, 7)})
        self.assertEqual(tiles[(101, 202, 7)].ids, [254, 509])

    def test_catalog_uses_client_ids_not_legacy_ids(self):
        attrs = struct.pack("<BHHBHH", 16, 2, 490, 17, 2, 128)
        data = b"\0"*4 + node(0, b"\0"*7 + struct.pack("<II", 3, 20),
                              node(1, struct.pack("<I", 1) + attrs))
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "i.otb").write_bytes(data)
            (root / "i.xml").write_text('<items><item id="128" name="rock"/></items>')
            catalog = read_items(root / "i.otb", root / "i.xml")
        self.assertNotIn(490, catalog)
        self.assertTrue(catalog[128].solid)
        self.assertTrue(catalog[128].ground)
        self.assertEqual(catalog[128].name, "rock")

    def test_upstairs_uses_offset_and_points_to_actual_landing(self):
        items = {1: Item(ground=True), 2: Item(floors=("east",))}
        tiles = {(5,5,7): Tile([1]), (6,5,7): Tile([1,2]),
                 (7,5,6): Tile([1]), (8,5,6): Tile([1])}
        for tile in tiles.values():
            classify(tile, items)
        route = plan(tiles, (5,5,7), (8,5,6), 0)
        self.assertEqual(len(route), 2)
        self.assertEqual(route[0], {"from": (5,5,7), "enter": (6,5,7), "expected": (7,5,6)})
        del tiles[(7,5,6)]
        self.assertIsNone(plan(tiles, (5,5,7), (8,5,6), 0))

    def test_downstairs_inverts_lower_tile_offset(self):
        items = {1: Item(ground=True), 2: Item(floors=("down",)), 3: Item(floors=("north",))}
        tiles = {(5,5,6): Tile([1,2]), (5,5,7): Tile([1,3]), (5,6,7): Tile([1])}
        for tile in tiles.values():
            classify(tile, items)
        self.assertEqual(destination(tiles, (5,5,6)), (5,6,7))

    def test_blocked_door_or_unknown_is_never_a_walk_step(self):
        items = {1: Item(ground=True), 2: Item(solid=True), 3: Item(kind="door")}
        for ids, terrain in (([1,2], "solid"), ([1,3], "door"), ([1,1000], "unknown")):
            tiles = {(0,0,7): Tile([1]), (1,0,7): Tile(ids), (2,0,7): Tile([1])}
            for tile in tiles.values():
                classify(tile, items)
            self.assertEqual(tiles[(1,0,7)].terrain, terrain)
            self.assertIsNone(plan(tiles, (0,0,7), (2,0,7), 0))


    def test_bounded_detour_avoids_rejected_tile_and_rejoins(self):
        items = {1: Item(ground=True)}
        tiles = {(x,y,7): Tile([1]) for x in range(4) for y in range(2)}
        for tile in tiles.values():
            classify(tile, items)
        start, goal, blocked = (0,0,7), (3,0,7), (1,0,7)
        direct = plan(tiles, start, goal, 0)
        self.assertEqual(direct[0]["enter"], blocked)
        alternate = route_detours(tiles, direct)[1]
        self.assertEqual(alternate["rejoin"], 3)
        self.assertEqual(alternate["route"][-1]["expected"], goal)
        self.assertNotIn(blocked, [e["enter"] for e in alternate["route"]])
        self.assertIsNone(plan(tiles, start, goal, 0, avoid=(blocked,), max_steps=4))
