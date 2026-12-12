# Astra Global 8.60: cliente funcional y puente QA

## Cómo arrancar la prueba

1. Abrir el acceso directo del escritorio **Global 8.60 - Astra** (cliente instalado en `AstraClient-main`). El ejecutable verificado tiene SHA-256 `A3279F577FAB64CC7C23EBEDA107EB5F928F1A81AE0C90A2D70643387425A726`.
2. En Astra, elegir **Laboratorio 8.60** (`127.0.0.1:7171`) y entrar manualmente como **TestQA**. No se requieren cambios al servidor Global original.
3. Abrir el panel local (`http://127.0.0.1:5173`) y consultar **Telemetría del cliente**. No pulsar **Iniciar** para esta prueba: ese botón es del simulador.

## Módulo

El puente removible `mods/astra_lab_position` se carga al iniciar el cliente funcional. Deja intacto `sentinel_qa` y no automatiza movimiento, diálogos ni login. Su código está en `client/bridge/astra_lab_position/`; la copia instalada incluye `lab_port.lua`, generado con el puerto `services.bot_api` de `ports.json`.

Acepta únicamente al personaje TestQA en el laboratorio local 8.60. Cada dos segundos envía X/Y/Z, personaje, versión y host, stats de vida/mana/soul/nivel/capacidad y hasta 64 criaturas visibles del piso actual por loopback a `127.0.0.1:8091/api/bot/position`; el backend valida perfil y tipos. React consulta la misma ruta mediante el proxy local. Un pulso vigente muestra **Conectado**; sin posición muestra **Sin datos**; el servicio marca un pulso vencido como **Desactualizada** tras unos 10 segundos. Estas posiciones van en la tarjeta, no en el mapa simulado.

El módulo de posición solo reporta. `LiveAdapter` es otra interfaz del motor, no el adaptador del panel React. El primer canal de acciones permite pedir un paso adyacente en el mismo piso y parar; Astra responde con un recibo de posición. El motor ya recibe stats y criaturas reales para evaluar riesgo, pero no hay interacción NPC, login, ataque ni curación LIVE. Una secuencia de pasos confirmados no equivale a completar una quest.

El canal requiere que el servicio Python esté escuchando en loopback, los dos módulos `astra_lab_position` y `astra_lab_control` estén instalados y TestQA esté conectado al mundo local. El control no consume movimientos automáticamente: solo ejecuta un paso cuando una instancia explícita de `LiveAdapter` publica un comando. No reutiliza el botón **Iniciar** del panel, que permanece en modo SIMULATED.

## Evidencia y pendientes

- 9 de diciembre de 2026 (hora de México): Astra mostró a TestQA en Forgotten Lab. El panel recibió coordenadas reales y pasó de `32097,32220,7` a `32095,32214,7` tras el movimiento manual. También se verificó que los pulsos siguen llegando con el personaje quieto.
- La validación de identidad, la cola de un solo comando y los recibos tienen pruebas locales. La prueba de movimiento/parada con Astra y el panel aún está pendiente.
- 11 de diciembre de 2026: se reinició el backend para cargar el canal LIVE y el reporte ampliado de stats/criaturas; `/api/bot/live/next` respondió `idle` y `/api/bot/position` `no_position`. No había Astra conectado. El preflight del lanzador requiere 1,800 MiB libres y midió 1,163 MiB; se respetó el bloqueo y no se abrió el cliente ni se movió a TestQA.
- No usar `astra-run` ni `astra-run-global-qa` para esta prueba: ambas copias fallaron antes de cargar los módulos con `Unable to get local dir: permission denied`. Copiar más archivos no corrigió ese error.
