# Escena local del mismo TestQA

- En el cliente funcional, agregar `mods/astra_lab_scene` desde `client/bridge/astra_lab_scene`. Generar `lab_port.lua` con `ASTRA_LAB_SCENE_PORT` igual a `services.astra_scene` en `ports.json`. No reemplazar el puente de posición ni Sentinel.
- Desde el repositorio: `python -B -m bot.astra_scene`. Solo escucha en 127.0.0.1:8093. El panel se abre en http://127.0.0.1:5173 con el host numérico exacto. El puerto del visor se lee desde ports.json.
- Cerrar y abrir Global 8.60 - Astra, elegir Laboratorio 8.60 y entrar manualmente como TestQA. React no inicia otro cliente. La prueba pasa si la escena cambia al caminar y desaparece al salir.
- El módulo toma solo el framebuffer del mapa como máximo unas 3 veces por segundo (omite la captura si sigue procesando la anterior) durante esa sesión, usa un único PNG temporal en la carpeta de datos del cliente y lo borra después de leerlo. Un cierre abrupto puede dejar ese archivo; el siguiente inicio de captura lo reemplaza. El relay guarda únicamente el último fotograma en memoria y no sirve imágenes con más de 6 s. Sin audio, grabación, acceso remoto ni control del personaje.
- El visor representa la sesión actual, sea manual o controlada por el bot cuando esa integración exista. El bot simulado no mueve a TestQA.

