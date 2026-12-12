# Global Bot Lab

Base operativa local de QA para Global 8.60. El guion inicial completó la ruta de playa a Rookgaard en Astra. La variante modular se verificó en dos tramos con el mismo scout. El servidor público y Sentinel no se modifican.

[Manual de trabajo y registro de incidencias](docs/GLOBAL_BOT_LAB_WORKBENCH.md)

## Pruebas autónomas de NPC

[Blood Brothers en Astra](docs/QA_BLOOD_CRYSTAL.md) verifica diálogos, inventario y progreso guardado de Mission05. Usa un cliente a la vez con el perfil ligero de 500 MiB libres. Cada ejecución crea seis personajes nuevos de laboratorio.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./services/lab/santiago-runner.ps1 -BloodCrystal -RunPilot -VisibleClient
```

La variante de Black Bert crea tres scouts y comprueba el bloqueo de The Thieves Guild, el precio de 50.000 gp y la compra del Blood Crystal sin cargar.

El primer scout de Black Bert empieza herido y con maná bajo. El módulo revisa vida, maná y provisiones durante el plan. Los eventos `SUPPLY` se guardan en el log y en `crystal-summary.json`. Consulta la [evidencia de consumo en Astra](docs/QA_BLOOD_CRYSTAL.md#consumibles-en-astra). Cada escenario sigue necesitando su propio recorrido y objetivos.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./services/lab/santiago-runner.ps1 -BlackBert -RunPilot -VisibleClient
```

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

Sigue el [manual operativo](docs/GLOBAL_BOT_LAB_WORKBENCH.md). La primera comprobación no lanza el juego.

La evidencia completa del tutorial, las huellas verificadas de Astra, el comando reproducible y los resultados están en [QA de The Beginning en Astra](docs/QA_ROOKGAARD_FULL_TUTORIAL_2026-12-12.md).

El banco de trabajo y el lanzador local del laboratorio permiten iniciar servicios con un mínimo de **500 MiB de RAM física disponible**. Los recorridos ligeros compatibles con Astra también usan ese umbral y se detienen si la memoria libre cae por debajo; los recorridos normales de Santiago conservan sus requisitos más altos.


## Scout autónomo en Astra para equipos de 8 GB

Con MariaDB y Mateuz del laboratorio encendidos, abre **Tutorial QA.cmd** en la raíz del proyecto. Crea un personaje nuevo por ejecución y conserva los anteriores. Usa una instancia a 800 × 480 y 10 FPS, sin necesitar el panel, Ollama ni un segundo cliente. El mínimo de 500 MiB es la memoria física libre del sistema.

El módulo temporal **astra_lab_tester** inicia la rutina de playa. El lanzador reutiliza los archivos de Tester-Bot-TFS-1.8, comprueba las huellas, activa el perfil ligero en la copia de Astra QA y restaura el cliente al cerrar. El acceso al juego sigue usando el enlace temporal del lanzador con client_entergame. Durante la partida, Ctrl+Shift+F12 solicita la parada del scout. El control de salud interrumpe la rutina por debajo de 100 HP.

Busca **tutorial-summary.json** en la carpeta de ejecución indicada en la consola. Incluye controles pendientes por NPC, el último paso y, ante un fallo, la evidencia disponible del terreno y del intento. UNVERIFIED requiere revisión. Los datos brutos se guardan junto al resumen en reports. Si falla antes del lanzamiento, consulta el mensaje de la comprobación previa.

Este modo cubre The Beginning. LiveAdapter para TestQA y los recorridos de entrenamiento en la villa siguen siendo independientes.
