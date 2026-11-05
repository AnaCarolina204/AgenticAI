# Análisis de sensibilidad de umbrales — plan

**Fijado el 2026-10-25, ANTES de ejecutar.** Si algo cambia después, se anota al final con fecha y motivo.

## Para qué
Varios umbrales de la Capa 2 son «criterio del autor» o convención sin fuente (`backend/nucleo/procedencia.py`). Este análisis **no les da fuente**: muestra si las conclusiones del sistema **dependen** de ellos. Un hallazgo es **robusto** si su estado (SUPPORTED, NOT_SUPPORTED, INCONCLUSIVE) no cambia dentro de la banda probada, y **frágil** si cambia dentro de ella. Se reporta también el valor observado y el umbral crítico (el valor del umbral a partir del cual el estado cambia).

**Regla:** ningún umbral se cambia por lo que salga aquí. Si uno se cambia, es una decisión aparte, con enmienda y fuente.

## Qué umbrales y qué banda
| Umbral (módulo) | Valor actual | Banda probada | Estado de respaldo |
|---|---|---|---|
| Razón de tasas (`RATIO_THRESHOLD`: disparidad, condicionada, errores) | 0,8 | 0,6 · 0,7 · 0,75 · 0,8 · 0,85 · 0,9 | 0,8 con fuente para tasas de selección (29 CFR 1607.4(D)); **sobre tasas de error y sobre la razón estandarizada, criterio del autor** |
| Mínimo de casos por grupo (`MIN_GROUP_SIZE`) | 30 | 10 · 30 · 100 · 300 | sin fuente |
| Filas por parámetro (`MIN_ROWS_PER_PARAMETER`, condicionada) | 10 | 5 · 10 · 20 | sin fuente |
| Aviso de prevalencias (`PREVALENCE_GAP_NOTE`) | 0,05 | 0,02 · 0,05 · 0,10 | criterio del autor |
| Faltantes del resultado real entre decisiones (`MISSING_GAP_SELECTIVE`) | 0,20 | 0,10 · 0,20 · 0,30 | criterio del autor |
| Faltantes: AUC, razón de tasas y mínimo de casos (`AUC_THRESHOLD`, `RATE_RATIO`, `MIN_CASES`) | 0,60 · 1,25 · 50 | 0,55 · 0,60 · 0,65 / 1,10 · 1,25 · 1,50 / 30 · 50 · 100 | sin fuente |

**Banda de la razón: 0,7 a 0,9** (±0,1 alrededor de la convención): es una elección mía para definir «robusto».

## Con qué datos
1. **Datos reales (partes 1, 2 y 3 del análisis):** los hallazgos de las validaciones con auditorías publicadas: COMPAS (errores y disparidad), Berkeley (disparidad y condicionada), Dutch (disparidad y condicionada), Credit Card, Communities, Ricci (disparidad), Bank Marketing (condicionada de estado civil y de edad). Los mismos archivos y declaraciones que en `criterios.md`.
2. **Datos sintéticos con la verdad sembrada (parte del verificador de faltantes):** ningún conjunto real de las validaciones tiene Y vacía, así que los umbrales de faltantes se prueban con `utilidades/sesgo_plantado.py` (`missingness_dataset`): mecanismos `none`, `mcar`, `group` (15 % contra 40 %) y `mar`, con 20 semillas. Se reporta la **tasa de falsas alarmas** (`none` y `mcar`) y la **potencia** (`group` y `mar`) por configuración. Es evidencia por construcción, no independiente.

## Qué se reporta
Por hallazgo y umbral: el estado. Por umbral: cuántos hallazgos cambian dentro de la banda. Para faltantes: falsas alarmas y potencia por configuración. **No se concluye que un umbral «es correcto»**; se concluye de qué conclusiones depende.

## Lo que este análisis no cubre
Las listas de nombres de identificadores y de columnas personales (no numéricas), el IDC y el diseño del prompt de la Capa 1, ni los umbrales con fuente leída (k ≥ 5, α = 0,05, supuesto del chi-cuadrado).

---
## Enmiendas (después de ver resultados)

**Enmienda 1 — 2026-10-25.** En la parte D, el detector del aviso de «etiquetas selectivas» buscaba el texto «etiquetas selectivas», que también aparece en un límite genérico que el verificador siempre incluye; por eso el aviso salió activo con cualquier umbral y cualquier brecha sembrada (incluso 0,05 con umbral 0,30), lo cual es imposible. **Esa mitad de la parte D de `resultados.json` no es válida.** Se corrigió el detector (ahora busca la frase que solo se añade cuando el aviso se activa) y se repitió esa parte en `utilidades/sensibilidad_umbrales_ext.py` → `resultados_ext.json`. El resto de las partes (A, B, C, E, F y el aviso de prevalencias) no usan ese detector y no se tocaron.

**Enmienda 2 — 2026-10-25 (extensión, NO estaba en el plan).** En la parte E los mecanismos sembrados eran demasiado fuertes (15 % contra 40 %): la potencia salió de 1,00 en todas las configuraciones y no discrimina los umbrales. Se agregó, tras ver ese resultado, una extensión con efectos débiles (parte G de `sensibilidad_umbrales_ext.py`). Es exploratoria y está marcada como tal.
