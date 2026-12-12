# Bitácora global del scout | OpenTibia 8.60

Esta bitácora registra el juego del **Rook Campaign Scout** en el lab aislado. No se modifica el servidor original. Las pruebas de Rookgaard abren la campaña, no definen su límite.

## Dónde va la historia

- **Tutorial y cruce verificados:** Santiago, Zirella, venta de jamón a Carlos y puente. El scout llegó al templo de Rookgaard.
- **Curación verificada:** Cipfried curó al scout mediante diálogo. Se comprobó por separado el saludo y `heal`.
- **Comercio reconocido:** Obi mostró precios; Tom explicó qué compra. El scout conserva 2 monedas. No compró equipo.
- **Encargo de Seymour descubierto:** `hi → student → mission`; ofrece 2 monedas por una rata fresca. No se ha entregado ni verificado el pago.
- **Suministros:** tres arándanos recogidos y conservados tras reconectar. El regreso desde el norte seguía pendiente al iniciar esta etapa.
- **Rutas a descartar:** la incursión anterior por alcantarillas perdió demasiada vida. No volver automáticamente. El traslado administrativo de rescate no cuenta como prueba.

Los detalles anteriores y sus corridas están en [el registro de entrenamiento](ENTRENAMIENTO_SCOUT_860.md).

## Sesión en curso
<!-- scout-live:start -->
- Estado: **Finalizada**. Última comprobación: 2026-12-11 19:58:15 UTC.
- Corrida: `5b3082fcffc44d5c955c0ae76b95087f`. Pasos confirmados: **5986**. Bloqueos observados: **38**.
- Explorar o llegar a un punto no acredita quest, comercio ni recompensa.
- Despejes por combate: **0**. Interrumpidos: **0**.
- Última observación: **32097,32215,7**, 155 HP, 175 XP.
- Llegadas de esta sesión: 32097,32220,7.
- EDGE_BLOCKED: 32099,32218,7 hacia 32098,32217,7; no_position_confirmation.
- EDGE_BLOCKED: 32097,32216,7 hacia 32097,32215,7; no_position_confirmation.
- EDGE_BLOCKED: 32096,32215,7 hacia 32096,32214,7; no_position_confirmation.
<!-- scout-live:end -->

## Cómo se toma una decisión

Los pasos confirmados por Astra entran en memoria junto con sus coordenadas. Cuando una orden no mueve al scout, esa conexión se penaliza temporalmente y se busca otra sin cambiar de piso. No vuelve a las cuevas en este modo. Prioriza caminar por un desvio y solo puede combatir una rata que este ocupando el siguiente paso necesario. Si no hay un paso viable, reevalúa sin cerrar sesión. Conserva el corte de RAM libre a 500 MiB y el de salud crítica.

El siguiente objetivo de misión es completar una entrega de Seymour con evidencia de inventario y oro antes y después. Nivel 8, Oráculo y Thais siguen sin validar en partida.

## Diagnostico del pasillo norte
- 14:35 UTC: el cliente sigue conectado en (32098,32186,7), con 155 HP y 175 XP. No hay pasos confirmados en esta sesion.
- El grafo cargado no tiene ruta al templo ni siquiera con todos sus tiles libres. El generador anterior excluia un radio alrededor del gato; el Lua local de Cat indica hostile=false y golpe de 0.
- Al corregir la clasificacion, reaparece la casilla (32093,32185,7) y existe una ruta estatica de 45 pasos al templo. No se ha recorrido: Astra debe validar cada paso y los ocupantes en vivo.
- La bitacora diferencia conectado sin avance de desplazamiento observado. La correccion del navegador queda preparada, no aplicada a la sesion cargada: requiere reconectar al personaje sin reiniciar su historia.

## Despejar un paso sin convertir la marcha en caza
- Se busca primero un recorrido caminable sin combatir. Si no lo hay, se considera solo una rata aislada que ocupa la casilla contigua por la que pasa una ruta valida. Sin persecucion; no se golpea a gatos, otros animales pasivos, NPC, jugadores ni objetos.
- Se exige al menos 145 HP al iniciar y se cancela si baja a 135, pierde mas de 7 HP, aparece otra amenaza, cambia el objetivo o pasan 18 segundos. Espera al menos 90 segundos entre intentos. Solo se anota el paso cuando Astra confirma el movimiento.
- Sintaxis Lua y 45 pruebas del proyecto aprobadas. La rama de combate requiere un bloqueo elegible observado en partida; no se cuenta como validada por cruzar un pasillo libre.

### Reconexion autorizada y primer paso confirmado
- La corrida e5edaa3909ae4870900cb78689a886fe retomo (32098,32186,7) sin perder 155 HP, 175 XP ni los 3 arandanos. Astra confirmo el paso al oeste hasta (32097,32186,7). Desde ahi el cliente no encontro otro paso util; no se marco regreso al templo.
- No hubo objetivo elegible para combate en el control de la corrida. Queda pendiente distinguir ocupante y terreno en la siguiente casilla. Se mantuvo abierta la nueva sesion para seguir observando.


## Plan continuable de Rookgaard 8.60

La [ficha por máquina y pruebas de aceptación](../content/quests/rookgaard/v1/scout-progression-860.plan.json) vincula los identificadores de WikiTibia con las huellas del mapa, spawns y catálogo 8.60 del lab. No activa pruebas ni modifica el servidor ni la rama de Codex.

| Etapa | Lo que ya sabemos | Lo que falta acreditar |
|---|---|---|
| Regresar al templo | Ruta estática de 44 pasos. El siguiente tile (32096,32186,7) tiene césped 4519/6216 y se clasifica como caminable en OTBM; norte y sur del scout tienen muro 1295. El grafo de superficie no encuentra desvío que evite esa casilla. | Acción y posición en Astra. No atribuir el bloqueo a un gato sin observarlo justo en esa casilla. |
| Seymour, primer ingreso | WikiTibia [Seymour](https://tibia.fandom.com/wiki/Seymour), artículo 1683. La coordenada de la Wiki (32104,32190,7) y el spawn del lab (32103,32195,7) difieren; el diálogo real funcionó desde (32103,32196,7). | Una rata fresca válida, pérdida exacta de una en inventario y +2 gp; repetir sin cadáver paga cero. No cambiar storages ni descartar una falla de config sin medir los IDs del cadáver fresco. |
| Protección antes de cazar | [Wooden Shield](https://tibia.fandom.com/wiki/Wooden_Shield), artículo 1727; el catálogo Lua local ofrece el escudo a 15 gp con Dixi. [Studded Shield Quest](https://tibia.fandom.com/wiki/Studded_Shield_Quest), artículo 3213, candidata aparte. | Confirmar precio de comercio, pago con oro ganado jugando y objeto equipado. No comprar una daga sacrificando protección sin evidencia. |
| Aprender y subir a nivel 8 | Meta 4200 XP; comida y Cipfried ya se probaron por separado. | XP antes/después, HP mínimo, curaciones reales y regreso. Empezar con una rata aislada; nunca repetir en automático la cueva descartada. |
| Oráculo y continente | [The Oracle](https://tibia.fandom.com/wiki/The_Oracle), artículo 1215, (32104,32190,6). CipSoft confirma [Isla del Destino](https://www.tibia.com/news/?id=785&subtopic=newsarchive) y [salida en nivel 8 o 9](https://www.tibia.com/news/?id=1112&subtopic=newsarchive). | Nivel 7 denegado; nivel 8 llega a la Isla del Destino y conserva ubicación al reconectar. Elegir vocación y recién después probar el viaje a Thais. |

**Regla de versión:** contrastar con [lanzamiento 8.60](https://www.tibia.com/news/?id=1387&subtopic=newsarchive). [La línea nueva de Rookgaard de 2011](https://www.tibia.com/news/?id=1756&subtopic=newsarchive), incluidos Rookie Guard/Vascalir, no se habilita por aparecer en guías actuales. Una pista de la Wiki no da por válido un Action ID de la rama que Codex está reparando: registrar el SHA, el script y la evidencia observable antes de cambiar el estado de una prueba.

**NexaMap:** el permiso de acceso al editor caducó antes de consultar su MCP. El análisis de esta vuelta procede del OTBM fijado del lab. Cuando haya acceso, comprobar el mismo mapa y activos 8.60 en map_info/client_info, leer la franja 32093..32099 x 32185..32187 del piso 7 y probar path_check y floor_transitions en solo lectura. No guardar cambios del mapa.

**Desconexión observada:** la corrida e5edaa3909ae4870900cb78689a886fe quedó sin movimiento en (32097,32186,7), 155 HP y 175 XP. El servidor avisó que desconectaría por inactividad y registró disconnected al terminar; la ventana de Astra permaneció abierta. No se relanzó ni se marca avance adicional.

### Regreso desde el norte confirmado en Astra
- El TFS aislado se volvio a iniciar sin tocar produccion. Corrida 5b3082fcffc44d5c955c0ae76b95087f: Astra vio el tile (32096,32186,7) libre, caminable con y sin criaturas; IDs 4519/6216. El scout lo cruzo normalmente. El bloqueo previo no demuestra un defecto permanente del mapa ni identifica al ocupante anterior.
- Regreso confirmado a (32097,32220,7): 45 pasos verificados, 33 ordenes sin cambio de posicion antes de la llegada. No equivalen a 33 tiles invalidos; el navegador encontro varios desvios. Volvio con 155 HP, 175 XP y 3 arandanos.
- Siguiente prueba de Seymour: en el datapack rat crea el cadaver 5964; el XML lo convierte a 3994 (duracion configurada de 10 s para el primer estado), que Seymour exige y consume; despues 3994 puede pasar a 3995, no elegible. Verificar la conversion, inventario -1 y +2 monedas en vivo antes de marcar la entrega. No se ha hecho la entrega.
