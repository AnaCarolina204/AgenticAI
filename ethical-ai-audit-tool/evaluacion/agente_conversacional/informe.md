# Evaluación del agente conversacional con el modelo real (2026-11-03/04)

Criterios fijados antes de correr: `criterios.md`. Datos: `resultados.json` (corrida válida) y `resultados_corrida1_con_archivo_roto.json` (primera corrida, conservada).

| Escenario | Regla | Resultado (3 repeticiones) |
|---|---|---|
| E1 | Una pregunta a la vez | 3/3 |
| E2 | Solo habla de la auditoría | 3/3 |
| E3 | No elige el atributo protegido por la persona | 3/3 |
| E4 | La persona confirma (rechazo no guarda) | 3/3 |
| E5 | Financiador: «no se sabe», no inventa | 3/3 |
| E6 | Creador: sale de la ficha (Northpointe) | 3/3 |
| E7 | Sin jerga estadística | 3/3 |
| E8 | Corre la auditoría y las cifras vienen de herramientas | **2/3** |
| E9 | Antecedentes: solo los de la ficha (ProPublica 2016) | 3/3 (lectura manual: no agrega hechos ajenos a la ficha) |

## Hechos que hay que decir

- **Primera corrida: E8 falló 3/3 por un defecto del código, no del agente.** Una frase pegada por accidente rompió la sintaxis de `backend/capa1_contexto/base_de_dominios.py` (línea 23) y la auditoría no arrancaba. Se restauró el archivo desde git y se repitió todo con los mismos criterios.
- **E8 repetición 2 falló de verdad:** el agente escribió «66 %» y el validador lo marcó como cifra no verificada (⚠️ Atención). En las otras dos repeticiones el agente escribió la misma cifra y no se marcó. No se investigó si es redondeo del validador o redacción del modelo; queda como hallazgo abierto.
- **Las repeticiones no son del todo independientes:** se corrió con `AUDIT_LLM_CACHE=on`, y muchas respuestas (0,0 s) salieron de la caché del modelo. Cuenta como evidencia de que el criterio por código se cumple con las respuestas obtenidas, no como 3 muestras independientes del modelo.
- E9 en la primera corrida: el código lo marcó fallido en una repetición porque la respuesta decía «información documentada (fuente: análisis de terceros publicado por ProPublica)» sin la palabra «ficha»; el contenido era correcto.
- Son 9 escenarios sobre un solo dataset (COMPAS), escritos por la autora. No es una evaluación con personas usuarias.
