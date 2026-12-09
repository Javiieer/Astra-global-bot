# Línea de base — astra-rook-lab

**Estado del esqueleto:** listo, vacío de código de servidor por diseño.
**Bloqueo activo:** no hay una revisión respaldada como estable. No se importa código a ciegas.

## 1. Origen de solo lectura

| Campo | Valor |
|-------|-------|
| Repositorio fuente propuesto | `Javiieer/Global-tfs-1.8-860` (solo lectura) |
| Copia local inspeccionada | `C:\Users\Slayer\Documents\Global 8.60\Paquetes originales\forgottenserver-downgrade-1.8-8.60-main.zip` |
| SHA-256 del ZIP | `C576F6E9F5FEE4AF9EC505F72D09194BD8E960830B23343E2C39B32690744204` |
| SHA-256 del OTBM local de referencia | `66144023701BBA9661625FF3D5F84D71A7B46383A9458E52F33DC19088F367D6` (ver §6) |

Contenido del ZIP inspeccionado (listado de nombres, no importación de código):
- Servidor TFS 1.8 para cliente 8.60: `src/`, `schema.sql`, `install-tfs18-myaac.sh`, `start.sh`, `docs/`, `vc18/`, `vcpkg.json`, `tools/sql/`, `tools/registration/`, `tools/static-analysis/`, `tools/test-disposable-mariadb.sh`.
- Integración Astra: `src/astraclient.h` y pruebas `src/tests/test_astra_regeneration_time.cpp`, `src/tests/test_lua_stats_gate.cpp`, `src/tests/test_runtime_stats_gate.cpp`, `src/tests/test_script_env_bounds.cpp`.
- Pruebas básicas de juego/mundo: `src/tests/test_game_creature_checks.cpp`, `src/tests/test_creature_walk.cpp`, `src/tests/test_house_persistence.cpp`, `src/tests/test_map_spectators.cpp`, `src/tests/test_spell_cooldown.cpp`.

**Importante:** el ZIP es una instantánea sin metadatos de git. No se ha clonado el remoto `Javiieer/Global-tfs-1.8-860` (no hay credenciales de GitHub en esta sesión), por lo tanto:

> **SHA de commit de `main` de `Javiieer/Global-tfs-1.8-860`: NO DETERMINADO (NOT RUN).**

No se elige Alkurius solo por ser más reciente; la fuente propuesta es `Javiieer/Global-tfs-1.8-860` (TFS 1.8, 8.60).

## 2. Evidencia de arranque requerida (no ejecutada)

| Evidencia | Estado |
|-----------|--------|
| Arranque de TFS 1.8 desde `main` en entorno aislado | NOT RUN |
| Conexión de Astra 8.60 al servidor TFS | NOT RUN |
| Prueba básica de juego (login / movimiento en Rookgaard) | NOT RUN |

Justificación: por instrucción del usuario no se arrancan ni tocan servicios de producción, y no se dispone del remoto fuente clonado. La evidencia debe generarse en un entorno de laboratorio aparte antes de considerar la revisión estable.

## 3. Qué falta verificar

1. Crear el repositorio **privado** `Javiieer/astra-rook-lab` en GitHub y confirmar su visibilidad privada antes de subir cualquier archivo. (NOT RUN — requiere sesión de GitHub del titular.)
2. Clonar `Javiieer/Global-tfs-1.8-860` de solo lectura y registrar el SHA de `main` en este documento.
3. Ejecutar arranque de TFS 1.8, conectar Astra 8.60 y pasar la prueba básica de juego en entorno aislado.
4. Validar que la revisión es estable antes de importar código a `server/tfs/`.
5. Revisar licencias del código y del datapack de la base estable y reflejarlas en `server/tfs/`.

## 4. OTBM (referencia local, solo lectura, NO en Git)

- Ruta local de solo lectura: `C:\Users\Slayer\Documents\Global 8.60\Repositorio del mapa\world\OTMap-ClientID.otbm`
- SHA-256: `66144023701BBA9661625FF3D5F84D71A7B46383A9458E52F33DC19088F367D6`
- El repositorio local del mapa (`...Global 8.60\Repositorio del mapa`, remoto `Javiieer/Global-tfs-1.8-860-map.git`) no se modifica, renombra ni fusiona.
- El OTBM no se copia a Git (binarios prohibidos). Se carga por ruta en entorno local aislado cuando sea necesario.

## 5. Estructura del repositorio

```
server/tfs/       → código y datapack de la base estable, con sus licencias (vacío hasta validar BASELINE)
client/bridge/    → integración Lua con AstraClient, sin duplicar el cliente
apps/panel/       → React + TypeScript
services/lab/     → arranque local de MariaDB, TFS, Astra y MyAAC opcional
services/mcp/     → conocimiento histórico local; límite estricto 8.60
content/quests/   → catálogo versionado de Rookgaard
exports/tfs/      → paquetes Lua generados, nunca instalados automáticamente
docs/             → arquitectura, arranque y procedimiento de restauración
```

## 6. Reglas de seguridad

- Sin credenciales, cuentas reales, dumps de producción, binarios ni OTBM completo en Git.
- `.env.example` sin secretos; `.env` local por entorno y excluido de Git.
- Todos los puertos en `ports.json` y `.env.example`.
- Copias de seguridad del mapa y la base: se restauran en un entorno aparte antes de darse por válidas (ver `docs/RESTORE.md`).
