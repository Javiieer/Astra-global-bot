# AstraClient bridge

Esta carpeta contiene el puente de QA para el cliente Astra 8.60 existente; no duplica el cliente.

## Módulo mantenido

`astra_lab_position/` envía telemetría read-only por loopback: posición, vida/mana/soul/nivel/capacidad y criaturas visibles del mismo piso, clasificadas como NPC, jugador o monstruo. El backend admite el perfil aislado `TestQA`, versión `860` y host `127.0.0.1:7171` (con o sin el sufijo de versión). El panel React lee la posición reportada, pero no ejecuta el juego.

```json
{
  "x": 123,
  "y": 456,
  "z": 7,
  "floor": 7,
  "character": "TestQA",
  "client_version": 860,
  "world_host": "127.0.0.1:7171:860"
}
```

`position_bridge.lua` es un prototipo anterior y no se debe instalar. `astra_lab_control/` es el canal LIVE inicial: admite un paso adyacente en el mismo piso por orden y la orden de parada. Astra vuelve a validar personaje, cliente, servidor, tile y coordenadas de llegada. No implementa conversación, login, combate ni curación.

La API se mantiene en loopback y la validación del perfil es una barrera de alcance de QA, no autenticación para exponerla públicamente. La sesión en Astra debe iniciarse manualmente. `LiveAdapter` no se conecta a la ruta SIMULATED del panel: su instancia debe crearse explícitamente desde un proceso de QA y debe cerrarse con `stop()` para recibir el recibo de parada.
