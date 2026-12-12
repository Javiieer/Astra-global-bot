# Cerebro del bot y límites de evidencia

Fecha: 2026-12-11  
Alcance: `Astra-global-bot`, cambios locales del planificador. No certifica una sesión LIVE.

## Cerebro determinista

`bot/player_engine.py` contiene la política de decisión para acercarse a un NPC y decidir si una acción está soportada. El modelo de lenguaje no decide cada paso de movimiento.

- La ruta del mismo piso usa búsqueda A* sobre casillas clasificadas como `WALKABLE_CANDIDATE` por NexaMap o el fixture de simulación.
- Bloqueadas, condicionales, ausentes y desconocidas no se convierten en pasos. Las diagonales no cortan esquinas por paredes o datos desconocidos.
- Se camina hasta una casilla adyacente y la llegada se mide con la misma regla de adyacencia que usa la interacción.
- Ataque, curación y equipamiento permanecen bloqueados mientras el adaptador no ejecute y confirme esas acciones. El motor detiene la corrida con su causa; no genera eventos ficticios ni reintenta en bucle.

Ollama puede ayudar a redactar planes JSON de misiones. Esos planes deben validarse contra la versión 8.60, el mapa y los requisitos registrados; el motor aplica reglas deterministas y conserva evidencia por acción.

## Estado de integración

- `LiveAdapter` aún es un placeholder; no alimenta `PlayerEngine` con órdenes confirmadas de Astra.
- `astra_lab_position` reporta posición. `astra_lab_rook_step` es un piloto aislado de un solo paso y no constituye un controlador autónomo general.
- En la revisión de esta fecha, Astra mostró error de conexión 2. Los servicios del laboratorio respondieron por loopback, pero esa conectividad no acredita una identidad de personaje ni una sesión de juego.
- Resultado LIVE de misiones y combate: `NOT_RUN`.

El runner de Astra es un canal distinto al `LiveAdapter`. `services/lab/santiago-runner.ps1` instala temporalmente `astra_lab_tester` en la copia aislada del cliente, genera un plan Lua determinista y espera eventos de diálogo, inventario, combate, salud y logout. En la corrida `090619646a8c44baa9f208bb658c6ccd` ejecutó seis scouts de Blood Brothers y en `bfe5705eaa1f45c49984f4db7247b387` tres de Black Bert. Es evidencia del tester autónomo del laboratorio, no una autorización para controlar servidores externos.

La siguiente capa pendiente es unir el `LiveAdapter` con esos mismos eventos de misión. Hasta que exista ese puente, el motor Python conserva el comportamiento de fallo cerrado y el runner Lua sigue siendo el ejecutor autónomo validado.

## Verificación local

- `python -B -m unittest discover -s tests -v`: 49 pruebas pasaron.
- `python -B tests/test_player_engine.py`: 9 comprobaciones pasaron.
- `python -B -m bot.player_preflight`: servicios TCP locales accesibles; preflight sigue `BLOCKED` porque falta el adaptador de acciones y observaciones LIVE.
- Recorridos de demo son `SIMULATED`; nunca se cuentan como recorrido o quest verificados en Astra.

## Siguiente evidencia necesaria

Antes de ampliar el control LIVE, el adaptador debe leer una sesión fresca de TestQA, pedir una acción acotada, verificar el recibo y comparar la posición observada. Luego debe añadir, por separado, conversación y progreso de misión comprobado por diario/inventario, curación y combate con resultados visibles. Los cambios de piso y acciones condicionales necesitan destinos y requisitos del mapa confirmados. Si falta telemetría, identidad o confirmación, la corrida se detiene.
