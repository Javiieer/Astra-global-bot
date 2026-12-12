# The Beginning: QA por segmentos (solo Global Bot Lab 8.60)

## Tutorial completo hasta cruzar el puente

El orquestador `services/lab/rookgaard-tutorial-sequence.ps1` encadena el
inicio de Santiago, el cofre y el arma, y luego la continuación por Zirella y
Carlos hasta cruzar el puente. Usa `Rook QA Heal`, nivel 1, sin experiencia ni
objetos, desde el punto QA verificado `(32030,32274,6)`; navega por el OTBM
hasta Santiago, sin editar la posición de la base. Si se proporciona un informe
PASS del arma, omite los dos primeros segmentos y valida ese checkpoint.

```powershell
pwsh -NoProfile -File services/lab/rookgaard-tutorial-sequence.ps1 `
  -Character 'Rook QA Heal' `
  -VisibleClient
```

Para reanudar solo desde un checkpoint auténtico del arma, se puede indicar
`-OpeningReport '<informe PASS del cofre>'` para reanudar después del cofre, o
`-SantiagoReport '<informe PASS del arma>'` para ir directamente a la cueva.
Al reanudar el segmento del cofre tras una salida abrupta, `-AfterChestPosition`
admite el tile real guardado `(32033,32273,6)` o `(32034,32273,6)` y vuelve al
lado accesible de Santiago antes de hablar. El modo inicial exige la posición conocida
del scout limpio; si cambian la cuenta, posición, inventario o progreso, la
validación falla cerrada antes de iniciar el siguiente tramo.

El corte de memoria para este perfil ligero permite iniciar con 500 MiB libres
y cierra solo el Astra QA dedicado cuando la memoria cae por debajo de 500 MiB.
No cambia TFS ni el cliente Astra normal. Cada continuación requiere un reporte
PASS del mismo personaje, posición esperada y huella fijada del TFS; cualquier
reporte ambiguo o fallo detiene la secuencia.

La segunda etapa comienza junto a Santiago en `(32033,32273,6)` y exige
llegar caminando al pueblo en `(32075,32246,7)`. El reporte debe contener las
pruebas de Santiago y las tres patas de cucaracha, el encargo de leña de
Zirella, el cambio de atuendo y comercio de comida con Carlos y el cruce a pie.
La ruta se vuelve a calcular desde el OTBM local y los puntos de transición se
comprueban contra el mapa y el estado observado por Astra.

La referencia primaria es el [anuncio de CipSoft de junio de 2008](https://www.tibia.com/news/?id=767&subtopic=newsarchive): establece el orden
Santiago → Zirella → Carlos y describe las lecciones de equipo, objetos, madera,
atuendo y comercio. El [resumen de The Beginning](https://tibia.gg/en/wiki/the-beginning)
aporta el detalle del sótano, la leña y la comida, y el [spoiler ilustrado de
Tibia Wiki](https://www.tibia-wiki.net/wiki/The_Beginning_Quest/Spoiler) sirve
para comparar escenas; ninguno sustituye la prueba en el TFS Mateuz 1.8.
El video [The Old Tutorial Island](https://www.youtube.com/watch?v=raA_j_sILfU)
se usa solo como referencia visual histórica, no para inferir coordenadas ni
comportamiento del datapack. Guías actuales de Dawnport quedan fuera del guion
8.60.

El bot no usa IA. El piloto del 10 de diciembre confirmó 93 pasos, un cambio a piso 6 y diálogo con Santiago, no el guardado del diario.

1. **Ruta:** cada paso requiere la posición observada. Confirmar a Santiago en el piso 6.
2. **Inicio:** diario inicial 0, cofre 50080 sin reclamar. Saludar y exigir diario 1. No se envía el primer yes sin esa evidencia.
3. **Encargo:** primer yes da las instrucciones y debe dejar el diario en 1. Segundo yes debe cambiarlo a 2. Sin respuesta válida, el bot se detiene; no vuelve a enviar yes a ciegas.
4. **Cofre y regreso (verificado en vivo):** verificar ruta y tile del cofre 50080, observar la marca de recompensa y el abrigo en inventario. Volver con Santiago y observar diario 3. Separar después el resto del tutorial y la entrega a Zirella. Ninguno de esos pasos cuenta como completo por haber pasado el piloto.
5. **Persistencia (verificada al volver a entrar):** volver a entrar y comparar el estado; no atribuir persistencia a una lectura en memoria.

El observador de solo lectura está en services/lab/santiago-quest-observer.lua. No se instala en Global ni junto a servicios publicados. Para activar en el próximo arranque controlado del lab: fijar ASTRA_LAB_SANTIAGO_SCOUT_GUID en el proceso TFS al GUID verificado del scout de pruebas y copiar el archivo al directorio data/scripts/talkactions del lab aislado. Por defecto no registra el comando. No requiere GM ni cambia el mundo. Sin observador, el piloto se bloquea antes de hablar con Santiago. Sin diario inicial 0, no intentar reiniciar al personaje ni modificar sus datos; usar un scout limpio de la identidad configurada.

La evaluación del panel no debe convertir textos de chat ni un PASS del piloto en misión completa. El log etiqueta cada lectura como QUEST_CHECKPOINT. Al terminar, el runner importa las lecturas validadas al panel. Ningún registro de otra sesión ni diálogo del NPC cuenta como evidencia.

## Extensión optativa: cofre y regreso

Usar -CheckChest solamente en el lab. El plan requiere partir del lado este de Santiago (32033,32273,6); la ruta se comprobó estáticamente sobre el mismo OTBM. Va seis pasos hasta quedar al sur del cofre (32032,32276,5), sube del piso 6 al 5, y vuelve en otros seis. El cofre visible es el 7757; el script exige el UID 50080 y entrega el abrigo ID 3562 dentro de la bolsa. El bot lo usa una sola vez y exige reclamo registrado, un abrigo y diario 2 antes de volver. El regreso exige diario 3. Se verificaron en vivo, incluidos el cambio de piso y el regreso. En una segunda sesión se volvió a observar el diario 3 y el abrigo, sin abrir el cofre de nuevo. El panel sigue mostrando solo los dos primeros hitos hasta incorporar cofre y regreso al contrato del catálogo.

## Continuación desde los puntos verificados

- `-ResumeWeapon`: parte al lado de Santiago, con diario 3 y cofre registrado. Confirma el abrigo equipado, verifica que el personaje aún no tenga el arma, acepta el encargo y exige diario 4 y arma 3270 equipada. **Verificado en vivo**.
- `-ResumeCellar`: parte del mismo punto, pero exige diario 4 y el arma equipada tras volver a entrar. El OTBM da una ruta de 29 pasos a (32035,32285,9) con tres cambios de piso. Cada paso, incluidos los cambios de piso, requiere una posición confirmada en Astra. **Verificado en vivo:** 29 pasos, tres cambios de piso y diario todavía en 4. La llegada no verifica el combate ni la entrega.
- Siguiente segmento de juego: conseguir tres patas (7882), regresar y comprobar que Santiago las consume, otorga 100 EXP y cambia el diario a 5. No pasar al siguiente punto si falta una de esas pruebas.
- El análisis del OTBM dio 29 pasos candidatos de Santiago a Zirella, 19 de Zirella al árbol seco, 15 de la salida de la cueva de Zirella a Carlos y 20 de Carlos al puente. Son rutas estáticas pendientes de validar en Astra, no quests completadas.

## Corrida completa de QA en Astra — 11 de diciembre de 2026

- Engine confirmado por el reporte: Mateuz TFS 1.8, protocolo 860, SHA-256
  `7D4911334A86E293CD9EEBDDFB7A38D7888668ADA48C51D24DC6B11D242568EC`;
  mapa Client ID y `items.otb`/`items.xml` coinciden con los hashes fijados.
- `Rook QA Heal`, personaje de prueba nivel 1 sin objetos, avanzó por ruta
  OTBM hasta Santiago. Reporte inicial `bc6e1310f86b4e08a853d5238418087b`:
  cofre, bolsa y regreso reconocidos. Reporte del arma
  `956367e2aa7940e48f4b47b1ed999ec2`: Santiago reconoció el cofre, comprobó
  el abrigo y entregó el club en el tile accesible `(32033,32273,6)`.
- Corrida final `653255109cf34898a73f87c7897db9e2`: tomó la antorcha, mató y
  recogió tres patas de cucaracha, las entregó a Santiago por 100 EXP, probó
  el pescado (135→136 HP), completó la leña con Zirella por 50 EXP, obtuvo
  pala y cuerda, activó la selección de atuendo con Carlos, consiguió jamón,
  lo vendió por 2 gp y cruzó el puente a pie. Estado final: PASS en
  `(32075,32246,7)`, 155 HP. La memoria libre mínima durante Astra fue 506 MiB;
  el corte de 500 MiB no se activó.
- Se corrigió el destino de interacción con Santiago: `(32034,32273,6)` queda
  detrás del muro para hablar; Astra confirmó diálogo desde `(32033,32273,6)`.
  El script ahora se aproxima al NPC antes de hablar. Después del comercio, la
  secuencia también exige el `ready` de Carlos y su respuesta antes de cruzar;
  ese paso se añadió tras esta corrida y queda pendiente de una futura corrida
  completa para verificarlo en vivo. El PASS registrado confirma la venta y el
  cruce, no esa última palabra.
- La bitácora registró mensajes `There is not enough room` durante la etapa de
  mochila, aunque club, antorcha, botín y pagos posteriores quedaron confirmados.
  Astra también mostró errores al guardar sus ajustes, al descargar una barra
  lateral y al cerrar la ventana de atuendo; se clasifican como defectos del
  cliente de QA, no como fallo de las mecánicas de TFS. El cierre de sesión
  completó y el reporte siguió siendo PASS.
- Referencia mecánica: [anuncio original de CipSoft de 2008](https://www.tibia.com/news/?id=767&subtopic=newsarchive),
  [transcripción y guía de The Beginning](https://tibia.fandom.com/wiki/The_Beginning_Quest)
  y [resumen de premios y NPCs](https://tibia.gg/en/wiki/the-beginning). Para
  revisar la apariencia de la isla se consultaron [Tutorial Island 2009 (YouTube)](https://www.youtube.com/watch?v=d-ovCfo_kTQ)
  y [Tutorial Island 8.60 (YouTube)](https://www.youtube.com/watch?v=VRL6iVk-DsI);
  se usan como referencias visuales, no como evidencia de la ejecución local.

## Orden pendiente: recuperar el diario después del reinicio

Estado verificado en MariaDB del laboratorio: el scout conserva 2 patas,
el abrigo y el arma; su posición guardada es (32038,32295,9). Astra observó
diario 0 y cofre sin marcar tras el reinicio. El progreso anterior en 4 se
observó en vivo, pero no sobrevivió al reinicio. No usar TestQA para
reanudar esta corrida ni afirmar que el scout perdió la mochila.

1. Comprueba el estado en vivo tras iniciar solo el Astra de pruebas:
   personaje, posición, diario, marca del cofre y cantidad de patas.
2. Si se confirma el diario 0, sal de la cueva por las dos escaleras y
   vuelve a Santiago usando rutas normales. Verifica cada cambio de piso.
   El mapa permite tramos de 13, 16 y 11 pasos entre escaleras y NPC;
   las dos interacciones de escalera requieren confirmación en Astra.
3. Repite únicamente el diálogo y las acciones legítimas que Santiago
   solicite; verifica la transición del diario con el observador.
   No hagas cambios en la base ni otorgues objetos para pasar la prueba.
4. Antes de volver a cazar, comprueba que el encargo esté activo y el
   estado se conserve tras el guardado normal y volver a entrar.
   Una nueva comprobación tras reinicio es una prueba separada.
5. Si quedan dos patas, consigue la tercera. Verifica la entrega:
   consumo de 3 patas, +100 EXP y diario en 5. No cambies la misión
   completa a verde por verificar solo esa entrega.

Esta orden es una instrucción pendiente, no una corrida lanzada. Conservar
el límite de arranque y el monitor de memoria del cliente automatizado.

## Caso de QA: muerte y recuperación de botín

- Una mochila que cae al morir es una mecánica esperada, no un fallo por
  sí sola. Registra qué personaje murió, qué llevaba y si la mochila
  quedó en el cadáver; no deduzcas la pérdida solo por ver la muerte.
- Al reconectar, comprueba el punto de reaparición, salud, equipo,
  mochila, patas y diario. Compara con la última lectura previa a la
  muerte e identifica si hubo también reinicio o cierre abrupto del lab.
- Si faltan patas y el diario sigue con el encargo activo, recupera el
  botín del cadáver si aún existe y se puede hacer de forma normal.
  Si no, consigue solo las patas que falten. Si cambió el diario, no
  reanudes la cacería a ciegas: registra el incidente por separado.
- Registrado en esta sesión: Javier observó una muerte, pero no quedó
  comprobado con el log qué personaje murió ni qué cayó. En el scout
  automatizado, MariaDB confirmó dos patas, arma y abrigo. Su diario
  ya aparecía en 0 antes de la muerte reportada; no se le atribuye
  ese reinicio del diario a la muerte.
- Pendiente: prueba controlada con evidencia antes y después de morir,
  sin reiniciar el servidor durante la misma prueba. Verificar
  persistencia tras reinicio del servidor en una corrida distinta.

## Verificación en vivo: regreso desde la cueva

- Corrida 5a962404b97b4a899abdc1e6b677f653: PASS solo para el recorrido.
- El scout volvió desde (32038,32295,9), usó las dos escaleras y llegó junto a Santiago en (32033,32273,6), con 150 HP.
- El observador confirmó diario 0 tanto al salir como al llegar. Esta corrida no habló con Santiago ni cambió el diario: la misión no está en verde. Siguiente segmento: diálogo normal y verificación del primer cambio de diario.

## Verificacion en vivo: encargo recuperado

- El scout saludo a Santiago y el diario avanzo de 0 a 1 (corrida f903f131585a415e8ad055894ccda7f6).
- Tras reconectar, el diario seguia en 1. El primer yes dio las instrucciones sin cambiar el diario; el segundo yes lo movio de 1 a 2 (corrida 86c6c7befe5a45f79a67cc8679200129).
- PASS solo para este segmento. El scout conserva un abrigo, con el cofre sin reclamar; no se abrio el cofre ni se otorgo equipo. Antes de continuar, revisar esa diferencia para no duplicar recompensas.
- Al cerrar, el perfil ligero registro errores al guardar configuracion y al descargar la barra lateral; ocurrieron despues del PASS del dialogo.

## Recorrido visible sin reclamar el cofre

- Corrida 68637c1158e04047ae8f0ddbce150aaf: el scout recorrio seis pasos al cofre, cambio del piso 6 al 5, y regreso en seis pasos al punto junto a Santiago.
- Diario 2, cofre sin reclamar y un abrigo antes, durante y despues del recorrido. El cofre no se abrio. Se verifico la navegacion; el encargo completo sigue pendiente.
- La demo visible pone Astra al frente y deja pausas para mirar. Solo usa la copia local del laboratorio y mantiene el control de memoria.
