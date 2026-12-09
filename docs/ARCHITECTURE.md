# Arquitectura — astra-rook-lab

## Principios

- **Solo lectura sobre el origen:** `Javiieer/Global-tfs-1.8-860` se consulta sin modificar ramas de Global ni de Sentinel.
- **Laboratorio aislado:** todos los servicios corren en localhost con puertos definidos en `ports.json`. Nunca se apuntan a producción.
- **Sin secretos en Git:** `.env.example` es el único archivo de entorno versionado y no contiene secretos.
- **Sin binarios en Git:** ni OTBM, ni ejecutables, ni paquetes zip.
- **Exportes nunca auto-instalados:** `exports/tfs/` solo almacena paquetes Lua generados; la instalación es manual y deliberada.

## Módulos

| Módulo | Tecnología | Responsabilidad |
|--------|------------|-----------------|
| `server/tfs/` | C++ (TFS 1.8) | Servidor de juego base estable y datapack |
| `client/bridge/` | Lua | Puente con AstraClient (8.60), sin incluir el cliente |
| `apps/panel/` | React + TypeScript | Panel de administración y monitoreo del laboratorio |
| `services/lab/` | Scripts / docker-compose (opcional) | Orquestación local: MariaDB, TFS, Astra, MyAAC opcional |
| `services/mcp/` | Conocimiento documental | Contexto histórico estrictamente 8.60 |
| `content/quests/` | JSON versionado | Catálogo de misiones de Rookgaard |
| `exports/tfs/` | Paquetes Lua | Builds generados para instalación manual |
| `docs/` | Markdown | Arquitectura, arranque, respaldo y restauración |

## Flujo de cambios

1. Validar línea de base en `docs/BASELINE.md` (SHA de `main` + evidencia de arranque).
2. Desarrollar en ramas aisladas de `astra-rook-lab` (nunca tocar Global ni Sentinel).
3. Generar paquetes Lua en `exports/tfs/` solo tras revisión.
4. Instalar manualmente en el entorno de laboratorio.
