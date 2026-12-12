# Terreno y QA de quests del lab 8.60

## Reconocimiento del mapa (sin abrir Astra)

Desde la raíz, con la instancia aislada en la estructura actual:

```powershell
python -B -m bot.terrain_lab --lab '..\..\runtime-local\mariadb-lab\tfs-run' --output 'data/terrain-rookgaard-860.json'
```

El destino debe ser nuevo. Es un informe local ignorado por Git. El lector usa
OTBM ClientID + items.otb + items.xml; filtra por coordenadas y pisos,
registra los tres hashes y devuelve entrada y destino previsto de cada
transición. No conecta con el juego. Puertas, teleports, objetos no reconocidos
y casillas que requieren acciones no se usan como suelo libre. Los cambios de
pisos se calculan con la semántica estática de TFS, no con el sprite.
Se rechazan mapas que requieren remapeo TSV aún no implementado.
No es un sustituto de la sonda TFS para terreno dinámico.

Resultado en el mapa del lab: 21 162 casillas, 72 cambios de piso,
67 destinos candidatos y un recorrido candidato de 136 pasos hasta
(32033, 32273, 6), junto al spawn de Santiago. Ejemplo: escalera de piedra
(32076, 32247, 7) → (32076, 32249, 6). La ruta no se ejecutó.

## Reutilizar el Tester Bot original

La copia local del Tester Bot para Mateuz está en
`C:\Users\Slayer\Desktop\Tester-Bot-TFS-1.8` (revisión observada d2d21c7).
El paquete incluye `assets/qa/the-beginning.lua`,
`the-beginning-routes.json` y `prepare-the-beginning.sql`.
La suite espera un Rook Tutorial Scout nuevo, empieza en PreRook,
camina hasta Santiago y valida el diálogo, cofre, equipo y combate.
Es una suite ejecutable, no solo un inventario de pasos. Referencias:
[Tester Bot 301201a](https://github.com/Javiieer/Tester-Bot-TFS-1.8/tree/301201a)
y [pruebas Griffin Shield](https://github.com/Javiieer/Tester-Bot-TFS-1.8/blob/codex/qa-transiciones/assets/qa/griffin-shield.md).

El runner no recompila Astra. Carga Lua de QA temporalmente en
`modules/client_entergame/entergame.lua` de una copia dedicada,
inicia esa copia y restaura los bytes originales en el bloque finally.
Debe mantenerse fuera del cliente personal. La sonda del TFS exporta un TSV
de terreno y el runner registra pasos por sesión. Usar perfiles normales y
limpios elegidos por caso: tutorial de nivel 1 sin vocación; Rook nivel 8
para otros recorridos; controles justo por debajo y en el nivel mínimo,
o varias vocaciones cuando la misión lo exige. No copiar cuentas, contraseñas,
historial ni cambios de estado desde Global.

El runner antiguo está fijado a 127.0.0.1:7571/7572 y su preparación de
cuentas a una base *_test o *_qa. El lab actual usa 7171/7172 y astra_lab.
No desactivar las comprobaciones ni ejecutar directamente el SQL antiguo.
Preparar un perfil explícito del lab que compruebe puertos, binario, mapa
y base aislada; adaptar los puntos de inicio/TSV a su revisión y preparar
un personaje limpio local. Primera ejecución: solo llegada, diálogo y
avance de diario confirmado; completar la suite después. Guardar la
evidencia verificable por revisión antes de marcar PASS en React.


## Adaptador de Santiago para el lab actual

`services/lab/santiago-runner.ps1` ejecutado sin argumentos ensambla y
valida una copia del ejecutor original bajo runtime-local, fuera de Git.
Confirma hashes del cliente QA, ejecutor, OTBM, items, spawn y Lua de Santiago,
y convierte la ruta a Lua después de validar continuidad y pisos.
`-RunPilot` se bloquea antes de arrancar si no puede comprobar el ejecutable,
puertos loopback, config absoluto, base aislada, RAM y cuenta QA local.
No se cambió el cliente personal ni la copia del Tester Bot original.

El piloto comprueba llegada y las tres respuestas del NPC sin combate
ni cobro. El estado de diario persistente requiere verificación separada:
el PASS del ejecutor no equivale a aprobar The Beginning en el panel.

Preflight 18:37 UTC: Lua PASS, ruta 136 pasos; TFS actual sin
`--config` absoluto, RAM bajo 1800 MiB y falta el perfil local limpio.
Resultado LIVE NOT RUN.

## Piloto en juego, 2026-12-10

- TFS de laboratorio reiniciado de forma ordenada con config.lua explícito, MariaDB aislada; panel y transmisión no se detuvieron.
- El perfil dedicado de Astra tuvo que existir antes de iniciar. Una credencial local compatible con la longitud de inicio de sesión 8.60 permitió entrar sin cambiar el protocolo.
- El personaje de nivel 1, sin vocación ni experiencia, apareció en (32097,32220,7). El servidor le entregó su bolso inicial, con cuerda y pala; la prueba no le dio equipo.
- Regenerar la ruta local con: python -B -m bot.terrain_lab --lab '..\..\runtime-local\mariadb-lab\tfs-run' --start 32097 32220 7 --goal 32032 32273 6 --output data/terrain-rookgaard-860-santiago-live-spawn.json
- Resultado: 17/137 pasos reales confirmados, hasta (32090,32216,7). El monitor detuvo exclusivamente Astra QA al medir 1,013 MiB libres, por debajo del piso de 1,024 MiB. No se alcanzaron los cambios de piso ni Santiago. No hay veredicto de juego ni del diario.
- La opción -UseReducedHeadroom sólo reduce el margen de arranque a 1,500 MiB. Ejecutarla con supervisión externa que detenga el cliente QA por debajo de 1,024 MiB. Revisar la posición real del personaje antes de reanudar; el intento ya no está en el punto inicial.

## Reanudaciones de Santiago: desvío real y cadencia (2026-12-10)

- 19:54 UTC, sesión d15a577f2767496eaba9e7080546ed0a: 7 pasos tras
  reanudar en (32090,32216,7). Un intento de caminar de (32089,32222,7) a
  (32089,32223,7) expiró. Esa misma casilla se cruzó en la siguiente sesión;
  no se identificó como obstáculo permanente ni como defecto de TFS.
- 19:56 UTC, sesión 9fb06d46c95340d9af6da14470af0e40: 8 pasos de la ruta
  principal y 3 del desvío. El bot eludió (32088,32230,7) sin intervención,
  pero no pudo completar el desvío al no confirmar el giro de (32087,32231,7)
  a (32086,32231,7). No se atribuyó el rechazo al servidor.
- 19:58 UTC, sesión 26fb51774dc44b359e55c04178f00ea9: el ejecutor esperó
  a que Astra indicara que podía caminar, cruzó ese mismo giro y confirmó
  9 pasos, el último en (32084,32237,7). El monitor cortó Astra QA con
  1,006 MiB libres. En la lectura posterior, MariaDB aún tenía la posición
  (32087,32231,7). Verificar el siguiente inicio real antes de continuar.
- Total de estas reanudaciones: 27 pasos confirmados. Sin cambio de piso,
  diálogo ni avance del diario; la fila exacta del diario y la del cofre
  de Santiago aún no existían para el personaje de prueba. Panel y
  transmisión se mantuvieron activos. Pruebas Python: 32; sintaxis Lua: PASS.

El índice OTBM puede generar desvíos acotados mediante --detours. Son
alternativas de hasta 10 pasos en el mismo piso; evitan la casilla
rechazada y se reincorporan a la ruta original hasta tres pasos después.
El cliente toma la decisión durante la prueba, a partir de su observación
viva. No intenta combatir, cruzar puertas ni insistir en la misma orden.
Si también falla un tramo alterno, se detiene y registra la casilla.
La validación real de Santiago y su diario no debe marcarse como PASS.


## Reanudación con el ejecutor integrado, 2026-12-10 21:43 UTC

- Sesión e5a6da3e83134b59a5662766dc65297a. MariaDB confirmó el punto
  persistido (32084,32237,7) y diario sin registro antes del intento.
- Ruta preparada: 93 pasos, 86 desvíos. Sintaxis Lua PASS.
- Arranque autorizado con margen de 1,500 MiB; medición previa: 1,610 MiB.
- Astra QA inició sesión en el punto esperado, pero el monitor detectó
  1,015 MiB libres y cerró ese cliente antes de confirmar un paso.
- Resultado: BLOCKED (LOW_RAM), no fallo de ruta, diálogo ni misión.
  No repetir con las mismas condiciones.

## Perfil ligero preparado (2026-12-10)

Validación en una copia temporal de los nueve archivos: aplicar y restaurar
con SHA-256 idéntico al original, PASS. Sintaxis Lua y PowerShell: PASS.
El perfil queda disponible en la app. Con 1,442 MiB libres en el preflight
no se abrió Astra QA: el mínimo reducido autorizado es 1,500 MiB.
Ahorro real en juego todavía no medido. TFS, panel y transmisión siguen activos.
