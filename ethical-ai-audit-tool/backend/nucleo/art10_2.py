"""Las ocho prácticas de gobernanza y gestión de datos del Reglamento (UE) 2024/1689, art. 10(2), letras a) a h), con la cita TEXTUAL (comprobada contra el texto en
`datos/normas/normativas/texto_limpio/ReglamentoIAUE.md` por una prueba). El artículo exige estas prácticas a los proveedores de sistemas de IA de alto riesgo; aquí se usan como
criterio de qué evidencia hay en una auditoría de datos, no como prueba de cumplimiento."""
from __future__ import annotations

ART_10_2: dict[str, dict[str, str]] = {
    "a": {"practice": "decisiones de diseño", "quote": "las decisiones pertinentes relativas al diseño"},
    "b": {"practice": "recogida, origen y finalidad original", "quote": "los procesos de recogida de datos y el origen de los datos y, en el caso de los datos personales, la finalidad original de la recogida de datos"},
    "c": {"practice": "preparación de los datos", "quote": "las operaciones de tratamiento oportunas para la preparación de los datos, como la anotación, el etiquetado, la depuración, la actualización, el enriquecimiento y la agregación"},
    "d": {"practice": "supuestos sobre lo que miden los datos", "quote": "la formulación de supuestos, en particular en lo que respecta a la información que se supone que miden y representan los datos"},
    "e": {"practice": "disponibilidad, cantidad y adecuación", "quote": "una evaluación de la disponibilidad, la cantidad y la adecuación de los conjuntos de datos necesarios"},
    "f": {"practice": "examen de posibles sesgos", "quote": "el examen atendiendo a posibles sesgos que puedan afectar a la salud y la seguridad de las personas, afectar negativamente a los derechos fundamentales o dar lugar a algún tipo de discriminación prohibida por el Derecho de la Unión, especialmente cuando las salidas de datos influyan en las informaciones de entrada de futuras operaciones"},
    "g": {"practice": "medidas contra los sesgos", "quote": "medidas adecuadas para detectar, prevenir y mitigar posibles sesgos detectados con arreglo a la letra f)"},
    "h": {"practice": "lagunas o deficiencias en los datos", "quote": "la detección de lagunas o deficiencias pertinentes en los datos que impidan el cumplimiento del presente Reglamento, y la forma de subsanarlas"},
}
