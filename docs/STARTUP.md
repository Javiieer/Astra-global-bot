# Arranque del laboratorio — astra-rook-lab

**NOT RUN:** este procedimiento no se ha ejecutado. Es un procedimiento planeado para el titular.

## Prerrequisitos (entorno aislado, sin producción)

1. Repositorio `astra-rook-lab` clonado localmente.
2. `Javiieer/Global-tfs-1.8-860` disponible de solo lectura (ruta en `TFS_SOURCE_PATH`).
3. MariaDB local en el puerto definido en `ports.json` (ej. 3307).
4. OTBM local de solo lectura (ruta en `OTBM_PATH`; registrar SHA-256 en `docs/BASELINE.md`).

## Pasos planeados

1. Copiar `.env.example` a `.env` y ajustar rutas y puertos (sin credenciales reales).
2. Arrancar MariaDB local y crear la base de laboratorio vacía (`astra_lab`).
3. Compilar/levantar TFS 1.8 desde la base estable validada (pendiente de validar en `docs/BASELINE.md`).
4. Levantar AstraClient 8.60 apuntando al TFS local (`ASTRA_PORT`, ej. 7172).
5. (Opcional) Levantar MyAAC en `MYAAC_PORT` (ej. 8080).
6. Levantar panel `apps/panel/` en `PANEL_PORT` (ej. 5173).
7. Ejecutar prueba básica de juego: login y movimiento en Rookgaard; registrar resultado en `docs/BASELINE.md`.

## Puertos (única fuente de verdad: `ports.json`)

- MariaDB: 3307
- TFS: 7171
- Astra client: 7172
- MyAAC (opcional): 8080
- Panel: 5173
- MCP: 8090

## Prohibido

- Arrancar servicios de producción.
- Usar dumps de producción en el laboratorio.
- Subir `.env` con secretos a Git.
