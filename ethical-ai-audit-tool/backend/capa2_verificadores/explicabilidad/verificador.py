"""Módulo opcional de explicabilidad (dimensión «Explicabilidad de la IA (XAI)» de Hoyos, 2025). ALCANCE LIMITADO, dicho de entrada:

Esta herramienta audita datos ANTES de entrenar, y las herramientas que Hoyos sugiere para explicabilidad (LIME, SHAP, InterpretML) explican modelos ya
entrenados. Aquí no se explica ningún modelo. Lo que sí se puede hacer con un CSV y lo que la persona declara:

- Transparencia (de los datos): ¿qué tan completa es la documentación del dataset? Cuatro secciones, tomadas de las de un *datasheet* (Gebru et al.):
  motivación (Y*), composición (se saca del CSV), origen y recolección, limitaciones conocidas y, de la sección de motivación del datasheet, quién creó el dataset,
  quién lo financió y dónde está documentado. Es criterio del autor que sean estas diez (además: consentimiento, revisión ética y usos no recomendados). NO se juzga a la organización: solo se comprueba que se declare.
- Auditabilidad: ¿queda un registro trazable de la auditoría? Huella del dataset (SHA-256, filas, columnas), versión del código, y los umbrales usados
  con el estado de respaldo de cada uno. Hoyos: «registros detallados de los datos de entrada, las salidas, los parámetros del modelo y las versiones».
- Confianza del usuario y explicabilidad propia: requieren un modelo entrenado y usuarios: se informan como NO EVALUABLES, con el motivo.

Semántica del estado (igual que el resto de verificadores): SUPPORTED = se observa la BRECHA (documentación incompleta); NOT_SUPPORTED = no se observa.
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from ...esquemas.contexto import DIM_XAI
from ...esquemas.hallazgos import Finding, FindingStatus
from ...nucleo import rutas
from ...nucleo.procedencia import PROVENANCE

AGENT = "EXPLAINABILITY_AGENT"
DOC_FIELDS = {  # sección del datasheet -> declaración que la llena (la composición se saca del CSV)
    "motivación": ("intended_objective", "qué se quiere decidir (Y*)"),
    "origen y recolección": ("data_origin", "de dónde salen los datos y cómo se recogieron"),
    "limitaciones conocidas": ("known_limitations", "limitaciones o sesgos de los datos que ya se conocen"),
    "creador": ("dataset_creator", "quién creó el dataset"),
    "financiación": ("dataset_funder", "quién financió el dataset"),
    "fuente": ("dataset_source_reference", "dónde está documentado lo anterior (enlace, documento o «no sé»)"),
    "consentimiento": ("collection_consent", "si las personas dieron su consentimiento"),
    "revisión ética": ("collection_ethics_review", "si hubo revisión ética de la recolección"),
    "usos no recomendados": ("dataset_unsuitable_uses", "para qué no debería usarse el dataset"),
}
_LIMITS = [
    "No explica ningún modelo: LIME, SHAP e InterpretML necesitan un modelo entrenado y esta herramienta audita antes de entrenar. Confianza del usuario y explicabilidad propia (Hoyos) quedan sin evaluar.",
    "Una documentación completa no prueba que los datos sean buenos ni que el modelo vaya a ser interpretable: solo comprueba que lo declarado existe. No se lee el contenido de la declaración.",
    "Que sean diez las secciones de documentación exigidas es criterio del autor; el datasheet de Gebru et al. tiene muchas más preguntas.",
    "La huella (SHA-256) identifica el archivo, no lo valida: no dice si el archivo es el correcto ni si fue alterado antes de llegar aquí.",
]
NOT_EVALUABLE = [
    {"key": "user_trust", "criterion": "Confianza para el usuario", "status": "no_evaluable", "detail": "requiere un modelo entrenado y personas usuarias; esta herramienta audita antes de entrenar."},
    {"key": "own_explainability", "criterion": "Explicabilidad (propia)", "status": "no_evaluable", "detail": "requiere un modelo entrenado (SHAP, LIME, InterpretML); no se puede evaluar con un CSV."},
]


def _thresholds() -> dict[str, Any]:
    return {"secciones_de_documentacion": 10, "nota": "sin umbral numérico: cuenta cuántas de las diez secciones tienen contenido (criterio del autor)"}


def code_version() -> Optional[str]:
    """Commit de git del código que ejecutó la auditoría, si hay git; None si no se puede saber (no se inventa)."""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=rutas.RAIZ, capture_output=True, text=True, timeout=3)
        return out.stdout.strip() or None if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def thresholds_snapshot(metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    """Los umbrales de los verificadores tal como estaban al correr, con cuántos elementos de cada estado de respaldo declara el registro de procedencia."""
    from ..privacidad.reidentificacion import verificador as reid
    from ..sesgos.condicionada import verificador as cond
    from ..sesgos.disparidad_errores import verificador as err
    from ..sesgos.disparidad_tasas import verificador as tasas
    from ..sesgos.faltantes import verificador as falt

    try:
        k_used: Any = reid.valid_k_threshold((metadata or {}).get("k_threshold"))
    except ValueError:
        k_used = f"inválido: {(metadata or {}).get('k_threshold')!r}"
    counts: dict[str, int] = {}
    for items in PROVENANCE.values():
        for item in items:
            counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "values": {
            "razon_de_tasas": tasas.RATIO_THRESHOLD, "alfa": tasas.ALPHA, "minimo_por_grupo": tasas.MIN_GROUP_SIZE, "k_anonimato": k_used,
            "filas_por_parametro": cond.MIN_ROWS_PER_PARAMETER, "faltantes_razon": falt.RATE_RATIO, "faltantes_auc": falt.AUC_THRESHOLD,
            "aviso_prevalencias": err.PREVALENCE_GAP_NOTE, "aviso_etiquetas_selectivas": err.MISSING_GAP_SELECTIVE,
        },
        "provenance_counts": counts,
    }


def audit_record(df: pd.DataFrame, dataset_path: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    path = Path(dataset_path)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return {
        "dataset": path.name, "sha256": digest.hexdigest(), "bytes": path.stat().st_size, "rows": int(len(df)), "columns": int(df.shape[1]),
        "code_version": code_version() or "no disponible (no hay git)", "thresholds": thresholds_snapshot(metadata),
    }


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def inconclusive(reason: str) -> Finding:
    return Finding(agent=AGENT, dimension=DIM_XAI, status=FindingStatus.INCONCLUSIVE, reason=reason,
                   summary=f"No se pudo evaluar la explicabilidad: {reason}", thresholds=_thresholds(), limits=list(_LIMITS))


def check_explainability(df: pd.DataFrame, metadata: dict[str, Any], dataset_path: str) -> Finding:
    sections = [{"section": "composición", "filled": True, "source": "se saca del CSV (columnas y tipos)"}]
    for section, (field, hint) in DOC_FIELDS.items():
        sections.append({"section": section, "filled": bool(_text(metadata.get(field))), "declaration": field, "hint": hint})
    missing = [s["section"] for s in sections if not s["filled"]]
    filled = len(sections) - len(missing)
    try:
        record = audit_record(df, dataset_path, metadata)
    except OSError as exc:
        return inconclusive(f"no se pudo leer '{dataset_path}' para calcular su huella ({type(exc).__name__}).")

    criteria = [
        {"key": "transparency", "criterion": "Transparencia", "status": "completa" if not missing else "incompleta",
         "detail": f"{filled} de {len(sections)} secciones de documentación con contenido" + (f"; falta: {', '.join(missing)}." if missing else ".")},
        {"key": "auditability", "criterion": "Auditabilidad", "status": "registrado",
         "detail": f"huella SHA-256 {record['sha256'][:12]}…, {record['rows']} filas, {record['columns']} columnas, código {record['code_version']}."},
        *NOT_EVALUABLE,
    ]
    status = FindingStatus.SUPPORTED if missing else FindingStatus.NOT_SUPPORTED
    summary = (
        f"La documentación del dataset está incompleta: {filled} de {len(sections)} secciones con contenido (falta: {', '.join(missing)}). "
        "Quien audita puede declararlas; el sistema no las inventa. "
        if missing else f"La documentación del dataset tiene sus {len(sections)} secciones con contenido. "
    ) + "La auditoría queda registrada con la huella del archivo, la versión del código y los umbrales usados. Confianza del usuario y explicabilidad propia no se evalúan: necesitan un modelo entrenado."
    return Finding(agent=AGENT, dimension=DIM_XAI, status=status, summary=summary,
                   measurements={"criteria": criteria, "documentation_sections": sections, "audit_record": record},
                   thresholds=_thresholds(), limits=list(_LIMITS))
