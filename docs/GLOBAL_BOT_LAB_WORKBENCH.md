
# Global Bot Lab: base operativa de QA 8.60

Éste es el entorno local de trabajo para buscar errores del juego. No es
un despliegue al Global público. El cliente QA, el servidor TFS y su MariaDB
son copias aisladas; no se usan cuentas de jugadores reales. El panel y la
transmisión son opcionales para observar, no para manejar el personaje.

## Antes de una prueba

1. Conserva la separación: repo en `repo/Astra-global-bot`, datos y binarios en
   `runtime-local` (hermano de `repo`). No copies configuraciones ni dumps del
   Global original. El ejecutor valida cliente y servidor por hash, el mapa y
   el Lua de Santiago, el archivo de configuración y los puertos de loopback.
2. Desde el repo en PowerShell 7: `python -B -m unittest discover -s tests`.
3. Selecciona una posición realmente guardada u observada para el personaje
   exclusivo de prueba. No lo teletransportes para hacer pasar una prueba.
   Este ejemplo usa el último punto que quedó guardado tras el piloto anterior;
   vuelve a comprobarlo antes de una prueba nueva:

   ```powershell
   pwsh -File services/lab/santiago-runner.ps1 -FromPosition '32087,32231,7'
   ```

   Sin `-RunPilot` genera una ruta y sus desvíos de nuevo a partir del OTBM
   local, valida Lua y reporta si el lab está listo. No arranca ningún proceso
   del juego. No necesita IA, Wiki ni red externa para resolver la ruta.
4. Solo para una prueba autorizada, añade `-RunPilot`. Se verifica en vivo que
   el personaje empiece en el punto indicado. El mínimo de arranque normal
   es 1,800 MiB; únicamente para ensayos supervisados, `-UseReducedHeadroom`
   permite arrancar con 1,500 MiB. El monitor vigila el piso de 1,024 MiB y
   detiene solo el cliente QA. No cierra el panel ni la transmisión.
5. La ruta, el log, el resultado y, si aplica, `ram-stop.json` quedan en
   `runtime-local/santiago-runner-860/`. No publiques esos archivos, la
   credencial local ni el runtime. El historial de resultados está en
   [TERRAIN_AND_QUEST_QA.md](TERRAIN_AND_QUEST_QA.md).

## Registro de incidencias inicial

| ID | Esperado y observado | Clasificación |
| --- | --- | --- |
| LAB-001 | Continuar hasta Santiago. El monitor cerró el cliente al medir 1,006 MiB libres. | Bloqueo de entorno. Medir y reducir el consumo del cliente QA. |
| LAB-002 | Confirmar cada giro antes de seguir. Algunos intentos expiraron; esperar la disponibilidad de Astra permitió cruzar un giro que había fallado. | Mitigación en el bot, validada en ese giro; no se ha demostrado un error de TFS. |
| LAB-003 | Tras reanudar, esperar una posición que coincida con el personaje. La última posición observada y la leída luego en MariaDB difirieron tras la parada. | Evidencia de progreso y posición persistida deben guardarse por separado. |
| LAB-004 | Llegar, hablar con Santiago y verificar avance del diario. | Pendiente en vivo. No marcar la misión como aprobada. |

Para una nueva incidencia, apunta fecha, revisión o hashes, caso, posición
y piso, esperado, observado y referencia al informe. Distingue fallos
del juego, del bot y del entorno. Una casilla cuyo movimiento no se
confirmó no se convierte automáticamente en un bloqueo permanente.


## App de escritorio (Windows)

Abre **Global Bot Lab** desde el acceso directo del Escritorio. También
puedes ejecutar desde el repo: `python -B -m bot.workbench`.

- **Abrir laboratorio** comprueba puertos, rutas, binario y mapa; reutiliza
  MariaDB, TFS, backend y panel si ya están activos. Si faltan servicios,
  intenta abrirlos en ese orden solo con memoria suficiente y sin
  conflictos. Abre el panel existente en el navegador.
- **Verificar ruta a Santiago** prepara y valida sin abrir Astra. Escribe
  primero una posición QA confirmada. **Probar en juego** es una acción
  separada con confirmación, ejecutada por el mismo runner con monitor de RAM.
- **Último informe** lee la evidencia guardada; no certifica el diario.
  Cerrar la app no cierra el lab ni la transmisión. El visor ya activo se
  detecta; no se arranca ni se modifica Tailscale automáticamente.

No hay otro motor, instalador pesado ni copia del OTBM o de la base.
Los archivos de ejecución existentes siguen en `runtime-local`. Para
recuperar espacio de copias que ya existían, primero inventariarlas y
comprobar cuáles usa algún proceso; no se borraron durante la integración.


### Perfil ligero de Astra QA

El selector **Perfil ligero de Astra QA** de la app se aplica únicamente
al piloto dedicado. También se puede pedir con `-LightProfile`.
Usa una ventana de 800×480, limita a 10 FPS, silencia el audio y omite
módulos que el piloto no usa (visor de repeticiones, bot integrado,
calendario, enciclopedia, rueda y podios). No cambia protocolo, mapa,
caminata, chat, inventario ni diario. La app conserva el margen normal
de 1,800 MiB; el perfil no modifica el mínimo de seguridad de 1,024 MiB.

El lanzador verifica los hashes, guarda solo originales de los archivos
pequeños en la carpeta de la ejecución y restaura sus bytes cuando termina.
No hay una segunda copia del cliente ni del mapa. Cada ejecución registra
RAM total disponible y memoria del proceso QA en `ram-samples.csv`.
