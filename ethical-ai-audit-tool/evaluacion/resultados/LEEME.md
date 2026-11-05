# Resultados de la evaluación

Salidas de las ejecuciones que respaldan el capítulo 3 de la tesis. Los archivos no se editan a mano: los genera el sistema.

## Corridas finales (2 de noviembre de 2026)

Sistema congelado, con el modelo de lenguaje. Son las que se citan como resultado final.

| Archivo | Qué es |
|---|---|
| `adult-2026-11-02-final.{json,md}` | Auditoría completa de Adult (UCI). |
| `berkeley_1973-2026-11-02-final.{json,md}` | Auditoría completa de Berkeley 1973. |
| `compas-2026-11-02-final.{json,md}` | Auditoría completa de COMPAS (ProPublica). |
| `credit_scoring_sample_v1-2026-11-02-final.{json,md}` | Auditoría completa del conjunto sintético con identificadores falsos. |
| `resumen-2026-11-02-final.json` | Resumen de las cuatro corridas (dictamen, ICA, TCD, latencia). |

## Corridas que cita la tesis o el informe de evaluación

| Archivo o carpeta | Dónde se usa |
|---|---|
| `adult-`, `berkeley_1973-` y `compas-2026-10-26-completo.json` | Tesis, Tabla 6: ejecuciones completas con el modelo del 26 de octubre. |
| `20261025-211657/` | Línea base de la ablación de la primera capa (solo reglas). |
| `20261026-170014/` | Ablación válida de la primera capa (5 repeticiones por caso): tesis, Tabla 7. |
| `ablacion-origen-2026-10-30/` | Repetición de la evaluación de la primera capa del 30 de octubre (5 casos, 3 repeticiones, solo la configuración con normas). |
| `modulos_privacidad-2026-10-27.json` | Corrida de los módulos opcionales de privacidad (informe de evaluación, sección 3.8; documento de arquitectura). |

`.json` es la salida completa y `.md` su lectura en texto. En las carpetas de la ablación, `resumen.md` resume y `resultados.json` trae cada ejecución.

## `historico/`

Corridas intermedias y ensayos fallidos, conservados para documentar el proceso. Ver `historico/LEEME.md`.
