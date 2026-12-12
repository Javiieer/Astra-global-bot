# Primer player tester real (LAB 8.60)

Rookgaard es el primer caso, no el límite del mapa. El simulador y su repetición no cuentan como evidencia de juego. El Cast muestra lo que ve un espectador y no ejecuta acciones.

## Caso 001: movimiento confirmado

1. Identificar el TFS y la MariaDB aislados del lab, el hash del OTBM y el cliente Astra 8.60. Entrar con un personaje exclusivo del lab. Confirmar posición y sesión frescas mediante el puente de solo lectura antes de armar el ejecutor.
2. Autorizar únicamente una acción de movimiento por vez. Seleccionar tres casillas caminables observadas cerca del templo de Rookgaard; no programar una secuencia ciega. Registrar posición previa, dirección solicitada, hora y posición observada después. No marcar una acción por éxito solo por haberla enviado.
3. Tras confirmar los tres pasos, validar un cambio de piso en una salida conocida. Si no hay observación fresca, si la posición contradice el destino o si se activa Detener, cancelar sin pasos posteriores y registrar el motivo. No se ejecuta contra el Global público.
4. Registrar revisión del lab, caso, condición esperada, evidencia observada y resultado PASS, FAIL, BLOCKED o NOT_RUN. Solo la evidencia real permite PASS/FAIL de juego. Una vez validado el control, agregar objetivos de NPC/quest respaldados por el catálogo 8.60, que ya incluye el piloto de Santiago, sin validación de progreso en vivo.

## Comprobación reproducible

Desde la raíz: `python -m bot.player_preflight`. Guarda un JSON local bajo `data/player-tester-reports/` (fuera de Git) y nunca inicia servicios ni manda acciones. Una conexión TCP no prueba identidad ni autoriza actuar. El adaptador LIVE es todavía un placeholder y el bridge existente solo observa posición.

## Estado y siguiente prueba

- Paso individual confirmado en TestQA: (32097,32220,7) a (32097,32219,7).
  Lo ejecutó el puente local acotado; el adaptador general de PlayerEngine
  sigue sin conexión de escritura. No equivale a completar The Beginning.
- `python -B -m bot.rook_test_report` lee el último informe guardado del
  piloto. No arranca procesos, no manda órdenes ni comprueba una sesión activa.
- Javier confirmo la prueba de dos casillas del templo (10 dic 2026).
  No se vuelve a usar como requisito pendiente para Santiago.
- Preflight Santiago (18:25 UTC): MariaDB, TFS y API escuchan solo en
  loopback. Se comprobaron los hashes del OTBM, XML y Lua de Santiago.
  TestQA sin telemetria fresca: ultimo punto (32097,32219,7).
  Santiago tiene spawn en (32032,32273,6). La ruta y el cambio de piso
  no tienen validacion; el puente existente ejecuta solo un paso fijo.
  The Beginning: LIVE NOT RUN. No se enviaron ordenes de juego.
- Una skill de coordinación puede invocar preflight, ejecutor y reporte,
  pero no es el motor ni debe leer tokens o tocar producción. No depende
  de Tailscale, del visor ni de un modelo por movimiento.
