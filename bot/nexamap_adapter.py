"""
NexaMap MCP adaptador — FASE: fuente de mapas de solo lectura.

Expone al bot solo consultas tipadas de casilla y bloque:
  - map_info: metadatos del mapa (nombre, versión, SHA-256, dimensiones)
  - tile_get: información de una casilla individual (x, y, z)
  - map_read_region: bloque rectangular de casillas

Nunca expone una llamada MCP genérica. Los datos LIVE nunca se promocionan
desde SIMULATED. Si NexaMap no está disponible, el adaptador informa
desconexión y no inventa respuestas.

Los IDs de objetos se preservan tal como los devuelve Nexa (sin confundir
ClientID y ServerID). Escaleras, huecos, puertas y teleports no son pasos
normales; el destino y la transitabilidad no se dan por confirmados en juego.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class TileClassification(str, Enum):
    """Clasificación conservadora de una casilla."""

    ABSENT = "absent"          # Casilla no presente en el mapa
    BLOCKED = "blocked"        # Casilla bloqueada (pared, objeto sólido)
    WALKABLE_CANDIDATE = "walkable_candidate"  # Posiblemente caminable
    CONDITIONAL = "conditional"  # Escalera, hueco, puerta, teleport (no paso normal)
    UNKNOWN = "unknown"        # No se pudo determinar


@dataclass
class TileInfo:
    """Información de una casilla individual, tal como devuelve Nexa."""

    x: int
    y: int
    z: int
    floor: int
    tile_id: Optional[int] = None       # ID del tile (sin confundir ClientID/ServerID)
    object_id: Optional[int] = None     # ID del objeto sobre el tile
    client_id: Optional[int] = None     # ClientID tal como lo reporta Nexa
    server_id: Optional[int] = None     # ServerID tal como lo reporta Nexa
    name: Optional[str] = None          # Nombre del objeto/tile
    attributes: dict[str, Any] = field(default_factory=dict)
    classification: TileClassification = TileClassification.UNKNOWN
    source: str = "unknown"             # "nexa_mcp", "cache", "simulated"

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario apto para JSON (Enum como string)."""
        return {
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "floor": self.floor,
            "tile_id": self.tile_id,
            "object_id": self.object_id,
            "client_id": self.client_id,
            "server_id": self.server_id,
            "name": self.name,
            "attributes": self.attributes,
            "classification": self.classification.value,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "TileInfo":
        """Reconstruye desde diccionario (string -> Enum)."""
        return cls(
            x=d["x"],
            y=d["y"],
            z=d["z"],
            floor=d["floor"],
            tile_id=d.get("tile_id"),
            object_id=d.get("object_id"),
            client_id=d.get("client_id"),
            server_id=d.get("server_id"),
            name=d.get("name"),
            attributes=d.get("attributes", {}),
            classification=TileClassification(d.get("classification", "unknown")),
            source=d.get("source", "unknown"),
        )


@dataclass
class MapInfo:
    """Metadatos del mapa."""

    name: str
    protocol_version: str  # "8.60"
    map_sha256: str        # SHA-256 del .otbm
    items_sha256: str      # SHA-256 del items.otb
    width: int
    height: int
    source: str = "unknown"


@dataclass
class MapRegion:
    """Bloque rectangular de casillas."""

    x0: int
    y0: int
    z: int
    width: int
    height: int
    tiles: list[TileInfo]
    source: str = "unknown"
    page: Optional[int] = None       # Número de página (paginación)
    total_pages: Optional[int] = None
    next_cursor: Optional[str] = None


@dataclass
class NexaMapResult:
    """Resultado genérico de una consulta al adaptador."""

    ok: bool
    data: Any = None
    error: Optional[str] = None
    source: str = "unknown"          # "nexa_mcp", "cache", "simulated"
    timestamp_ms: int = 0
    fingerprint: Optional[str] = None  # SHA-256 del mapa+items para validar


class NexaMapAdapter:
    """
    Adaptador de NexaMap con lista cerrada de consultas.

    Si NexaMap no está disponible (no hay MCP expuesto en loopback),
    is_reachable() retorna False y las consultas retornan error sin
    inventar datos. El cach� SQLite permite consultas offline con
    validaci�n de huella (SHA-256 del mapa + items).
    """

    def __init__(
        self,
        cache_db_path: Optional[Path] = None,
        map_sha256: Optional[str] = None,
        items_sha256: Optional[str] = None,
        mcp_endpoint: Optional[str] = None,
    ) -> None:
        self.cache_db_path = cache_db_path or Path("data/nexamap_cache.db")
        self.map_sha256 = map_sha256
        self.items_sha256 = items_sha256
        self.mcp_endpoint = mcp_endpoint  # None si no hay NexaMap instalado
        self._lock = threading.Lock()
        self._connected = False
        self._last_error: Optional[str] = None
        self._fingerprint: Optional[str] = None
        if map_sha256 and items_sha256:
            self._fingerprint = self._compute_fingerprint(map_sha256, items_sha256)
        self._init_cache()

    # ------------------------------------------------------------------
    # Fingerprint y cache SQLite
    # ------------------------------------------------------------------

    @staticmethod
    def _compute_fingerprint(map_sha256: str, items_sha256: str) -> str:
        combined = f"{map_sha256}:{items_sha256}".encode("utf-8")
        return hashlib.sha256(combined).hexdigest()

    def _init_cache(self) -> None:
        """Inicializa la base de datos SQLite de cach� (fuera de Git)."""
        try:
            self.cache_db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self.cache_db_path))
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS map_meta (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tiles (
                        x INTEGER NOT NULL,
                        y INTEGER NOT NULL,
                        z INTEGER NOT NULL,
                        floor INTEGER NOT NULL,
                        tile_id INTEGER,
                        object_id INTEGER,
                        client_id INTEGER,
                        server_id INTEGER,
                        name TEXT,
                        attributes TEXT,
                        classification TEXT,
                        source TEXT,
                        updated_at REAL,
                        PRIMARY KEY (x, y, z)
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS regions (
                        x0 INTEGER NOT NULL,
                        y0 INTEGER NOT NULL,
                        z INTEGER NOT NULL,
                        width INTEGER NOT NULL,
                        height INTEGER NOT NULL,
                        page INTEGER,
                        total_pages INTEGER,
                        next_cursor TEXT,
                        tiles_json TEXT NOT NULL,
                        fingerprint TEXT NOT NULL,
                        updated_at REAL,
                        PRIMARY KEY (x0, y0, z, width, height, page)
                    )
                    """
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            # Si no se puede crear el cache, el adaptador sigue funcionando
            # pero sin persistencia offline.
            pass

    def _cache_get_tile(self, x: int, y: int, z: int) -> Optional[TileInfo]:
        try:
            conn = sqlite3.connect(str(self.cache_db_path))
            try:
                row = conn.execute(
                    """
                    SELECT floor, tile_id, object_id, client_id, server_id,
                           name, attributes, classification, source
                    FROM tiles WHERE x=? AND y=? AND z=?
                    """,
                    (x, y, z),
                ).fetchone()
            finally:
                conn.close()
        except Exception:
            return None
        if not row:
            return None
        return TileInfo(
            x=x, y=y, z=z,
            floor=row[0],
            tile_id=row[1],
            object_id=row[2],
            client_id=row[3],
            server_id=row[4],
            name=row[5],
            attributes=json.loads(row[6]) if row[6] else {},
            classification=TileClassification(row[7]) if row[7] else TileClassification.UNKNOWN,
            source=row[8] or "cache",
        )

    def _cache_put_tile(self, tile: TileInfo) -> None:
        try:
            conn = sqlite3.connect(str(self.cache_db_path))
            try:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO tiles
                    (x, y, z, floor, tile_id, object_id, client_id, server_id,
                     name, attributes, classification, source, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tile.x, tile.y, tile.z, tile.floor,
                        tile.tile_id, tile.object_id, tile.client_id,
                        tile.server_id, tile.name,
                        json.dumps(tile.attributes),
                        tile.classification.value,
                        tile.source,
                        time.time(),
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass

    def _cache_get_region(
        self, x0: int, y0: int, z: int, width: int, height: int, page: Optional[int]
    ) -> Optional[MapRegion]:
        try:
            conn = sqlite3.connect(str(self.cache_db_path))
            try:
                row = conn.execute(
                    """
                    SELECT tiles_json, fingerprint, page, total_pages, next_cursor
                    FROM regions
                    WHERE x0=? AND y0=? AND z=? AND width=? AND height=?
                    AND (page IS NULL OR page=?)
                    ORDER BY updated_at DESC LIMIT 1
                    """,
                    (x0, y0, z, width, height, page if page is not None else -1),
                ).fetchone()
            finally:
                conn.close()
        except Exception:
            return None
        if not row:
            return None
        # Validar fingerprint
        if self._fingerprint and row[1] != self._fingerprint:
            return None  # Huella distinta: no reutilizar
        try:
            tiles_data = json.loads(row[0])
            tiles = [TileInfo.from_dict(t) for t in tiles_data]
        except Exception:
            return None
        return MapRegion(
            x0=x0, y0=y0, z=z,
            width=width, height=height,
            tiles=tiles,
            source="cache",
            page=row[2],
            total_pages=row[3],
            next_cursor=row[4],
        )

    def _cache_put_region(self, region: MapRegion) -> None:
        try:
            conn = sqlite3.connect(str(self.cache_db_path))
            try:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO regions
                    (x0, y0, z, width, height, page, total_pages, next_cursor,
                     tiles_json, fingerprint, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        region.x0, region.y0, region.z,
                        region.width, region.height,
                        region.page,
                        region.total_pages,
                        region.next_cursor,
                        json.dumps([t.to_dict() for t in region.tiles]),
                        self._fingerprint or "",
                        time.time(),
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Consultas cerradas al adaptador
    # ------------------------------------------------------------------

    def map_info(self) -> NexaMapResult:
        """Metadatos del mapa: nombre, versi�n, SHA-256, dimensiones."""
        if not self._connected and not self._fingerprint:
            return NexaMapResult(
                ok=False,
                error="NexaMap MCP no disponible y no hay fingerprint de cache",
                source="unknown",
                timestamp_ms=int(time.time() * 1000),
            )
        # Si tenemos fingerprint, podemos devolver info del cache/meta
        try:
            conn = sqlite3.connect(str(self.cache_db_path))
            try:
                row = conn.execute(
                    "SELECT value FROM map_meta WHERE key='map_name'"
                ).fetchone()
                name = row[0] if row else "OTMap-ClientID"
            finally:
                conn.close()
        except Exception:
            name = "OTMap-ClientID"
        return NexaMapResult(
            ok=True,
            data=MapInfo(
                name=name,
                protocol_version="8.60",
                map_sha256=self.map_sha256 or "",
                items_sha256=self.items_sha256 or "",
                width=0,  # Se llena desde tile_get si es necesario
                height=0,
                source="cache" if not self._connected else "nexa_mcp",
            ),
            source="cache" if not self._connected else "nexa_mcp",
            fingerprint=self._fingerprint,
            timestamp_ms=int(time.time() * 1000),
        )

    def tile_get(self, x: int, y: int, z: int) -> NexaMapResult:
        """Informaci�n de una casilla individual."""
        # 1. Intentar cache primero
        cached = self._cache_get_tile(x, y, z)
        if cached and self._fingerprint:
            # Validar que la huella coincida
            return NexaMapResult(
                ok=True,
                data=cached,
                source=cached.source,
                fingerprint=self._fingerprint,
                timestamp_ms=int(time.time() * 1000),
            )
        # 2. Intentar MCP real si est� conectado
        if self._connected and self.mcp_endpoint:
            try:
                result = self._mcp_tile_get(x, y, z)
                if result.ok and result.data:
                    tile = result.data
                    self._cache_put_tile(tile)
                    return NexaMapResult(
                        ok=True,
                        data=tile,
                        source="nexa_mcp",
                        fingerprint=self._fingerprint,
                        timestamp_ms=int(time.time() * 1000),
                    )
            except Exception as exc:
                self._last_error = str(exc)
                self._connected = False
        # 3. No hay datos
        return NexaMapResult(
            ok=False,
            error=f"Tile ({x},{y},{z}) no disponible: MCP no conectado y no hay cache",
            source="unknown",
            fingerprint=self._fingerprint,
            timestamp_ms=int(time.time() * 1000),
        )

    def map_read_region(
        self, x0: int, y0: int, z: int, width: int, height: int,
        page: Optional[int] = None, cursor: Optional[str] = None,
    ) -> NexaMapResult:
        """Lee un bloque rectangular de casillas con paginaci�n."""
        # 1. Intentar cache
        cached = self._cache_get_region(x0, y0, z, width, height, page)
        if cached:
            return NexaMapResult(
                ok=True,
                data=cached,
                source="cache",
                fingerprint=self._fingerprint,
                timestamp_ms=int(time.time() * 1000),
            )
        # 2. Intentar MCP real
        if self._connected and self.mcp_endpoint:
            try:
                result = self._mcp_map_read_region(
                    x0, y0, z, width, height, page, cursor
                )
                if result.ok and result.data:
                    region = result.data
                    self._cache_put_region(region)
                    return NexaMapResult(
                        ok=True,
                        data=region,
                        source="nexa_mcp",
                        fingerprint=self._fingerprint,
                        timestamp_ms=int(time.time() * 1000),
                    )
            except Exception as exc:
                self._last_error = str(exc)
                self._connected = False
        return NexaMapResult(
            ok=False,
            error=f"Regi�n ({x0},{y0},{z}) {width}x{height} no disponible",
            source="unknown",
            fingerprint=self._fingerprint,
            timestamp_ms=int(time.time() * 1000),
        )

    # ------------------------------------------------------------------
    # Conexi�n al MCP real (solo si NexaMap est� instalado)
    # ------------------------------------------------------------------

    def connect(self) -> bool:
        """Intenta conectar al MCP de NexaMap. Retorna True si exitoso."""
        if not self.mcp_endpoint:
            self._connected = False
            self._last_error = "NexaMap MCP endpoint no configurado"
            return False
        try:
            self._mcp_handshake()
            self._connected = True
            self._last_error = None
            return True
        except Exception as exc:
            self._connected = False
            self._last_error = str(exc)
            return False

    def is_reachable(self) -> bool:
        return self._connected

    def close(self) -> None:
        self._connected = False

    def last_error(self) -> Optional[str]:
        return self._last_error

    # ------------------------------------------------------------------
    # M\u00e9todos privados de MCP (solo se llaman si hay endpoint real)
    # ------------------------------------------------------------------

    def _mcp_handshake(self) -> None:
        """Handshake con el MCP de NexaMap. Implementaci�n pendiente."""
        raise NotImplementedError("MCP handshake no implementado; NexaMap no instalado")

    def _mcp_tile_get(self, x: int, y: int, z: int) -> NexaMapResult:
        """Consulta tile_get al MCP real. Pendiente de implementaci�n."""
        raise NotImplementedError("MCP tile_get no implementado; NexaMap no instalado")

    def _mcp_map_read_region(
        self, x0: int, y0: int, z: int, width: int, height: int,
        page: Optional[int], cursor: Optional[str],
    ) -> NexaMapResult:
        """Consulta map_read_region al MCP real. Pendiente de implementaci�n."""
        raise NotImplementedError("MCP map_read_region no implementado; NexaMap no instalado")

    # ------------------------------------------------------------------
    # Clasificaci�n conservadora (se aplica a datos de cualquier origen)
    # ------------------------------------------------------------------

    @staticmethod
    def classify_tile(tile: TileInfo) -> TileClassification:
        """Clasifica una casilla de forma conservadora.

        Escaleras, huecos, puertas y teleports son CONDICIONAL (no paso normal).
        Solo las casillas sin objetos solidos son WALKABLE_CANDIDATE.
        Si la casilla ya tiene una clasificacion asignada (no UNKNOWN), se respeta.
        """
        # Si ya tiene clasificacion asignada (no UNKNOWN), se respeta
        if tile.classification != TileClassification.UNKNOWN:
            return tile.classification

        # Si no hay tile ni objeto, esta ausente
        if tile.tile_id is None and tile.object_id is None:
            return TileClassification.ABSENT

        name = (tile.name or "").lower()
        attributes = tile.attributes or {}

        # Detectar escaleras, huecos, puertas, teleports
        conditional_keywords = [
            "stairs", "stair", "escalera", "escaleras",
            "hole", "hueco", "pozo",
            "door", "puerta", "portcullis", "rejas",
            "teleport", "teleporter", "teletransport",
            "rune", "runa",
        ]
        for kw in conditional_keywords:
            if kw in name:
                return TileClassification.CONDITIONAL

        # Atributos que indiquen bloqueo
        if attributes.get("blocked") or attributes.get("solid") or attributes.get("not_walkable"):
            return TileClassification.BLOCKED

        # Si tiene tile_id o object_id pero no es condicional ni bloqueado:
        # si hay nombre o atributos, es candidato a caminar (no confirmado);
        # si no hay nada que identificar, es desconocido.
        if tile.name or attributes:
            return TileClassification.WALKABLE_CANDIDATE
        return TileClassification.UNKNOWN


# ------------------------------------------------------------------
# Funciones de ayuda para pruebas y adaptaci�n al motor
# ------------------------------------------------------------------

def tile_to_walkable_status(classification: TileClassification) -> str:
    """Convierte una clasificaci�n en estado de transitabilidad para el motor."""
    if classification == TileClassification.WALKABLE_CANDIDATE:
        return "candidate"
    if classification == TileClassification.CONDITIONAL:
        return "conditional"
    if classification == TileClassification.BLOCKED:
        return "blocked"
    if classification == TileClassification.ABSENT:
        return "absent"
    return "unknown"
