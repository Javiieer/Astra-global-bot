# Global Bot Lab

Base operativa local de QA para Global 8.60. El bot ya confirma movimiento y ha tomado un desvío sin IA; la misión de Santiago aún no está verificada de principio a fin. El servidor público y Sentinel no se modifican.

[Manual de trabajo y registro de incidencias](docs/GLOBAL_BOT_LAB_WORKBENCH.md)

## Estructura

| Ruta | Propósito |
|------|-----------|
| `server/tfs/` | Código y datapack de la base estable (TFS 1.8, 8.60), con sus licencias. Vacío hasta validar la línea de base. |
| `client/bridge/` | Integración Lua con AstraClient, sin duplicar el cliente. |
| `panel/` | Panel web: React + TypeScript. |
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

## Arranque y pruebas

Sigue el [manual operativo](docs/GLOBAL_BOT_LAB_WORKBENCH.md). La primera comprobación no lanza el juego. Los cambios se quedan locales hasta que Javier los revise en GitHub Desktop.

El banco de trabajo y el lanzador local del laboratorio permiten iniciar servicios con un mínimo de **500 MiB de RAM física disponible**. Los recorridos ligeros compatibles con Astra también usan ese umbral y se detienen si la memoria libre cae por debajo; los recorridos normales de Santiago conservan sus requisitos más altos.
