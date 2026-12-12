# Global Bot Lab

Base operativa local de QA para Global 8.60. El guion inicial completó la ruta de playa a Rookgaard en Astra. La variante modular se verificó en dos tramos con el mismo scout. El servidor público y Sentinel no se modifican.

[Manual de trabajo y registro de incidencias](docs/GLOBAL_BOT_LAB_WORKBENCH.md)

## Panel y conexión de NVIDIA

En la PC del laboratorio abre [Centro de pruebas](http://127.0.0.1:5173/), entra en **NVIDIA**, pega la clave de [NVIDIA Build](https://build.nvidia.com/) y elige **Comprobar y guardar**. El backend envía una petición breve a Nemotron 3 Super. Solo reemplaza la clave si el modelo responde con texto. La operación puede consumir cuota. El estado verificado indica la última respuesta correcta en ese proceso. Tras reiniciar, pulsa **Comprobar** para validar de nuevo.

La clave queda cifrada con DPAPI en `%LOCALAPPDATA%\AstraGlobalBot\nvidia.dpapi`, vinculada al usuario de Windows. No se necesita archivo .env, variable VITE ni clave en el código. **Eliminar** borra la copia local. La revocación se gestiona en NVIDIA. La conexión queda disponible para el motor Python mediante `bot.nvidia.complete`. El panel todavía no ejecuta misiones a partir de texto libre.

El resumen consulta memoria, posición e historial sin cargar la escena ni transmitir video. **Historial** presenta los últimos 50 informes del laboratorio. El acceso privado por /panel/ sigue siendo de consulta. Para arrancar localmente usa `python -B -m bot.server` desde la raíz y `npm run dev` desde panel en otra terminal. Si el backend anterior sigue abierto, Vite habilita las dos rutas nuevas con un proceso temporal local hasta cerrar el panel. Al reiniciar ambos servicios con el código nuevo, el backend las atiende directamente.

## Encargar una quest en Astra

Abre **Encargar quest.cmd**, escribe el nombre y pulsa Enter. Se usa el laboratorio local, un cliente por turno y el límite de 500 MiB libres. El selector reconoce nombres con o sin «Quest», sin distinguir mayúsculas. Un título desconocido muestra coincidencias y referencias antes de salir. Para consultar la ruta sin conectar usa `--plan`.

```powershell
python -B -m bot.quest_by_name "Student Book Quest" --visible
python -B -m bot.quest_by_name "Student Book" --empty --visible
python -B -m bot.quest_by_name "Black Bert" --plan
```

| Nombre | Alcance |
| --- | --- |
| The Beginning | Playa, Santiago, Zirella, Carlos y puente. También acepta Tutorial. |
| Student Book, Combat Knife | Un scout nuevo por encargo desde el templo de Rookgaard, búsqueda de la caja, cobro, rechazo del segundo intento y regreso. |
| Black Bert | Tres casos de comercio. El primero agota las provisiones y debe reponerlas en Thais antes de regresar con Bert. |
| Blood Brothers | Seis casos de la misión 05 del cristal. El resto de la cadena queda fuera de este encargo. |

El bot genera los recorridos de los cofres con la posición de la recompensa de Mateuz y el terreno del OTBM. El inventario de la wiki solo sirve de referencia. El sistema no ejecuta títulos aproximados ni activa planes de descubrimiento.

En Thais se preserva el presupuesto de la quest. Antes de hablar con Bert, si la mochila está abierta y falta una categoría, el scout añade las compras necesarias y la vuelta al origen. Frodo vende carne y Xodet vende pociones. Se verifica el precio de la ventana de comercio, el cambio de dinero y el inventario. Un cobro incierto interrumpe la prueba. En zonas sin ruta comercial registrada no se improvisan viajes.

En los dos encargos de cofres se revisa la mochila al salir del templo y al regresar. Si falta pan o curación, se consulta a Norma o Lily. Usa `--empty` para iniciar con 80 gp y sin consumibles. El scout de Rookgaard carece de maná y solo compra pan y pociones pequeñas de vida. La compra espera a que termine el combate. Si una rata ocupa el paso, el scout puede despejarlo sin perseguirla. Las demás criaturas se evitan o se reportan al agotar los intentos.

Los eventos `NAV` de las rutas de campo guardan posición, destino, casilla, objetos y criaturas visibles. El bot replanifica desde la posición observada y descarta el bloqueo temporal al acabar el tramo. Los eventos `RESTOCK` conservan cada compra. La evidencia queda en `runtime-local/santiago-runner-860/<carpeta>/reports` del laboratorio. Consulta también `saved.tsv` para la persistencia.

[Resultados de encargos y reposición en Astra](docs/QA_ENCARGOS_860.md)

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
