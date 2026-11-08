# Concordancia con herramientas de otros auditores — informe (2026-11-08)

**Criterios:** `criterios.md`, fijados y guardados en git antes de ejecutar (commit `b1b04ee`), con una enmienda registrada. **Código:** `utilidades/concordancia/preparar.py` (entorno del proyecto), `referencia.py` (entorno aparte con las herramientas de referencia) y `comparar.py`. **Resultados:** `herramienta.json`, `referencia.json` y `resultados.json`. **Prueba automática:** `pruebas/validacion/test_concordancia_referencias.py`.

## Resultado

| Tipo de escenario | Escenarios que concuerdan | Valores comparados | Referencias |
|---|---|---|---|
| Disparidad de tasas | 21 de 21 | 440 | AIF360 0.6.1 (IBM) y Aequitas 1.1.0 (U. de Chicago) |
| Disparidad de errores | 11 de 11 | 434 | AIF360 y Aequitas |
| Privacidad (k, ℓ, ℓ por entropía, clases) | 10 de 10 | 40 | pyCANON 1.3.6 (IFCA-CSIC) |
| **Total** | **42 de 42** | **914** | |

En los 42 escenarios, que abarcan 13 conjuntos de datos, la herramienta y las tres referencias dan los mismos tamaños de grupo y los mismos conteos. Las tasas, TPR y FPR difieren en menos de 10⁻⁹, y la razón y la diferencia entre la tasa más baja y la más alta solo difieren por el redondeo a cuatro decimales. La k, la ℓ y el número de clases de equivalencia son idénticos.

## Comprobación de que la comparación no es vacía
Se alteraron a propósito, en una copia, cuatro valores de la herramienta: una tasa en una millonésima, una razón en 0,0002, un conteo de falsos positivos en una unidad y una k en una unidad. El comparador marcó los cuatro escenarios afectados y solo esos. La prueba automática repite esta comprobación.

## Qué sostiene esto y qué no
- **Sostiene** que los números de los verificadores de disparidad de tasas, disparidad de errores, reidentificación y diversidad-ℓ no son un artefacto de su implementación ni de Fairlearn. Tres herramientas de otros equipos, que no comparten código con la herramienta, calculan lo mismo sobre los mismos archivos. AIF360 se ejecutó sin Fairlearn instalado.
- **No sostiene** que las métricas elegidas sean las adecuadas para cada caso, ni el veredicto, ni los umbrales. Tampoco valida la Capa 1 ni el dictamen. Las referencias no hacen pruebas de significación, así que los valores *p* no se contrastaron aquí.
- **Límite de los escenarios de privacidad.** Con los cuasi-identificadores elegidos, casi todos los conjuntos tienen k = 1 y ℓ = 1, porque hay personas solas en su grupo. La concordancia en k = 2 (Law school) y k = 3 (OULAD) y en el número de clases de equivalencia, de 46 a 19 781, es la parte más informativa. Las k altas, propias de datos ya anonimizados, se probaron en el estudio de simulación (`evaluacion/simulacion/`).
- **Las predicciones de los escenarios de errores** salen de una regresión logística hecha solo para tener decisiones sobre las que medir errores. El modelo no se evalúa.

## Enmienda
Law school no tiene columna de edad. El escenario de privacidad se cambió a `male`, `race`, `fam_inc` y `tier` antes de ver cualquier comparación (criterios.md, enmienda 1).

## Cómo repetirlo
```
python utilidades/concordancia/preparar.py
python3 -m venv ~/.cache/tesis_concordancia && ~/.cache/tesis_concordancia/bin/pip install -r evaluacion/concordancia/requisitos_referencia.txt
~/.cache/tesis_concordancia/bin/python -I utilidades/concordancia/referencia.py evaluacion/concordancia
python utilidades/concordancia/comparar.py
```
Los conjuntos de Le Quy et al. se descargan de `github.com/tailequy/fairness_dataset` (carpeta `experiments/data`) a `evaluacion/fuentes/lequy/`.
