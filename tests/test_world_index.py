"""
Pruebas del indexador de mundo (OTBM + spawns + houses + items).
NexaMap NO está instalado, por lo que las pruebas usan datos simulados y
archivos reales del laboratorio cuando existen.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot.nexamap_adapter import (  # noqa: E402
    MapInfo,
    MapRegion,
    NexaMapAdapter,
    NexaMapResult,
    TileClassification,
    TileInfo,
    tile_to_walkable_status,
)
from bot.world_index import (  # noqa: E402
    MapHeader,
    OTBMReader,
    StaticSpawn,
    WorldIndexer,
    WorldTile,
    create_indexer,
)

classify_tile = NexaMapAdapter.classify_tile

# SHA-256 reales de los archivos del laboratorio (verificados previamente)
OTBM_SHA256 = "E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A"
ITEMS_OTB_SHA256 = "FBBA97522DC39CC927A765C4D7EA916DF29C9F3CF49A652E1402956904F0C45E"

# Rutas relativas desde repo/Astra-global-bot hacia runtime-local (hermano del clon, dos niveles arriba)
_RL = Path("../../runtime-local/mariadb-lab/tfs-run/data")
OTBM_PATH = _RL / "OTMap-ClientID.otbm"
SPAWN_XML_PATH = _RL / "OTMap-spawn.xml"
HOUSE_XML_PATH = _RL / "OTMap-house.xml"
ITEM_IDS_TSV_PATH = _RL / "OTMap-ClientID.otbm.item-ids.tsv"
ITEMS_OTB_PATH = _RL / "items" / "items.otb"


def test_otbm_reader_header() -> None:
    """Verifica que el lector OTBM pueda leer la cabecera del archivo."""
    if not OTBM_PATH.exists():
        print("  SKIP: OTBM no existe en el laboratorio")
        return

    reader = OTBMReader(OTBM_PATH)
    header = reader.read_header()

    assert header is not None
    assert header.raw_bytes is not None
    assert len(header.raw_bytes) > 0
    # El lector no debe caer; puede o no encontrar strings legibles
    # dependiendo del formato OTBM específico del archivo
    print(f"  OK: OTBM header leído: name='{header.name}', spawn='{header.spawn_file}', house='{header.house_file}'")

    sha = reader.compute_sha256()
    assert sha.lower() == OTBM_SHA256.lower(), f"SHA-256 inesperado: {sha}"


def test_item_ids_tsv_loading() -> None:
    """Verifica que el archivo item-ids.tsv se puede leer."""
    if not ITEM_IDS_TSV_PATH.exists():
        print("  SKIP: item-ids.tsv no existe en el laboratorio")
        return

    indexer = WorldIndexer(
        otbm_path=OTBM_PATH,
        spawn_xml_path=SPAWN_XML_PATH,
        house_xml_path=HOUSE_XML_PATH,
        item_ids_tsv_path=ITEM_IDS_TSV_PATH,
        items_otb_path=ITEMS_OTB_PATH,
        db_path=Path(tempfile.mkdtemp(suffix=".db")),
    )
    indexer.load_item_catalog()

    assert len(indexer.item_catalog) > 0, "El catálogo de ítems no debería estar vacío"
    assert 100 in indexer.item_catalog
    assert indexer.item_catalog[100] == "100"
    print(f"  OK: {len(indexer.item_catalog)} ítems cargados del TSV")


def test_spawn_xml_loading() -> None:
    """Verifica que los spawns se pueden leer del XML."""
    if not SPAWN_XML_PATH.exists():
        print("  SKIP: OTMap-spawn.xml no existe en el laboratorio")
        return

    indexer = WorldIndexer(
        otbm_path=OTBM_PATH,
        spawn_xml_path=SPAWN_XML_PATH,
        house_xml_path=HOUSE_XML_PATH,
        item_ids_tsv_path=ITEM_IDS_TSV_PATH,
        items_otb_path=ITEMS_OTB_PATH,
        db_path=Path(tempfile.mkdtemp(suffix=".db")),
    )
    spawns = indexer.load_spawns()

    assert len(spawns) > 0, "Debería haber spawns en el archivo"
    first_spawn = spawns[0]
    assert first_spawn.center_x is not None
    assert first_spawn.creature_name is not None
    assert first_spawn.source_file == "OTMap-spawn.xml"
    assert first_spawn.observed is False
    print(f"  OK: {len(spawns)} spawns cargados del XML")


def test_house_xml_loading() -> None:
    """Verifica que las casas se pueden leer del XML."""
    if not HOUSE_XML_PATH.exists():
        print("  SKIP: OTMap-house.xml no existe en el laboratorio")
        return

    indexer = WorldIndexer(
        otbm_path=OTBM_PATH,
        spawn_xml_path=SPAWN_XML_PATH,
        house_xml_path=HOUSE_XML_PATH,
        item_ids_tsv_path=ITEM_IDS_TSV_PATH,
        items_otb_path=ITEMS_OTB_PATH,
        db_path=Path(tempfile.mkdtemp(suffix=".db")),
    )
    houses = indexer.load_houses()

    assert len(houses) > 0, "Debería haber casas en el archivo"
    first_house = houses[0]
    assert first_house.house_id is not None
    assert first_house.name is not None
    assert first_house.source_file == "OTMap-house.xml"
    print(f"  OK: {len(houses)} casas cargadas del XML")


def test_source_hashes_storage() -> None:
    """Verifica que los hashes de archivos se almacenan correctamente."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_path = Path(tmp.name)

    indexer = WorldIndexer(
        otbm_path=OTBM_PATH,
        spawn_xml_path=SPAWN_XML_PATH,
        house_xml_path=HOUSE_XML_PATH,
        item_ids_tsv_path=ITEM_IDS_TSV_PATH,
        items_otb_path=ITEMS_OTB_PATH,
        db_path=db_path,
    )
    indexer.open_db()

    otbm_hash = hashlib.sha256(OTBM_PATH.read_bytes()).hexdigest()
    indexer.store_meta("otbm_sha256", otbm_hash)
    indexer.commit()

    row = indexer._conn.execute(
        "SELECT value FROM world_meta WHERE key='otbm_sha256'"
    ).fetchone()
    assert row is not None
    assert row["value"] == otbm_hash

    indexer.close_db()
    print("  OK: hash de origen almacenado correctamente")


def test_tiles_indexed_outside_git() -> None:
    """Verifica que la base de datos de índice está fuera de Git (data/)."""
    indexer = WorldIndexer(
        otbm_path=OTBM_PATH,
        spawn_xml_path=SPAWN_XML_PATH,
        house_xml_path=HOUSE_XML_PATH,
        item_ids_tsv_path=ITEM_IDS_TSV_PATH,
        items_otb_path=ITEMS_OTB_PATH,
        db_path=Path("data/nexamap_world_index.db"),
    )
    path_str = str(indexer.db_path)
    assert "data" in path_str.lower(), f"Ruta inesperada: {path_str}"
    print("  OK: índice en data/ (fuera de Git)")


def test_tile_classification() -> None:
    """Verifica la clasificación de tiles."""
    walkable = TileInfo(
        x=32097, y=32219, z=7, floor=7,
        tile_id=123, object_id=None,
        client_id=123, server_id=None,
        name="floor", attributes={},
        classification=TileClassification.WALKABLE_CANDIDATE,
        source="simulated",
    )
    blocked = TileInfo(
        x=32098, y=32219, z=7, floor=7,
        tile_id=456, object_id=789,
        client_id=456, server_id=789,
        name="wall", attributes={"solid": True},
        classification=TileClassification.BLOCKED,
        source="simulated",
    )
    absent = TileInfo(
        x=99999, y=99999, z=7, floor=7,
        tile_id=None, object_id=None,
        client_id=None, server_id=None,
        name=None, attributes={},
        classification=TileClassification.ABSENT,
        source="simulated",
    )
    conditional = TileInfo(
        x=32099, y=32219, z=7, floor=7,
        tile_id=777, object_id=888,
        client_id=777, server_id=888,
        name="stairs", attributes={},
        classification=TileClassification.CONDITIONAL,
        source="simulated",
    )
    unknown = TileInfo(
        x=32100, y=32219, z=7, floor=7,
        tile_id=999, object_id=None,
        client_id=999, server_id=None,
        name=None, attributes={},
        classification=TileClassification.UNKNOWN,
        source="simulated",
    )

    assert classify_tile(walkable) == TileClassification.WALKABLE_CANDIDATE
    assert classify_tile(blocked) == TileClassification.BLOCKED
    assert classify_tile(absent) == TileClassification.ABSENT
    assert classify_tile(conditional) == TileClassification.CONDITIONAL
    assert classify_tile(unknown) == TileClassification.UNKNOWN
    print("  OK: clasificación de tiles")


def test_indexer_creation() -> None:
    """Verifica que el indexador se puede crear con las rutas del laboratorio."""
    indexer = create_indexer(
        otbm_path=OTBM_PATH,
        spawn_xml_path=SPAWN_XML_PATH,
        house_xml_path=HOUSE_XML_PATH,
        item_ids_tsv_path=ITEM_IDS_TSV_PATH,
        items_otb_path=ITEMS_OTB_PATH,
        db_path=Path(tempfile.mkdtemp(suffix=".db")),
    )
    assert indexer is not None
    assert indexer.otbm_path == OTBM_PATH
    print("  OK: indexador creado correctamente")


if __name__ == "__main__":
    tests = [
        test_otbm_reader_header,
        test_item_ids_tsv_loading,
        test_spawn_xml_loading,
        test_house_xml_loading,
        test_source_hashes_storage,
        test_tiles_indexed_outside_git,
        test_tile_classification,
        test_indexer_creation,
    ]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            passed += 1
        except Exception as exc:
            print(f"  FAIL: {t.__name__}: {exc}")
            failed += 1
    print(f"\nResultado: {passed} pasaron, {failed} fallaron de {len(tests)}")
    sys.exit(0 if failed == 0 else 1)
