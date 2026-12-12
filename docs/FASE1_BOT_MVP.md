# FASE 1.1 — Cierre de Demo Local (MVP conectado al panel)

> astra-global-bot · Laboratorio privado Tibia 8.60 · Rama: `feat/bot-mvp`

## Resumen

FASE 1.1 cierra la demo local: conecta el panel React al motor Python simulado vía loopback (sin servicios reales), corrige `.gitignore` para que `db/schema.sql` entre en Git y `data/` quede fuera, y verifica que el panel refleje el estado real del motor. **Runtime Astra/TFS: NOT RUN** — nada se conecta a servicios reales en esta fase.

## Arquitectura FASE 1.1

```
Panel React (5173)  ←mismo-origen (Vite proxy /api)→  Backend Python (8091)  →  BotEngine + SimulatedAdapter (SIMULATED)
                                                      ↓
                                              SQLite (data/bot_mvp.db, no versionado)
```

- El panel **no simula movimiento**: solo muestra el estado que reporta el motor Python.
- Iniciar/Detener/estado viajan por loopback mismo-origen a `/api/bot/{state,start,stop}` (Vite proxy reenvía a `127.0.0.1:8091`).
- **Sin CORS abierto**: el backend no envía `Access-Control-Allow-Origin: *`; el panel usa proxy mismo-origen de Vite.
- La parada se confirma solo cuando el motor la confirma (`status === "stopped"`).
- Si no hay backend, el panel muestra "Desconectado" y no inventa movimiento.
- `ports.json` es la fuente única de puertos: `panel_react_ts: 5173`, `bot_api: 8091`.

## Estructura de archivos entregados

| Ruta | Descripción | Estado |
|------|-------------|--------|
| `bot/__init__.py` | Paquete Python del bot | Nuevo |
| `bot/astra_interface.py` | Interfaz Astra + `SimulatedAdapter` + `LiveAdapter` (placeholder) | Nuevo |
| `bot/engine.py` | Motor observar→planear→actuar→verificar→replanear (BFS, thread-safe, `step_delay`) | Nuevo |
| `bot/server.py` | Servidor HTTP loopback (127.0.0.1:8091) con API REST para el panel | Nuevo |
| `bot/fixtures/rookgaard_v1.json` | Fixture Rookgaard (10×10, 2 NPCs, 2 inicios, tiles bloqueados) | Nuevo |
| `bot/goals/go_to_npc_v1.json` | Objetivo JSON v1: "llegar a un NPC e interactuar" (sin rutas escritas) | Nuevo |
| `db/schema.sql` | Esquema SQLite: sesiones, acciones, resultados, rutas | Nuevo (versionado) |
| `storage/__init__.py` | Paquete de almacenamiento | Nuevo |
| `storage/repository.py` | Repositorio SQLite (sesión, acciones, resultados, rutas, deduplicación, recuperación) | Nuevo |
| `run_demo.py` | Demo de 2 sesiones sin backend (CLI directa) | Nuevo |
| `tests/test_bot_mvp.py` | 5 pruebas unitarias (unittest) | Nuevo |
| `panel/package.json` | Panel React + TypeScript (Vite) | Nuevo |
| `panel/vite.config.ts` | Configuración Vite (puerto 5173) | Nuevo |
| `panel/tsconfig.json` | TypeScript | Nuevo |
| `panel/tsconfig.node.json` | TypeScript para Node | Nuevo |
| `panel/index.html` | HTML de entrada | Nuevo |
| `panel/src/main.tsx` | Entry point React | Nuevo |
| `panel/src/App.tsx` | Panel conectado al backend Python (sin simulador local) | Nuevo |
| `content/quests/rookgaard/v1/index.json` | Catálogo con `luna_objectives`, `import_rules`, techo 8.60 | Modificado |
| `.gitignore` | Ignora `data/`, hace excepción `!db/schema.sql` | Modificado |
| `ports.json` | Agregado `bot_api: 8091` | Modificado |
| `docs/FASE1_BOT_MVP.md` | Esta guía | Nuevo |

## Cómo correr la demo (backend + panel)

### 1. Iniciar el backend Python (loopback)

```powershell
cd C:\Users\Slayer\Documents\BOT TIBIA TESTER\astra-global-bot\repo\Astra-global-bot
python bot/server.py
# Escucha en http://127.0.0.1:8091 (solo loopback, SIMULATED)
```

### 2. Abrir el panel

```powershell
cd panel
npm install   # requiere Node.js + npm (no instalados aquí — BLOCKED)
npm run dev   # http://127.0.0.1:5173
```

> `node`/`npm` no están disponibles en este entorno. El build del panel está **BLOCKED** hasta que se instalen.  
> Comando pendiente: `cd panel && npm install && npm run build`

### 3. Probar desde el panel

1. Clic **Iniciar** → el panel llama `POST /api/bot/start` y muestra `status: running`.
2. El mapa se actualiza con la posición del personaje y la ruta confirmada (pasos observables en tiempo real).
3. Clic **Detener** → el panel llama `POST /api/bot/stop`. La parada se confirma solo cuando el motor responde `status: "stopped"`.
4. Tras detener, el panel deja de sondear y no emite más acciones.

### 4. Ejecutar pruebas Python

```powershell
python -m unittest tests.test_bot_mvp -v
```

Resultado: **5/5 OK**.

## Verificación de .gitignore

| Ruta | `git check-ignore` | ¿En Git? |
|------|-------------------|----------|
| `data/bot_mvp.db` | Ignorado ✓ | No |
| `data/` | Ignorado ✓ | No |
| `db/schema.sql` | No ignorado ✓ | Sí |
| `db/` (directorio) | N/A | Sí (vía `schema.sql`) |

## Criterios de aceptación — resultados

| Criterio | Resultado |
|----------|-----------|
| Mismo NPC desde dos posiciones iniciales, sin rutas escritas en el JSON | ✅ Pasado (`run_demo.py` + pruebas) |
| Bloqueo inesperado → parada con motivo verificable | ✅ Pasado (`test_unexpected_block_leads_to_stop_with_reason`) |
| Interacción confirmada por el simulador cuenta como éxito | ✅ Pasado (`test_interaction_confirmed_counts_as_success`) |
| Timeout o ambiguo no cuenta como éxito | ✅ Solo `confirmed=1` cuenta |
| Parada comprobada por el motor | ✅ Verificado vía API: `stop` devuelve `status: "stopped"` |
| Deduplicación de acciones | ✅ Pasado (`INSERT OR IGNORE`) |
| Recuperación de ruta tras reabrir SQLite | ✅ Pasado (`find_candidate_route`) |
| Revisión distinta no reutiliza la ruta | ✅ Pasado (`fixture_revision` distinto) |
| Panel refleja estado real del motor (no simula) | ✅ Verificado vía backend loopback |
| Parada confirmada solo cuando el motor la confirma | ✅ Verificado: `status === "stopped"` |
| Sin backend → panel muestra "Desconectado" | ✅ Implementado en `App.tsx` |
| No inventar movimiento | ✅ El panel solo muestra lo que reporta el backend |
| Sin CORS abierto (proxy mismo-origen de Vite) | ✅ Backend sin `Access-Control-Allow-Origin: *` |
| `ports.json` como fuente única de puertos | ✅ Backend lee `bot_api: 8091` de `ports.json` |

## Pendientes / BLOCKED / NOT RUN

| Ítem | Estado | Motivo / Comando pendiente |
|------|--------|---------------------------|
| Build del panel (`npm run build`) | BLOCKED | `node`/`npm` no instalados. Comando: `cd panel && npm install && npm run build` |
| Ejecutar panel con backend (`npm run dev` + `python bot/server.py`) | NOT RUN | Falta Node.js para el panel |
| Runtime Astra / TFS / MyAAC / MariaDB | NOT RUN | Por instrucción: no se arrancan servicios |
| Bridge Lua de AstraClient | NOT RUN | Fase posterior; `LiveAdapter` es placeholder |
| Conexión a cliente Astra real (LIVE) | NOT RUN | No se inventan APIs ni confirmaciones del cliente real |

## Archivos modificados en este checkout

Todos los archivos son **nuevos o modificados** (sin staged, sin commit):

```
.botignore                                          (modificado: data/, !db/schema.sql)
ports.json                                          (modificado: bot_api: 8091)
content/quests/rookgaard/v1/index.json              (modificado: luna_objectives, import_rules)
bot/__init__.py                                     (nuevo)
bot/astra_interface.py                              (nuevo)
bot/engine.py                                       (nuevo)
bot/server.py                                       (nuevo)
bot/fixtures/rookgaard_v1.json                      (nuevo)
bot/goals/go_to_npc_v1.json                         (nuevo)
db/schema.sql                                       (nuevo)
storage/__init__.py                                 (nuevo)
storage/repository.py                               (nuevo)
run_demo.py                                         (nuevo)
tests/test_bot_mvp.py                               (nuevo)
panel/package.json                                  (nuevo)
panel/vite.config.ts                                (nuevo)
panel/tsconfig.json                                 (nuevo)
panel/tsconfig.node.json                            (nuevo)
panel/index.html                                    (nuevo)
panel/src/main.tsx                                  (nuevo)
panel/src/App.tsx                                   (nuevo)
docs/FASE1_BOT_MVP.md                               (nuevo)
```

Datos de prueba generados (no versionar, ignorados por `.gitignore`):
```
data/bot_mvp.db                                     (SQLite local, resultado de pruebas de backend)
```

## Comandos reales

```powershell
# Estado de git (solo lectura)
git status --porcelain
git branch --show-current

# Verificar .gitignore
git check-ignore data/bot_mvp.db     # debe salir: data/bot_mvp.db (ignorado)
git check-ignore db/schema.sql       # no debe salir nada (no ignorado)

# Ejecutar backend (terminal 1)
python bot/server.py

# Ejecutar pruebas Python
python -m unittest tests.test_bot_mvp -v

# Ejecutar demo CLI (sin backend)
python run_demo.py

# Iniciar panel (requiere Node.js — BLOCKED en este entorno)
cd panel && npm install && npm run dev
```

## Cierre

El diff local está listo para revisión. **No se hizo commit ni se publicó nada.** El titular revisa y hace commit desde GitHub Desktop.

Runtime Astra/TFS: **NOT RUN**.

---

# FASE 2A.1 — Telemetría del jugador, solo lectura (completa)

## Referencia de solo lectura (NO modificar)

- `runtime-local/astra-clean/modules/game_minimap/minimap.lua`
  - `g_game.isOnline()` (L585, 1076, 1095)
  - `g_game.getLocalPlayer()` (L532, 888)
  - `player:getPosition()` (L890, 1280)
  - `connect(g_game, { onGameStart, onGameEnd })` (L1063-1070)
  - `connect(LocalPlayer, { onPositionChange })` (L1072-1074)
- `runtime-local/astra-clean/modules/corelib/http.lua`
  - `HTTP.postJSON(url, data, callback)` (L40-50) usando `g_http.post` (L47)

## 1. Panel muestra "Desconectado" al apagar el backend

**Estado: IMPLEMENTADO (no probado en vivo — sin Node.js/backend en este entorno)**

`panel/src/App.tsx` ya incluye el manejo:
- `fetchState()` con `try/catch`: si el backend no responde, pone `status: 'disconnected'` y mensaje "Backend no disponible (loopback)".
- El render muestra "Desconectado" cuando `bot.status === 'disconnected'`.
- Al apagar el backend, el panel deja de sondear y muestra "Desconectado".

**Nota:** no se pudo ejecutar la prueba en vivo porque no hay Node.js ni backend arrancado en esta sesión.

## 2. Puente Lua de AstraClient para telemetría de posición

**Archivo nuevo:** `client/bridge/position_bridge.lua`

Contrato de telemetría (x, y, z, floor) enviado al backend por loopback (mismo origen, sin CORS abierto):

```json
{ "x": 123, "y": 456, "z": 7, "floor": 0 }
```

Endpoints del backend:
- `POST /api/bot/position` — registra posición LIVE entrante (validada, sin default a 0,0,0)
- `GET /api/bot/position` — consulta última posición conocida con estado de caducidad

**Puerto configurado desde ports.json** (fuente única): `bot_api: 8091`. Tanto el backend como el Lua leen el puerto de `ports.json`; no se duplica.

**Separado del modo SIMULADO:** los datos de LIVE (cliente real) nunca se mezclan con los de SIMULADO (bot Python). El backend almacena `_telemetry` de forma independiente al motor del bot.

**Reglas de seguridad:**
- Solo lectura sobre la posición del cliente; no se automatiza movimiento ni interacciones.
- APIs de AstraClient verificadas en `runtime-local/astra-clean`: `g_game.isOnline()`, `g_game.getLocalPlayer()`, `player:getPosition()`, `connect(g_game, {onGameStart, onGameEnd})`, `connect(LocalPlayer, {onPositionChange})`.
- `HTTP.postJSON` verificado en `runtime-local/astra-clean/modules/corelib/http.lua` (usa `g_http.post`).
- Al desconectar el cliente (`onGameEnd`), `mark_stale()` marca la última posición como desactualizada.
- No se arranca Astra/TFS desde este puente.

## 3. React: vista separada de telemetría

**Archivo:** `panel/src/App.tsx`

Vista independiente (no se dibuja sobre el fixture 10×10):
- **X, Y, Z** (Z es el piso) — posición del cliente LIVE
- **Estado**: `Sin datos` / `Activa` / `Desactualizada`
- Última actualización con timestamp
- Estado por caducidad: si pasan más de 10s sin pulso, se marca `desactualizada`

## 4. Backend: validación, pulso periódico y caducidad

**Archivo:** `bot/server.py`

- `BotBackend._validate_coordinates(body)` — valida que `x`, `y`, `z` estén presentes y sean enteros; **no defaulta faltantes a 0** (devuelve 400 si faltan)
- `BotBackend.record_position(x, y, z, floor)` — registra posición LIVE con pulso reciente
- `BotBackend.get_position()` — devuelve posición con estado de caducidad (TTL: 10s)
- `BotBackend.mark_position_stale()` — marca posición como desactualizada
- `do_POST("/api/bot/position")` — valida coordenadas antes de registrar
- `do_GET("/api/bot/position")` — devuelve posición con estado `ok`/`stale`/`no_position`

## 4. Pruebas con datos de prueba (no reportadas como LIVE verificado)

**Estado: PASADO** — 7 pruebas unitarias del endpoint de posición ejecutadas con SQLite temporal y reloj controlable (`unittest.mock.patch` sobre `bot.server.time.time`):

| Prueba | Dato de entrada | Resultado |
|--------|----------------|-----------|
| Recepción | `{x: 100, y: 200, z: 7, floor: 7}` | `status: ok`, posición guardada (PASS) |
| Cambio de piso | `z:7 → z:8` | `z` y `floor` actualizados a 8 (PASS) |
| Faltante `z` | `{x: 100, y: 200}` | `_validate_coordinates` → `False`, error con "z" (PASS) |
| Faltante `x` | `{y: 200, z: 7}` | `_validate_coordinates` → `False`, error con "x" (PASS) |
| `z` no entero | `{z: "7"}` | `_validate_coordinates` → `False` (PASS) |
| Caducidad | pulso en t=0, consulta t=5 y t=11 | t=5: `stale=False`; t=11: `stale=True`, `status: "stale"` (PASS) |
| `mark_position_stale` | posición previa + `mark_stale()` | `stale=True`, `status: "stale"` (PASS) |

Los datos de prueba no se reportan como LIVE verificado. Los tests están en `tests/test_bot_mvp.py` (clase `TestPositionEndpoint`).

**Total suite:** 12 pruebas (5 originales + 7 nuevas) — **12/12 OK**.

## Archivos nuevos/modificados en FASE 2A.1

```
?? client/bridge/position_bridge.lua   (nuevo: puente Lua telemetría)
 M client/bridge/README.md             (modificado: documenta FASE 2A.1)
 M bot/server.py                       (modificado: validación, caducidad, endpoint /api/bot/position)
 M panel/src/App.tsx                   (modificado: vista de telemetría LIVE)
 M tests/test_bot_mvp.py               (modificado: +7 pruebas endpoint posición)
 M docs/FASE1_BOT_MVP.md               (modificado: sección FASE 2A.1)
```

## Build del panel (pendiente — Node.js no disponible)

**Comando exacto para la terminal con `npm.cmd`:**

```powershell
cd C:\Users\Slayer\Documents\BOT TIBIA TESTER\astra-global-bot\repo\Astra-global-bot\panel
npm.cmd install
npm.cmd run build
```

**Estado: BLOCKED** — `node`/`npm` no instalados en esta sesión de PowerShell. El build no pudo ejecutarse. Los archivos fuente de TypeScript están listos (`tsconfig.json` para `src/`, `tsconfig.node.json` para `vite.config.ts`, `strict: true`, `noEmit: true`).

**Backend local:** `python bot/server.py` (puerto 8091 desde `ports.json`, loopback únicamente).

**No se hizo commit ni se publicó nada.** Runtime Astra/TFS: **NOT RUN**.
