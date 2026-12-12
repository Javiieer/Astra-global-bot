# Visor local de Astra en React

1. En la PC del laboratorio, abre el cliente funcional con TestQA según ASTRA_QA_BRIDGE.md y espera a que React indique Conectado.
2. En el panel local (http://127.0.0.1:5173), pulsa Compartir ventana de Astra, elige Ventana, selecciona AstraClient y confirma en el navegador.
3. Camina en Astra y observa la misma escena en React. Detén la vista antes de salir o cambiar de sesión.

Es una vista local de solo lectura a 12 fps objetivo (15 máximo), no una versión del cliente compilada para web. El navegador no comparte audio ni transmite fuera de la pestaña. Solo se aceptan pistas cuyo tipo sea ventana; otras se detienen. Se detiene al perder el pulso del laboratorio, al cancelar desde el navegador o al desmontar el visor. El panel no puede identificar el título del juego de forma confiable; la persona elige la ventana correcta. No se publica por Tailscale ni se añade control remoto.
