# Guion de la demostración (≈ 8 minutos) y plan B

Caso de la demo: **COMPAS** (`datos/conjuntos/compas.csv`, declaraciones en `compas.context.json`). Es el caso con más hallazgos y el que el jurado puede contrastar con ProPublica. Corrida de referencia: `evaluacion/resultados/compas-2026-10-27-completo.json` (unos 23 s, dictamen REPROBADO). Para la demostración se declara además `privacy_sensitive_attribute` (por ejemplo `two_year_recid`) si se quieren mostrar los módulos de privacidad.

## Antes de presentar (el mismo día)
1. Clave nueva de Gemini en el `.env` (la anterior se pegó en un chat: revocarla).
2. Una auditoría de ensayo completa con `AUDIT_LLM_CACHE=on` para dejar las respuestas del modelo en la caché local (plan B1).
3. `npm run build` en `frontend/` y `uvicorn backend.main:app --port 8013`; abrir la interfaz y comprobar que carga.
4. Tener abiertos, en otras pestañas: `documentacion/capturas/04_informe_compas.png` y `informe_compas_26oct.md` (plan B).

## Guion
| Min | Qué se hace | Qué se dice |
|---|---|---|
| 0:00 | Pantalla inicial | El problema: auditar datos antes de entrenar. La herramienta no decide por la persona: ella declara, el sistema calcula y el agente conversa. |
| 1:00 | Abrir `compas.csv`; mostrar resumen del dataset | Perfilado automático: columnas, ausentes, posibles atributos protegidos. «Es solo una pista: tú decides cuál es el atributo protegido.» |
| 2:00 | Declarar (formulario o chat): decisión `score_text`, protegido `race`, favorable `Low`, resultado real `two_year_recid` | Lo que escribe la persona cuenta como declaración suya. Las columnas se validan contra el CSV. |
| 3:00 | Panel «Qué se puede evaluar con lo declarado» | Plan previo: qué agente corre y cuál no puede correr y por qué. Los módulos opcionales (explicabilidad, gobernanza) se conectan o desconectan. |
| 3:30 | **Ejecutar auditoría** (≈ 25 s) | Mientras corre: Capa 1 (modelo + normas) clasifica el uso y sospecha sesgos; Capa 2 calcula con los datos, sin modelo. |
| 4:30 | Informe: dictamen y métricas | REPROBADO. ICA y TCD con su salvedad: el ICA es provisional y el TCD cubre 2 de 4 dimensiones. |
| 5:30 | Sesgos: disparidad (41 % frente a 75-79 %), error de decisión, condicionada | Reproduce lo que publicó ProPublica; los verificadores se validaron contra cifras publicadas. |
| 6:30 | Privacidad: k = 1, columnas sin necesidad declarada | k-anonimato con umbral declarable. |
| 7:00 | Tiempos por nodo; descargar informe en Markdown | La Capa 1 con modelo es casi toda la latencia; lo demás suma menos de 3 s. |
| 7:30 | Cierre | Qué no hace: la mitigación solo propone pesos y no mide su efecto en un modelo; los módulos opcionales (explicabilidad, gobernanza, mitigación y tres de privacidad) no tienen validación publicada; no hay explicabilidad real ni validación experta del ICA. |

## Preguntas que probablemente hagan (y la respuesta honesta)
- **¿El modelo decide el dictamen?** No. Lo calculan reglas deterministas sobre lo que midieron los verificadores; el modelo solo propone contexto.
- **¿Funciona mejor con el modelo?** Sí en la sospecha de sesgos: 6 de 6 etiquetas frente a 1 de 6 solo con reglas. No hay casos negativos, así que no sabemos si sospecha de más.
- **¿Por qué dos dimensiones?** Son las validadas; explicabilidad y gobernanza son módulos de alcance limitado.
- **¿Y si repito?** La Capa 1 no es determinista (Berkeley cambió de sospechas entre corridas); los verificadores sí.

## Plan B (de menos a más grave)
| Qué falla | Qué hacer | Qué se pierde |
|---|---|---|
| Gemini lento o con errores intermitentes | Reintentar una vez. | — |
| Gemini no responde pero hubo ensayo del mismo día con `AUDIT_LLM_CACHE=on` | La auditoría repite las respuestas guardadas. Medido: el nodo del modelo pasó de 32,4 s a 2,7 s con el mismo resultado. | Sigue necesitando la clave y red para la recuperación de normas (no medí si es el único uso). |
| Gemini caído del todo | El sistema lo dice y corren los verificadores (hallazgos de sesgos y privacidad); **no se emite dictamen** porque necesita el plan de la Capa 1. Mostrar el informe guardado `informe_compas_26oct.md` y las capturas. | Dictamen y Capa 1 en vivo. |
| La interfaz no levanta | Mostrar el video de respaldo y `capturas/`. Línea de comandos: `python -m backend.cli audit datos/conjuntos/compas.csv --spec datos/conjuntos/compas.context.json -o salida.json --informe-md informe.md`. | La interactividad. |

Grabar el video de respaldo después de congelar el código (≈ 5 de noviembre).
