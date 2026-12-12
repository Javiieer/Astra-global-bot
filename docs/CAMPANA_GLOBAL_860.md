# Del primer encargo al continente (8.60)

Campaña del scout. Este plan no modifica el catálogo activo ni arranca misiones por sí solo.

1. **Prólogo: llegar a Rookgaard.** Leer el spawn real de un personaje limpio. Si está en el tutorial, seguir a Santiago; si ya está en el templo, anotarlo como variante del lab. No inventar una llegada por barco. El barco que sí espera esta campaña es el de Captain Kurt desde Island of Destiny.
2. **Ganarse el equipo.** Santiago → Zirella (leña) → Carlos (comida y comercio) → puente y templo. Registrar diálogo, inventario y diario en cada paso. Tocamos el cofre solo con un personaje limpio. La prueba visible de Zirella confirmó la ruta, no su misión.
3. **Graduarse de Rookgaard.** Priorizar misiones cortas útiles para el equipo (Combat Knife, Doublet y Short Sword son candidatas); incorporar Pick, Iglues y Katana solo si la versión, el lab y la seguridad del personaje lo permiten. Complementar con caza; al llegar a nivel 8, dejar de ganar XP deliberadamente y probar al Oráculo. El Lua local admite niveles 8–9, sin vocación y con residencia en Rookgaard. No son requisitos para completar todas las misiones opcionales.
4. **Cruzar al continente.** Oráculo → Island of Destiny → entrenamiento/vocación → barco de Captain Kurt. Confirmar ciudad natal, posición y vocación tras reconectar. Si la ruta del lab difiere, anotarlo como discrepancia, no marcar por supuesto.
5. **Elegir ciudad.** Comparar destinos ofrecidos, trayecto seguro entre templo, depósito, tienda y zona de iniciación, coste y primera misión verificada. Thais (Battle Axe) y Carlin (Fanfare) son candidatas iniciales; en Venore primero comprobar abastecimiento y rutas seguras. El lab también ofrece Ab'Dendriel. No fijar una ciudad en el código. Reutilizar la misma ficha de ciudad para el resto del mapa.

**Evidencia:** anotar revisión del mapa, posición, antes/después de diario, inventario/XP, daño, duración y motivo de la decisión. La campaña permanece apagada hasta integrarla al runner. La prueba de valor es una corrida de personaje limpio, continua desde el tutorial hasta nivel 8; después, transferencia y primera ciudad. El scout recuperado no sustituye esa prueba.

**Fuentes:** [CipSoft: tutorial y Oráculo](https://www.tibia.com/news/?id=767&subtopic=newsarchive) y [lanzamiento de Island of Destiny](https://www.tibia.com/news/?id=785&subtopic=newsarchive). La [línea nueva de Rookgaard de 9.1](https://www.tibia.com/news/?id=1756&subtopic=newsarchive) queda fuera. TibiaWiki MCP sirve para proponer y contrastar candidatos, no para certificarlos en 8.60. Contrastar cada etapa con Lua, OTBM y evidencia en Astra.

**Evidencia de navegación:** corrida 837d36764440456f96d129793e8792ac, 27 pasos de ida y 27 de regreso. Scout encontró a Zirella en el piso 7 y volvió junto a Santiago con 150 HP, diario 2 y cofre sin abrir. No inició la misión de Zirella.

## Primer punto guardado con personaje limpio

- Rook Campaign Scout: inicio QA en playa PreRook, nivel 1, XP 0 y sin equipo. El Rook Tutorial Scout anterior no se modifico.
- Las corridas ff9487fc9bd84a0182b12742bb9c6c1a y d5e1ce16f3ed4e3b989ff45e87c13770 detectaron casillas bloqueadas en vivo. La corrida ee5ce0f2754945c0adce0cd2a789d07d verifico el primer cofre, con una sola bolsa y un solo abrigo, antes de un tercer bloqueo de regreso.
- Corrida 0c88b308e96b429ca367d9d6992c50cf: regreso por otro camino, Santiago reconocio el abrigo equipado y el scout recibio y equipo el arma. PASS de ese tramo; se confirmo en lectura de MariaDB la posicion (32034,32273,6), nivel 1, XP 0, salud 150, un abrigo y un arma.
- Reanudar desde este punto para entrar a la cueva y conseguir tres patas; no repetir el cofre. No se probo todavia nivel 8, Oraculo, Island of Destiny ni llegada a Main. El lab usa experiencia x1 y no se cambio.

## Puente del tutorial a la villa: verificado en Astra

- El mismo personaje limpio, Rook Campaign Scout, retomo con abrigo y club. Reclamo la antorcha una vez, consiguio tres patas y Santiago le pago 100 XP. Corrida 7d784ee388d94b8d89bb901ac430ac4e: entrego la lena de Zirella; la ruta se detuvo al intentar pisar la casilla del carro.
- Corrida aa7fffb38b854fd285934c528c7e9db6: retomo despues de la entrega, rodeo el carro, confirmo los 50 XP de Zirella, obtuvo pala y cuerda, vendio un jamon por 2 monedas a Carlos y cruzo a pie el puente. PASS en (32075,32246,7), 135 HP. No hubo teletransporte administrativo.
- Resultado del arco del tutorial, no del salto a Main. Siguiente etapa: templo de Rookgaard y progresion hasta nivel 8, conservando el personaje y su progreso.

## Villa de Rookgaard: progresion por evidencia

- Punto base: templo (32097,32220,7), cerca de Cipfried. Su Lua local cura hasta 65 HP si se llega por debajo de ese umbral; no asumir que restaura toda la salud. El piloto usa un limite conservador de 100 HP y no depende del curandero para sostener la caza.
- Primer circuito: puente -> templo -> un respawn de ratas alcanzable -> templo. Antes de escalar, medir XP real, HP, desplazamiento y si el camino de regreso funciona. Las coordenadas de spawn son candidatas del XML; la presencia y el combate se confirman en Astra.
- Para subir hacia nivel 8 a x1, usar ratas para calibrar, no repetirlas a ciegas hasta el final. Comparar circuitos por XP por minuto, dano y salida segura. Probar cofres de equipo como casos separados, con requisitos historicos de 8.60 y Lua/OTBM local antes de activarlos.
- Detener la caza al observar nivel 8. El Oraculo, Island of Destiny y el viaje a Main son una etapa distinta; no se dan por verificados con una prueba de XP.

- Evidencia de la villa: corrida 0db8141610ce4c769a03216ccf3f0abc, puente hasta templo y Cipfried confirmados. El respawn oriental (32117,32219,8) no produjo XP en el piloto; el scout termino la primera prueba junto a ese punto.
- Corrida 44ba876375c745de9f7b2cd4c16c2a3f: desde ese punto, busqueda acotada y regreso al templo verificado con 127 HP, sin XP de caza confirmada. No distinguir ausente vs fuera de vista sin evidencia.

- Respawn occidental: el compilador no encontro ida y vuelta por terreno validado para las dos alternativas cercanas. No se envio al scout a esos puntos ni se uso teletransporte. El siguiente candidato debe incluir el mecanismo real de salida (si es escalera de accion) o ser otra zona con regreso confirmado.

- Corrida e995cff1284d4cf9b860224b29597281: respawn alterno de rata (32114,32212,8), aproximacion (32114,32213,8). Rata observada en (32113,32214,8); XP observada 155 a 160 y regreso a templo (32097,32220,7) con 101 HP. PASS para una vuelta, no para farmeo sostenido. La ultima prueba anterior terminaba con 127 HP; esta ruta no se habilita para repetir cerca del limite de 100.
- Antes de repetir: medir dano en ida, combate y vuelta por separado y verificar abastecimiento/curacion. Comparar una alternativa con mejor XP por vuelta o menos dano, sin cambiar experiencia x1 ni regalar niveles. Mantener nivel 8 como puerta hacia el Oraculo.
