# astra-rook-lab

Repositorio privado propuesto: `Javiieer/astra-rook-lab` (privacidad por verificar — ver `docs/BASELINE.md`).

**Estado:** esqueleto inicial, vacío de código de servidor por diseño. No se importó código a ciegas.
**Base de trabajo:** `Javiieer/Global-tfs-1.8-860` solo de lectura (no se modifican, renombran ni fusionan ramas de Global ni de Sentinel).

## Estructura

| Ruta | Propósito |
|------|-----------|
| `server/tfs/` | Código y datapack de la base estable (TFS 1.8, 8.60), con sus licencias. Vacío hasta validar la línea de base. |
| `client/bridge/` | Integración Lua con AstraClient, sin duplicar el cliente. |
| `apps/panel/` | Panel web: React + TypeScript. |
| `services/lab/` | Arranque local de MariaDB, TFS, Astra y MyAAC opcional (entorno aislado). |
| `services/mcp/` | Conocimiento histórico local; límite estricto 8.60. |
| `content/quests/` | Catálogo versionado de Rookgaard. |
| `exports/tfs/` | Paquetes Lua generados, nunca instalados automáticamente. |
| `docs/` | Arquitectura, arranque y procedimiento de restauración. |

## Reglas de seguridad (obligatorias)

- No se suben credenciales, cuentas reales, dumps de producción, binarios ni el OTBM completo.
- `.env.example` no contiene secretos. El `.env` real se genera en cada entorno local y nunca entra en Git.
- Todos los puertos se configuran en `ports.json` y `.env.example`.
- El OTBM se carga localmente por ruta, en solo lectura; su SHA-256 se registra en `docs/BASELINE.md`. Nunca se guarda en Git.
- Las copias de seguridad del mapa y la base se restauran en un entorno aparte antes de darse por válidas.

## Primeros pasos (pendientes de ejecutar por el titular)

1. Crear el repositorio **privado** `Javiieer/astra-rook-lab` en GitHub y confirmar que es privado antes de subir cualquier archivo. (NOT RUN — requiere credenciales de GitHub del titular.)
2. `git remote add origin https://github.com/Javiieer/astra-rook-lab.git`
3. `git branch -M main`
4. `git push -u origin main`
5. Clonar `Javiieer/Global-tfs-1.8-860` de solo lectura, registrar el SHA de `main`, ejecutar la evidencia de arranque y completar `docs/BASELINE.md`.

Detalles de la línea de base: `docs/BASELINE.md`.
