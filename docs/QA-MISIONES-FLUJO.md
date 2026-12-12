# QA de misiones · operación

El resultado de cada corrida de Santiago refresca data/qa-reports/QA-MISIONES-8.60.md.
Para regenerarlo sin jugar: python -B -m bot.quest_qa_report.

El Markdown es un parte de trabajo, no código ejecutable. En rojo se documenta únicamente una discrepancia validada. Si la prueba se corta, le falta evidencia o no hay referencia histórica confirmada, queda en gris. Los candidatos de 8.70 o posteriores no se activan; los de fecha desconocida se conservan por separado.

Para corregir una misión: usar el esperado, lo observado y la revisión del mapa; reproducir en el lab, preparar el cambio de Lua/C++ en el clon de trabajo, correr pruebas y volver a jugar el tramo. No aprobar ni subir cambios a producción desde el reporte. Solo el resultado de una nueva verificación válida pasa una misión a verde. Un piloto nunca equivale a misión completa.