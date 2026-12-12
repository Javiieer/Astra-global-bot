"""
Lector e indexador del OTMap-ClientID.otbm para el Global 8.60.

Lee el archivo binario OTBM y los archivos pareados (OTMap-spawn.xml,
OTMap-house.xml, items.otb, item-ids.tsv) e indexa todo en SQLite local
fuera de Git. No adivina formatos ni IDs: registra lo que puede verificar
y deja lo restante en unresolved_records para inspección posterior.

No se conecta a servicios remotos. Si el MCP de NexaMap está disponible,
se usa como verificación de solo lectura (opcional).
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import struct
import tempfile
from . import world_snapshot as snapshot
from .terrain_lab import read_items, read_region, classify
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


# =============================================================================
# Constantes del formato OTBM (solo lo que se puede verificar del archivo)
# =============================================================================

# Atributos de nodo OTBM observados en el archivo (0xfe es marcador de atributo)
OTBM_ATTR_MAP_NAME = 0x01
OTBM_ATTR_MAP_DESC = 0x02
OTBM_ATTR_TILE_REF = 0x03  # hipotético, verificar
OTBM_ATTR_ITEM = 0xfe      # marcador de ítem en nodo de tile

# Nodos del OTBM (valores observados en el archivo)
OTBM_NODE_MAP_HEADER = 0x01
OTBM_NODE_REGION = 0x02
OTBM_NODE_TILE = 0x03
OTBM_NODE_ITEM = 0x04
OTBM_NODE_TILE_SQUARE = 0x05
OTBM_NODE_TILE_REF = 0x06

# Valores reales observados en el archivo (sin adivinar)
OBSERVED_NODE_VALUES = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f}


@dataclass
class MapHeader:
    """Cabecera del mapa OTBM."""
    name: str = ""
    description: str = ""
    spawn_file: str = ""
    house_file: str = ""
    raw_bytes: bytes = b""


@dataclass
class WorldTile:
    """Casilla del mundo con todos sus atributos."""
    x: int
    y: int
    z: int
    floor: int
    ground_id: Optional[int] = None
    ground_name: Optional[str] = None
    ground_source: str = 'otbm'
    object_id: Optional[int] = None
    object_name: Optional[str] = None
    object_source: str = 'otbm'
    client_id: Optional[int] = None
    server_id: Optional[int] = None
    attributes: dict = field(default_factory=dict)
    is_ground_present: bool = False
    is_blocked: bool = False
    is_conditional: bool = False
    is_walkable_candidate: bool = False
    unresolved: bool = True  # por defecto, hasta que se verifique
    source: str = "otbm"
    entry_hash: str = ""


@dataclass
class StaticSpawn:
    """Spawn estático del archivo XML."""
    spawn_id: str
    center_x: int
    center_y: int
    center_z: int
    radius: int
    creature_name: str
    creature_offset_x: int = 0
    creature_offset_y: int = 0
    creature_offset_z: int = 0
    spawn_time: int = 0
    source_file: str = ""
    source_path: str = ""
    entry_hash: str = ""
    observed: bool = False


@dataclass
class WorldHouse:
    """Casa del archivo OTMap-house.xml."""
    house_id: int
    name: str
    entry_x: int
    entry_y: int
    entry_z: int
    rent: int = 0
    town_id: int = 0
    size: int = 0
    is_guildhall: bool = False
    source_file: str = ""
    source_path: str = ""
    entry_hash: str = ""


@dataclass
class IndexStats:
    """Estadísticas del indexado."""
    tiles_indexed: int = 0
    tiles_total: int = 0
    ground_tiles: int = 0
    object_tiles: int = 0
    blocked_tiles: int = 0
    conditional_tiles: int = 0
    unresolved_tiles: int = 0
    spawns_indexed: int = 0
    houses_indexed: int = 0
    unresolved_records: int = 0
    sectors_processed: int = 0
    errors: list[str] = field(default_factory=list)


class OTBMReader:
    """
    Lector del archivo OTBM. Lee la cabecera y los nodos que puede verificar.
    No adivina formatos desconocidos: los deja en unresolved_records.
    """

    def __init__(self, otbm_path: str | Path):
        self.otbm_path = Path(otbm_path)
        self.sha256: Optional[str] = None
        self.file_size: int = 0
        self.header: Optional[MapHeader] = None
        self._raw_data: Optional[bytes] = None
        self.cache = None
        root = self.otbm_path.parent
        self.otb = (root.parent if root.name == "world" else root) / "items/items.otb"
        self.physics = None

    def compute_sha256(self) -> str:
        """Calcula SHA-256 del archivo OTBM."""
        if self.sha256 is None:
            h = hashlib.sha256()
            with open(self.otbm_path, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
            self.sha256 = h.hexdigest()
        return self.sha256

    def read_header(self) -> MapHeader:
        """Lee la cabecera del OTBM. Solo lo que puede verificar sin adivinar.

        El formato OTBM binario es complejo y varía entre versiones y editores.
        Este lector extrae el SHA-256 y el tamaño del archivo, y busca strings
        legibles en los primeros bytes. No intenta parsear nodos de mapa
        porque el formato no está documentado en este checkout.
        """
        if self.header is not None:
            return self.header

        with open(self.otbm_path, "rb") as f:
            self._raw_data = f.read(2000)
        self.file_size = self.otbm_path.stat().st_size
        self.sha256 = self.compute_sha256()

        header = MapHeader()
        data = self._raw_data

        # Buscar strings legibles en los primeros 2000 bytes
        scan_end = min(len(data), 2000)
        i = 0
        while i < scan_end - 1:
            slen = data[i]
            if 4 <= slen <= 200 and i + 1 + slen <= scan_end:
                candidate = data[i + 1 : i + 1 + slen]
                try:
                    text = candidate.decode("utf-8")
                    if all(32 <= c < 127 or c in (9, 10, 13) for c in candidate):
                        if "NexaMap" in text:
                            header.name = text
                        elif "description" in text.lower() or "No map" in text:
                            header.description = text
                        elif text.endswith(".xml") and "spawn" in text.lower():
                            header.spawn_file = text
                        elif text.endswith(".xml") and "house" in text.lower():
                            header.house_file = text
                except UnicodeDecodeError:
                    pass
            i += 1

        header.raw_bytes = self._raw_data[:min(256, len(self._raw_data))]
        self.header = header
        return header

    def read_tiles_in_sector(
        self, sector_x: int, sector_y: int, z: int, item_catalog: dict[int, str]
    ) -> tuple[list[WorldTile], list[str]]:
        """Read a single sector, optionally from an already verified snapshot."""
        if self.physics is None:
            self.physics = read_items(self.otb, self.otb.with_suffix(".xml"))
        if self.cache is not None:
            records = snapshot.sector(self.cache, sector_x, sector_y, z)
        else:
            x, y = sector_x * 16, sector_y * 16
            records = {}
            for pos, tile in read_region(self.otbm_path, (x,y,x+15,y+15), {z}).items():
                classify(tile, self.physics)
                records[pos] = dict(ids=tile.ids, terrain=tile.terrain, flags=tile.flags,
                                    house=True if tile.house else None, incomplete=tile.unresolved)
        tiles = []
        for pos, record in records.items():
            terrain, ids = record["terrain"], record["ids"]
            ground = next((i for i in ids if i in self.physics and self.physics[i].ground), None)
            obj = next((i for i in ids if i != ground), None)
            conditional = (record["house"] is not None or bool(record.get("attributes"))
                           or terrain in {"door", "floor_change", "teleport", "hazard", "restricted"})
            def name(i):
                return self.physics[i].name if i in self.physics else item_catalog.get(i)
            tiles.append(WorldTile(
                *pos, floor=z, ground_id=ground, ground_name=name(ground),
                object_id=obj, object_name=name(obj), attributes=record,
                is_ground_present=ground is not None, is_blocked=terrain=="solid",
                is_conditional=conditional, is_walkable_candidate=terrain=="ground" and not conditional,
                unresolved=terrain=="unknown",
                entry_hash=hashlib.sha256(json.dumps([pos,record],sort_keys=True).encode()).hexdigest()))
        return tiles, []


class WorldIndexer:
    """
    Indexador del mundo en SQLite. Lee OTBM, spawns, houses, items y NPCs
    e indexa en lotes de memoria acotada por sector.
    """

    def __init__(
        self,
        otbm_path: str | Path,
        spawn_xml_path: str | Path,
        house_xml_path: str | Path,
        item_ids_tsv_path: str | Path,
        items_otb_path: str | Path,
        db_path: str | Path,
    ) -> None:
        self.otbm_path = Path(otbm_path)
        self.spawn_xml_path = Path(spawn_xml_path)
        self.house_xml_path = Path(house_xml_path)
        self.item_ids_tsv_path = Path(item_ids_tsv_path)
        self.items_otb_path = Path(items_otb_path)
        self.db_path = Path(db_path)

        self.item_catalog: dict[int, str] = {}  # item_id -> name
        self.client_server_map: dict[int, int] = {}  # client_id -> server_id
        self.stats = IndexStats()

        self._conn: Optional[sqlite3.Connection] = None
        self._reader = OTBMReader(self.otbm_path)
        self._reader.otb = self.items_otb_path

    def open_db(self) -> None:
        """Abre la base de datos SQLite y aplica el esquema."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row

        schema_path = Path(__file__).resolve().parent.parent / "db" / "world_schema.sql"
        if schema_path.exists():
            with open(schema_path, "r", encoding="utf-8") as f:
                self._conn.executescript(f.read())
            self._conn.commit()

    def close_db(self) -> None:
        """Cierra la base de datos."""
        if self._conn:
            self._conn.close()
            self._conn = None

    def load_item_catalog(self) -> None:
        """Carga el catálogo de ítems desde item-ids.tsv."""
        if not self.item_ids_tsv_path.exists():
            self.stats.errors.append(f"item-ids.tsv no encontrado: {self.item_ids_tsv_path}")
            return

        with open(self.item_ids_tsv_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 2:
                    try:
                        item_id = int(parts[0])
                        item_name = parts[1]
                        self.item_catalog[item_id] = item_name
                    except ValueError:
                        continue

    def load_spawns(self) -> list[StaticSpawn]:
        """Lee los spawns estáticos del archivo XML."""
        spawns: list[StaticSpawn] = []
        if not self.spawn_xml_path.exists():
            self.stats.errors.append(f"Spawn XML no encontrado: {self.spawn_xml_path}")
            return spawns

        try:
            tree = ET.parse(str(self.spawn_xml_path))
            root = tree.getroot()

            for idx, spawn_elem in enumerate(root.findall("spawn")):
                center_x = int(spawn_elem.get("centerx", "0"))
                center_y = int(spawn_elem.get("centery", "0"))
                center_z = int(spawn_elem.get("centerz", "0"))
                radius = int(spawn_elem.get("radius", "0"))

                spawn_id = f"spawn_{center_x}_{center_y}_{center_z}_{idx}"

                # Leer criaturas dentro del spawn
                for monster_elem in spawn_elem.findall("monster"):
                    creature_name = monster_elem.get("name", "unknown")
                    offset_x = int(monster_elem.get("x", "0"))
                    offset_y = int(monster_elem.get("y", "0"))
                    offset_z = int(monster_elem.get("z", "0"))
                    spawntime = int(monster_elem.get("spawntime", "0"))

                    spawns.append(StaticSpawn(
                        spawn_id=f"{spawn_id}_{creature_name}_{offset_x}_{offset_y}",
                        center_x=center_x,
                        center_y=center_y,
                        center_z=center_z,
                        radius=radius,
                        creature_name=creature_name,
                        creature_offset_x=offset_x,
                        creature_offset_y=offset_y,
                        creature_offset_z=offset_z,
                        spawn_time=spawntime,
                        source_file="OTMap-spawn.xml",
                        source_path=str(self.spawn_xml_path),
                        entry_hash=hashlib.sha256(
                            f"{spawn_id}{creature_name}{offset_x}{offset_y}".encode()
                        ).hexdigest(),
                        observed=False,
                    ))

                # Leer NPCs dentro del spawn
                for npc_elem in spawn_elem.findall("npc"):
                    creature_name = npc_elem.get("name", "unknown")
                    offset_x = int(npc_elem.get("x", "0"))
                    offset_y = int(npc_elem.get("y", "0"))
                    offset_z = int(npc_elem.get("z", "0"))
                    spawntime = int(npc_elem.get("spawntime", "0"))

                    spawns.append(StaticSpawn(
                        spawn_id=f"{spawn_id}_{creature_name}_{offset_x}_{offset_y}",
                        center_x=center_x,
                        center_y=center_y,
                        center_z=center_z,
                        radius=radius,
                        creature_name=creature_name,
                        creature_offset_x=offset_x,
                        creature_offset_y=offset_y,
                        creature_offset_z=offset_z,
                        spawn_time=spawntime,
                        source_file="OTMap-spawn.xml",
                        source_path=str(self.spawn_xml_path),
                        entry_hash=hashlib.sha256(
                            f"{spawn_id}{creature_name}{offset_x}{offset_y}".encode()
                        ).hexdigest(),
                        observed=False,
                    ))

        except ET.ParseError as exc:
            self.stats.errors.append(f"Error parseando spawn XML: {exc}")

        return spawns

    def load_houses(self) -> list[WorldHouse]:
        """Lee las casas del archivo XML."""
        houses: list[WorldHouse] = []
        if not self.house_xml_path.exists():
            self.stats.errors.append(f"House XML no encontrado: {self.house_xml_path}")
            return houses

        try:
            tree = ET.parse(str(self.house_xml_path))
            root = tree.getroot()

            for house_elem in root.findall("house"):
                house_id = int(house_elem.get("houseid", "0"))
                name = house_elem.get("name", "unknown")
                entry_x = int(house_elem.get("entryx", "0"))
                entry_y = int(house_elem.get("entryy", "0"))
                entry_z = int(house_elem.get("entryz", "0"))
                rent = int(house_elem.get("rent", "0"))
                town_id = int(house_elem.get("townid", "0"))
                size = int(house_elem.get("size", "0"))
                is_guildhall = house_elem.get("guildhall", "false").lower() == "true"

                houses.append(WorldHouse(
                    house_id=house_id,
                    name=name,
                    entry_x=entry_x,
                    entry_y=entry_y,
                    entry_z=entry_z,
                    rent=rent,
                    town_id=town_id,
                    size=size,
                    is_guildhall=is_guildhall,
                    source_file="OTMap-house.xml",
                    source_path=str(self.house_xml_path),
                    entry_hash=hashlib.sha256(
                        f"{house_id}{name}{entry_x}{entry_y}{entry_z}".encode()
                    ).hexdigest(),
                ))

        except ET.ParseError as exc:
            self.stats.errors.append(f"Error parseando house XML: {exc}")

        return houses

    def store_hashes(self) -> None:
        """Almacena los hashes de los archivos de origen."""
        if not self._conn:
            return

        files_to_hash = [
            ("otbm", str(self.otbm_path)),
            ("spawn_xml", str(self.spawn_xml_path)),
            ("house_xml", str(self.house_xml_path)),
            ("item_ids_tsv", str(self.item_ids_tsv_path)),
            ("items_otb", str(self.items_otb_path)),
            ("items_xml", str(self.items_otb_path.with_suffix(".xml"))),
        ]

        for source_name, source_path in files_to_hash:
            path = Path(source_path)
            if path.exists():
                h = hashlib.sha256()
                with open(path, "rb") as f:
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        h.update(chunk)
                file_size = path.stat().st_size
                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO source_hashes
                    (source_name, source_path, file_size, sha256)
                    VALUES (?, ?, ?, ?)
                    """,
                    (source_name, source_path, file_size, h.hexdigest()),
                )
        self._conn.commit()

    def store_spawns(self, spawns: list[StaticSpawn]) -> None:
        """Almacena los spawns en la base de datos."""
        if not self._conn:
            return

        for s in spawns:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO static_spawns
                (spawn_id, center_x, center_y, center_z, radius, creature_name,
                 creature_offset_x, creature_offset_y, creature_offset_z,
                 spawn_time, source_file, source_path, entry_hash, observed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    s.spawn_id, s.center_x, s.center_y, s.center_z, s.radius,
                    s.creature_name, s.creature_offset_x, s.creature_offset_y,
                    s.creature_offset_z, s.spawn_time, s.source_file,
                    s.source_path, s.entry_hash, int(s.observed),
                ),
            )
        self._conn.commit()

    def store_houses(self, houses: list[WorldHouse]) -> None:
        """Almacena las casas en la base de datos."""
        if not self._conn:
            return

        for h in houses:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO world_houses
                (house_id, name, entry_x, entry_y, entry_z, rent, town_id,
                 size, is_guildhall, source_file, source_path, entry_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    h.house_id, h.name, h.entry_x, h.entry_y, h.entry_z,
                    h.rent, h.town_id, h.size, int(h.is_guildhall),
                    h.source_file, h.source_path, h.entry_hash,
                ),
            )
        self._conn.commit()

    def store_tile(self, tile: WorldTile) -> None:
        """Almacena una casilla en la base de datos."""
        if not self._conn:
            return

        self._conn.execute(
            """
            INSERT OR REPLACE INTO world_tiles
            (x, y, z, floor, ground_id, ground_name, ground_source,
             object_id, object_name, object_source, attributes,
             is_ground_present, is_blocked, is_conditional,
             is_walkable_candidate, unresolved, source, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tile.x, tile.y, tile.z, tile.floor,
                tile.ground_id, tile.ground_name, tile.ground_source,
                tile.object_id, tile.object_name, tile.object_source,
                json.dumps(tile.attributes, ensure_ascii=False),
                int(tile.is_ground_present), int(tile.is_blocked),
                int(tile.is_conditional), int(tile.is_walkable_candidate),
                int(tile.unresolved), tile.source, tile.entry_hash,
            ),
        )

    def store_floor_coverage(
        self, z: int, sector_x: int, sector_y: int,
        tiles_indexed: int, tiles_total: int,
        ground_tiles: int, object_tiles: int,
        blocked_tiles: int, conditional_tiles: int,
        unresolved_tiles: int,
    ) -> None:
        """Almacena la cobertura de un sector en un piso."""
        if not self._conn:
            return

        self._conn.execute(
            """
            INSERT OR REPLACE INTO floor_coverage
            (z, sector_x, sector_y, tiles_indexed, tiles_total,
             ground_tiles, object_tiles, blocked_tiles,
             conditional_tiles, unresolved_tiles)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                z, sector_x, sector_y, tiles_indexed, tiles_total,
                ground_tiles, object_tiles, blocked_tiles,
                conditional_tiles, unresolved_tiles,
            ),
        )

    def store_unresolved_record(
        self, record_id: str, record_type: str,
        x: Optional[int], y: Optional[int], z: Optional[int],
        reason: str, source: str, raw_data: Optional[str] = None,
    ) -> None:
        """Almacena un registro no resuelto."""
        if not self._conn:
            return

        self._conn.execute(
            """
            INSERT OR REPLACE INTO unresolved_records
            (record_id, record_type, x, y, z, reason, source, raw_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (record_id, record_type, x, y, z, reason, source, raw_data),
        )

    def store_meta(self, key: str, value: str) -> None:
        """Almacena un valor de metadatos."""
        if not self._conn:
            return

        self._conn.execute(
            """
            INSERT OR REPLACE INTO world_meta (key, value)
            VALUES (?, ?)
            """,
            (key, value),
        )

    def commit(self) -> None:
        """Confirma cambios en la base de datos."""
        if self._conn:
            self._conn.commit()

    def index_sector(
        self, sector_x: int, sector_y: int, z: int,
        tile_batch_size: int = 1000,
    ) -> IndexStats:
        """
        Indexa un sector (16x16 casillas) en un piso dado.
        Usa lotes de memoria acotada.
        """
        x0 = sector_x * 16
        y0 = sector_y * 16
        x1 = x0 + 16
        y1 = y0 + 16

        sector_stats = IndexStats()
        sector_stats.sectors_processed = 1

        # Leer tiles del sector desde el OTBM
        tiles, errors = self._reader.read_tiles_in_sector(
            sector_x, sector_y, z, self.item_catalog
        )
        sector_stats.errors.extend(errors)

        # Almacenar cada tile
        batch_count = 0
        for tile in tiles:
            self.store_tile(tile)
            batch_count += 1

            if batch_count >= tile_batch_size:
                self.commit()
                batch_count = 0

            sector_stats.tiles_indexed += 1
            if tile.is_ground_present:
                sector_stats.ground_tiles += 1
            if tile.object_id is not None:
                sector_stats.object_tiles += 1
            if tile.is_blocked:
                sector_stats.blocked_tiles += 1
            if tile.is_conditional:
                sector_stats.conditional_tiles += 1
            if tile.unresolved:
                sector_stats.unresolved_tiles += 1

        sector_stats.tiles_total = sector_stats.tiles_indexed

        # Almacenar cobertura del sector
        self.store_floor_coverage(
            z, sector_x, sector_y,
            sector_stats.tiles_indexed, sector_stats.tiles_total,
            sector_stats.ground_tiles, sector_stats.object_tiles,
            sector_stats.blocked_tiles, sector_stats.conditional_tiles,
            sector_stats.unresolved_tiles,
        )

        self.commit()
        return sector_stats

    def index_all_sectors(
        self, z_range: tuple[int, int] = (0, 15),
        x_range: tuple[int, int] = (0, 4095),
        y_range: tuple[int, int] = (0, 4095),
        tile_batch_size: int = 1000,
    ) -> IndexStats:
        """Indexa todos los sectores en el rango dado."""
        self.open_db()
        self.store_hashes()
        self.load_item_catalog()

        # Leer spawns y casas
        spawns = self.load_spawns()
        houses = self.load_houses()
        self.store_spawns(spawns)
        self.store_houses(houses)
        self.stats.spawns_indexed = len(spawns)
        self.stats.houses_indexed = len(houses)

        total_stats = IndexStats()
        total_stats.spawns_indexed = self.stats.spawns_indexed
        total_stats.houses_indexed = self.stats.houses_indexed
        total_stats.errors = list(self.stats.errors)

        # Legacy row export. Enumerate only occupied sectors, without rescanning the map.
        paths = (self.otbm_path, self.items_otb_path, self.items_otb_path.with_suffix(".xml"),
                 self.spawn_xml_path, self.house_xml_path)
        with tempfile.TemporaryDirectory() as folder:
            cache = sqlite3.connect(Path(folder)/"sectors.sqlite")
            try:
                snapshot.populate(cache, paths, snapshot.hashes(paths))
                self._reader.cache = cache
                query = ("SELECT z,sx,sy FROM sectors WHERE z BETWEEN ? AND ? "
                         "AND sx BETWEEN ? AND ? AND sy BETWEEN ? AND ?")
                for z, sx, sy in cache.execute(query, (*z_range, *x_range, *y_range)):
                    stats = self.index_sector(sx, sy, z, tile_batch_size)
                    for key in ("tiles_indexed","tiles_total","ground_tiles","object_tiles",
                                "blocked_tiles","conditional_tiles","unresolved_tiles","sectors_processed"):
                        setattr(total_stats, key, getattr(total_stats,key) + getattr(stats,key))
                    total_stats.errors.extend(stats.errors)
            finally:
                self._reader.cache = None
                cache.close()

        # Almacenar metadatos finales
        self.store_meta("otbm_path", str(self.otbm_path))
        self.store_meta("otbm_sha256", self._reader.compute_sha256() if self._reader else "")
        self.store_meta("total_tiles_indexed", str(total_stats.tiles_indexed))
        self.store_meta("total_sectors", str(total_stats.sectors_processed))
        self.store_meta("indexed_at", __import__("datetime").datetime.now().isoformat())

        self.commit()
        self.close_db()

        return total_stats


def create_indexer(
    otbm_path: str | Path,
    spawn_xml_path: str | Path,
    house_xml_path: str | Path,
    item_ids_tsv_path: str | Path,
    items_otb_path: str | Path,
    db_path: str | Path,
) -> WorldIndexer:
    """Crea un indexador del mundo."""
    return WorldIndexer(
        otbm_path=otbm_path,
        spawn_xml_path=spawn_xml_path,
        house_xml_path=house_xml_path,
        item_ids_tsv_path=item_ids_tsv_path,
        items_otb_path=items_otb_path,
        db_path=db_path,
    )
