# QA de The Beginning en Astra — 12 de diciembre de 2026

## Módulo astra_lab_tester

La primera pasada continua corresponde al guion previo. La variante modular se comprobó por tramos en Astra contra el mismo mapa. Cada ejecución del acceso Tutorial QA.cmd crea un scout nuevo. Requiere los servicios del laboratorio encendidos, la cuenta QA local y los recursos originales de Tester-Bot-TFS-1.8. El CMD usa ExecutionPolicy Bypass solo para su proceso de PowerShell.

- d59e16e0534a41e283429f3b5505b1cf registró 314 pasos antes de perder conversación con Carlos. Se observó movimiento durante el saludo. Se añadió una parada y espera antes de hablar.
- 825b884841cf4e27960db3079e63765f registró 291 pasos de Rook Lab 1e081a4634, incluidas la curación con pescado de 135 a 136 HP, la entrega de leña y la pala. El guion esperaba el montículo cerrado. La primera reanudación e6d34630f6e2400c8eb26ce7e409a661 buscó la pala solamente en la bolsa. Ahora revisa también el equipo.
- 6ff511c8233f40b5a9dd27e45f124652 completó los 70 pasos restantes con el mismo scout. Observó el hueco abierto 7755, salió con la cuerda, habló con Carlos, cazó un ciervo, vendió Ham por 2 gp, recibió la confirmación de ready y cruzó a 32075,32246,7 con 155 HP. Mínimo de 1110 MiB libres y máximo observado del cliente de 676 MiB en este tramo. La apertura con pala se verificó separadamente en la pasada continua anterior.

Para reanudar un fallo al excavar, sustituir -NewScout y -FromPosition con su valor por -ResumePile seguido del nombre de la carpeta de ejecución de 32 caracteres. Exige el informe del fallo y comprueba personaje, posición, experiencia y pala. El resultado pile_to_bridge solo acredita la salida y el tramo final. Si pile_already_open es verdadero, queda sin comprobar la apertura con pala en ese intento.

Pendientes de prueba independiente quedan la parada manual y el corte por salud. El cliente ligero emitió avisos de escritura de configuración, textura ausente y descarga de módulos. La huella de entergame.lua se restauró al cerrar. El recorrido usa el módulo temporal junto con el guion del lanzador. Los demás NPC y ciudades precisan planes propios.

## Resultado del guion inicial

**Completada en Astra por el scout** desde la playa hasta la entrada de Rookgaard. El recorrido verificó las etapas de Santiago, Zirella y Carlos, y el cruce del puente con un personaje de prueba recién creado.

| Dato | Evidencia |
| --- | --- |
| Personaje | `Rook Full Trial`, nivel 1 al iniciar, 0 experiencia y sin equipo |
| Motor | Mateuz TFS 1.8, protocolo 860; QA local aislado en `127.0.0.1:7171/7172` |
| Run | `a2c77d8eb6fb4900b30db92771f3ca8a` — `PASS`, 348 pasos del guion confirmados |
| Destino | `32075, 32246, 7` — entrada a la villa de Rookgaard |
| Mapa ClientID | SHA-256 `E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A` |
| `items.otb` / `items.xml` | SHA-256 `FBBA97522DC39CC927A765C4D7EA916DF29C9F3CF49A652E1402956904F0C45E` / `A8B782D0E586D4F7A67D749B739949D1ED590482557B07A573D8B1025D2D0E13` |
| Astra QA | Huella verificada: `AstraClient.exe` `A3279F577FAB64CC7C23EBEDA107EB5F928F1A81AE0C90A2D70643387425A726`; `init.lua` `5FA9CEA1E96A8091169A2597E717F8192DCD49BC880C2A4B47DEC39D683DC7D5`; `entergame.lua` `362468A74F3277DCCE7D33B2CA47C48BC1B9D9E60CB9EAA33FB8AADCF8F4DBE1` |
| RAM | Perfil ligero activo. Guard configurado en 500 MiB libres; 492 muestras, mínimo observado 957 MiB. No se activó el cierre de seguridad. |

## Recorrido observado

- **Santiago:** bienvenida y aceptación; cofre de la bolsa con Coat; equipar Coat y Club; cofre de la antorcha; tres patas de cucaracha; entregar las patas, comprobar 100 de experiencia y completar las indicaciones de curación/comida.
- **Zirella:** aceptar la tarea, cortar la rama, arrastrarla tile por tile al carro, recibir 50 de experiencia, abrir la puerta, obtener la pala, abrir el montículo, obtener la cuerda y usarla para salir.
- **Carlos:** abrir el selector de atuendos, aceptar la tarea, cazar un conejo y obtener Meat, vender una pieza por 2 gp, caminar hasta el otro lado del puente.
- **Fin:** el juego colocó al personaje en `32075, 32246, 7` y el guion confirmó la entrada a la villa.

La primera corrida cruzó sin enviar ready. No verificó cambiar de atuendo ni comer el pescado. Las respuestas del NPC, recompensas, equipo, consumo de objetos, botín y posiciones se registraron en el log Astra. La ejecución también mostró el mensaje ocasional `There is not enough room.` durante el combate, pero el scout siguió, obtuvo carne y completó la misión. No se registró como bloqueo.

## Ajustes del tester durante la comprobación

Los tres primeros intentos no se contabilizan como fallos de la misión:

1. `Rook Tutorial Scout` tenía progreso anterior. Santiago le pidió regresar de su casa, por lo que ese personaje no servía para una campaña nueva.
2. El primer plan completo eligió un tile que Astra no pudo cruzar (`32034, 32275, 6`). El generador ahora evita ese tile al entrar y regresar de la casa, trazando el rodeo por el este.
3. La siguiente pasada reveló que faltaba usar la escalera de `32038, 32273, 8` a `32038, 32274, 7` al regresar del sótano. Se añadió esta transición al runner; el siguiente personaje limpio completó todo.

Clasificación: **desajustes del fixture/planificador del tester**, reparados en el bot. No se cambió el OTBM ni se atribuyó el bloqueo al servidor.

## Código de QA

- `services/lab/santiago-runner.ps1`: nuevo modo `-FullTutorialToBridge`; genera el plan completo contra el OTBM de esta instancia, conserva el guard de RAM y exige inicio limpio en `31976, 32277, 7`.
- `bot/rookgaard_bridge_route.py`: genera los 17 tramos del itinerario; el OTBM produjo 254 transiciones de movimiento para esas rutas. Los cambios de piso se confirman en vivo por Astra; el cálculo estático por sí solo no se marca como completado.
- `services/lab/AstraQaRamGuard.cs`: monitor en proceso, cada 750 ms; registra memoria libre y cierra solamente el ejecutable Astra cuya ruta absoluta corresponde al cliente QA si baja de 500 MiB.

### Comando reproducible

```powershell
.\services\lab\santiago-runner.ps1 `
  -RunPilot -VisibleClient -FreshCampaign -FullTutorialToBridge `
  -FromPosition '31976,32277,7' -LightProfile -LabLowRam500 `
  -NewScout
```

Usar solamente un personaje nuevo de la base QA local. El runner no reinicia ni borra personajes.

### Evidencia local de esta corrida

- Reporte JSON y log: `runtime-local\santiago-runner-860\4b6c1b38198944bca878a2071e38d574\reports\a2c77d8eb6fb4900b30db92771f3ca8a.json` y `.log`.
- Muestras del guard: `runtime-local\santiago-runner-860\4b6c1b38198944bca878a2071e38d574\ram-samples.csv`.
- Estos archivos de ejecución quedan en `runtime-local` y no se versionan; el resumen, el comando, las huellas y el resultado sí quedan en este documento.

## Alcance histórico consultado

La noticia oficial de Tibia del 13 de junio de 2008 describe a Santiago primero, luego la tarea de leña y pala de Zirella y finalmente el atuendo y comercio enseñados por Carlos. Esa cronología precede a Tibia 8.60 y coincide con este flujo. La guía de *The Beginning* registra las tres patas de cucaracha, el pago de experiencia de Santiago, la rama y pala de Zirella, y la venta de comida a Carlos antes del puente. También se consultó un tutorial de tres partes publicado en 2009 dedicado a las secciones de Santiago, Zirella y Carlos; solo se pudo comprobar el índice de los vídeos. La validación se basa en el anuncio y el registro de Astra.

- [Anuncio oficial de Tibia: Tutoriales (13-06-2008)](https://www.tibia.com/news/?id=767&subtopic=newsarchive)
- [The Beginning — TibiaGG Wiki](https://tibia.gg/en/wiki/the-beginning)
- [Tutorial completo de Tibia (2009, secciones Santiago, Zirella y Carlos)](https://tibiafacil.wordpress.com/2009/04/18/tutorial-completo-comecando-a-jogar-tibia/)
