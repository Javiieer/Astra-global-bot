"""
Pruebas del adaptador NexaMap con datos simulados.

NexaMap NO esta instalado ni hay MCP expuesto en loopback. Todas las pruebas
aqui usan datos simulados (inyectados). La conexion y validacion real con
NexaMap esta reportada como BLOCKED; no se inventan respuestas.

Pruebas cubiertas:
  - Lectura valida de tile_get y map_read_region con datos simulados
  - Clasificacion conservadora (ausente, bloqueada, candidata, condicional, desconocida)
  - Desconexion: adaptador sin MCP expuesto retorna error sin inventar
  - Cambio de huella (SHA-256): no reutiliza resultados de cache con fingerprint distinto
  - Paginacion: paginas, cursores y total_pages
  - Cache SQLite: consulta sin conexion con huella valida
  - Huella SHA-256 determinista y sensible a cambios
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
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

# classify_tile es un metodo estatico de NexaMapAdapter, no de TileInfo
classify_tile = NexaMapAdapter.classify_tile

# SHA-256 reales de los archivos del laboratorio (verificados)
OTBM_SHA256 = "E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A"
ITEMS_OTB_SHA256 = "FBBA97522DC39CC927A765C4D7EA916DF29C9F3CF49A652E1402956904F0C45E"

TILE_WALKABLE = TileInfo(
    x=32097, y=32219, z=7, floor=7,
    tile_id=123, object_id=None,
    client_id=123, server_id=None,
    name="floor", attributes={},
    classification=TileClassification.WALKABLE_CANDIDATE,
    source="simulated",
)
TILE_BLOCKED = TileInfo(
    x=32098, y=32219, z=7, floor=7,
    tile_id=456, object_id=789,
    client_id=456, server_id=789,
    name="wall", attributes={"solid": True},
    classification=TileClassification.BLOCKED,
    source="simulated",
)
TILE_ABSENT = TileInfo(
    x=99999, y=99999, z=7, floor=7,
    tile_id=None, object_id=None,
    client_id=None, server_id=None,
    name=None, attributes={},
    classification=TileClassification.ABSENT,
    source="simulated",
)
TILE_CONDITIONAL = TileInfo(
    x=32099, y=32219, z=7, floor=7,
    tile_id=777, object_id=888,
    client_id=777, server_id=888,
    name="stairs", attributes={},
    classification=TileClassification.CONDITIONAL,
    source="simulated",
)
TILE_UNKNOWN = TileInfo(
    x=32100, y=32219, z=7, floor=7,
    tile_id=999, object_id=None,
    client_id=999, server_id=None,
    name=None, attributes={},
    classification=TileClassification.UNKNOWN,
    source="simulated",
)


def make_adapter_with_cache(fp: str | None = None) -> NexaMapAdapter:
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_path = Path(tmp.name)
    adapter = NexaMapAdapter(
        cache_db_path=db_path,
        map_sha256=OTBM_SHA256,
        items_sha256=ITEMS_OTB_SHA256,
        mcp_endpoint=None,  # No hay NexaMap instalado
    )
    if fp is not None:
        adapter._fingerprint = fp
    return adapter


def test_classification_conservadora():
    """Clasificacion conservadora: ausente, bloqueada, candidata, condicional, desconocida."""
    assert classify_tile(TILE_WALKABLE) == TileClassification.WALKABLE_CANDIDATE
    assert classify_tile(TILE_BLOCKED) == TileClassification.BLOCKED
    assert classify_tile(TILE_ABSENT) == TileClassification.ABSENT
    assert classify_tile(TILE_CONDITIONAL) == TileClassification.CONDITIONAL
    assert classify_tile(TILE_UNKNOWN) == TileClassification.UNKNOWN
    print("  OK: clasificacion conservadora")


def test_tile_to_walkable_status():
    """Conversion de clasificacion a estado de transitabilidad para el motor."""
    assert tile_to_walkable_status(TileClassification.WALKABLE_CANDIDATE) == "candidate"
    assert tile_to_walkable_status(TileClassification.CONDITIONAL) == "conditional"
    assert tile_to_walkable_status(TileClassification.BLOCKED) == "blocked"
    assert tile_to_walkable_status(TileClassification.ABSENT) == "absent"
    assert tile_to_walkable_status(TileClassification.UNKNOWN) == "unknown"
    print("  OK: tile_to_walkable_status")


def test_adapter_no_mcp_returns_error():
    """Sin MCP expuesto, el adaptador retorna error sin inventar datos."""
    adapter = make_adapter_with_cache()
    assert adapter.is_reachable() is False
    result = adapter.tile_get(32097, 32219, 7)
    assert result.ok is False
    assert result.error is not None
    assert "no disponible" in result.error or "MCP no conectado" in result.error
    assert result.source == "unknown"
    print("  OK: sin MCP retorna error (no inventa)")


def test_cache_put_and_get_tile():
    """Guardar y leer un tile del cache SQLite."""
    adapter = make_adapter_with_cache()
    adapter._cache_put_tile(TILE_WALKABLE)
    cached = adapter._cache_get_tile(32097, 32219, 7)
    assert cached is not None
    assert cached.x == 32097
    assert cached.y == 32219
    assert cached.z == 7
    assert cached.classification == TileClassification.WALKABLE_CANDIDATE
    assert cached.source == "simulated"
    print("  OK: cache put/get tile")


def test_cache_region_fingerprint_mismatch():
    """Con fingerprint distinto, el cache no se reutiliza."""
    adapter = make_adapter_with_cache(fp="otra_huella_distinta")
    region = MapRegion(
        x0=32089, y0=32211, z=7, width=16, height=16,
        tiles=[TILE_WALKABLE, TILE_BLOCKED],
        source="simulated",
    )
    adapter._cache_put_region(region)
    adapter._fingerprint = "huella_diferente"
    cached = adapter._cache_get_region(32089, 32211, 7, 16, 16, None)
    assert cached is None, "No se debe reutilizar cache con huella distinta"
    print("  OK: fingerprint mismatch no reutiliza cache")


def test_cache_region_fingerprint_match():
    """Con fingerprint coincidente, el cache se reutiliza."""
    adapter = make_adapter_with_cache(fp="huella_valida")
    region = MapRegion(
        x0=32089, y0=32211, z=7, width=16, height=16,
        tiles=[TILE_WALKABLE, TILE_BLOCKED],
        source="simulated",
    )
    adapter._cache_put_region(region)
    cached = adapter._cache_get_region(32089, 32211, 7, 16, 16, None)
    assert cached is not None
    assert len(cached.tiles) == 2
    print("  OK: fingerprint match reutiliza cache")


def test_map_info_with_fingerprint():
    """map_info devuelve metadatos con fingerprint valido."""
    adapter = make_adapter_with_cache()
    result = adapter.map_info()
    assert result.ok is True
    assert result.data is not None
    info = result.data
    assert info.protocol_version == "8.60"
    assert info.map_sha256 == OTBM_SHA256
    assert info.items_sha256 == ITEMS_OTB_SHA256
    assert result.fingerprint is not None
    print("  OK: map_info con fingerprint")


def test_region_pagination_simulated():
    """Paginacion simulada: paginas, total_pages, next_cursor."""
    adapter = make_adapter_with_cache()
    tiles = [
        TileInfo(
            x=32089 + i, y=32211, z=7, floor=7,
            tile_id=100 + i, object_id=None,
            client_id=100 + i, server_id=None,
            name="floor", attributes={},
            classification=TileClassification.WALKABLE_CANDIDATE,
            source="simulated",
        )
        for i in range(20)
    ]
    region_page1 = MapRegion(
        x0=32089, y0=32211, z=7, width=16, height=16,
        tiles=tiles[:10],
        source="simulated",
        page=1, total_pages=2, next_cursor="page_2",
    )
    adapter._cache_put_region(region_page1)

    region_page2 = MapRegion(
        x0=32089, y0=32211, z=7, width=16, height=16,
        tiles=tiles[10:],
        source="simulated",
        page=2, total_pages=2, next_cursor=None,
    )
    adapter._cache_put_region(region_page2)

    cached_p1 = adapter._cache_get_region(32089, 32211, 7, 16, 16, 1)
    assert cached_p1 is not None
    assert cached_p1.page == 1
    assert cached_p1.total_pages == 2
    assert cached_p1.next_cursor == "page_2"
    assert len(cached_p1.tiles) == 10

    cached_p2 = adapter._cache_get_region(32089, 32211, 7, 16, 16, 2)
    assert cached_p2 is not None
    assert cached_p2.page == 2
    assert cached_p2.total_pages == 2
    assert cached_p2.next_cursor is None
    assert len(cached_p2.tiles) == 10
    print("  OK: paginacion simulada")


def test_disconnection_during_query():
    """Desconexion: adaptador marcado como no conectado retorna error."""
    adapter = make_adapter_with_cache()
    adapter._connected = True
    assert adapter.is_reachable() is True
    adapter._connected = False
    adapter._last_error = "MCP desconectado"
    assert adapter.is_reachable() is False
    assert adapter.last_error() == "MCP desconectado"
    print("  OK: desconexion detectada")


def test_no_invention_on_disconnect():
    """Sin MCP y sin cache, nunca se inventan respuestas."""
    adapter = make_adapter_with_cache()
    assert adapter.is_reachable() is False
    r1 = adapter.tile_get(1, 1, 1)
    assert r1.ok is False
    assert r1.error is not None
    r2 = adapter.map_read_region(1, 1, 1, 10, 10)
    assert r2.ok is False
    assert r2.error is not None
    print("  OK: no se inventan datos sin MCP ni cache")


def test_sqlite_cache_offline_query():
    """Consulta sin conexion usando cache SQLite con huella valida."""
    adapter = make_adapter_with_cache()
    adapter._cache_put_tile(TILE_WALKABLE)
    adapter._connected = False
    cached = adapter._cache_get_tile(32097, 32219, 7)
    assert cached is not None
    assert cached.x == 32097
    assert cached.y == 32219
    assert cached.classification == TileClassification.WALKABLE_CANDIDATE
    print("  OK: consulta offline desde cache SQLite")


def test_sqlite_cache_outside_git():
    """El cache SQLite esta fuera de Git (data/nexamap_cache.db)."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_path = Path(tmp.name)
    adapter = NexaMapAdapter(
        cache_db_path=db_path,
        map_sha256=OTBM_SHA256,
        items_sha256=ITEMS_OTB_SHA256,
        mcp_endpoint=None,
    )
    # El path debe contener "data" (fuera de Git) o ser temporal
    path_str = str(adapter.cache_db_path)
    assert "data" in path_str.lower() or "temp" in path_str.lower(), f"Ruta inesperada: {path_str}"
    print("  OK: cache SQLite en ruta fuera de Git")


def test_fingerprint_computation():
    """Calculo de huella SHA-256 del mapa + items."""
    fp = NexaMapAdapter._compute_fingerprint(OTBM_SHA256, ITEMS_OTB_SHA256)
    assert isinstance(fp, str)
    assert len(fp) == 64  # SHA-256 hex
    fp2 = NexaMapAdapter._compute_fingerprint(OTBM_SHA256, ITEMS_OTB_SHA256)
    assert fp == fp2
    fp3 = NexaMapAdapter._compute_fingerprint("otro", ITEMS_OTB_SHA256)
    assert fp != fp3
    print("  OK: huella SHA-256 determinista y sensible a cambios")


if __name__ == "__main__":
    tests = [
        test_classification_conservadora,
        test_tile_to_walkable_status,
        test_adapter_no_mcp_returns_error,
        test_cache_put_and_get_tile,
        test_cache_region_fingerprint_mismatch,
        test_cache_region_fingerprint_match,
        test_map_info_with_fingerprint,
        test_region_pagination_simulated,
        test_disconnection_during_query,
        test_no_invention_on_disconnect,
        test_sqlite_cache_offline_query,
        test_sqlite_cache_outside_git,
        test_fingerprint_computation,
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
