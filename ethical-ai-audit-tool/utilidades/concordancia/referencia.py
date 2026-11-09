"""Concordancia con herramientas de otros auditores, paso 2 de 3 (entorno de referencia, NO el del proyecto).

Lee los mismos CSV que preparó `preparar.py` y calcula las mismas cantidades con AIF360 (IBM), Aequitas (U. de Chicago) y
pyCANON (IFCA-CSIC). No importa nada del proyecto: solo lee `herramienta.json` para saber qué columnas y valores declaró quien audita.

Entorno:  python3 -m venv ~/.cache/tesis_concordancia && ~/.cache/tesis_concordancia/bin/pip install -r evaluacion/concordancia/requisitos_referencia.txt
Uso:      ~/.cache/tesis_concordancia/bin/python -I utilidades/concordancia/referencia.py <carpeta evaluacion/concordancia>
"""
from __future__ import annotations

import json
import logging
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

import aequitas  # noqa: E402
import aif360  # noqa: E402
import pandas as pd  # noqa: E402
import pycanon  # noqa: E402
from aequitas.group import Group  # noqa: E402
from aif360.datasets import BinaryLabelDataset  # noqa: E402
from aif360.metrics import BinaryLabelDatasetMetric, ClassificationMetric  # noqa: E402
from pycanon import anonymity  # noqa: E402
from pycanon.anonymity.utils.aux_anonymity import get_equiv_class  # noqa: E402

OUT = Path(sys.argv[1])
DATOS = OUT / "datos"


def grupos_de(serie: pd.Series) -> pd.Series:
    return serie.map(lambda v: str(v).strip())


def aif_por_grupo(df: pd.DataFrame, y: str, pred: str | None, grupos: pd.Series) -> dict:
    """AIF360: para cada grupo, ese grupo como «no privilegiado» y el resto como «privilegiado»."""
    codigos = {g: i for i, g in enumerate(sorted(grupos.unique()))}
    base = pd.DataFrame({"y": df[y].astype(int).to_numpy(), "g": grupos.map(codigos).to_numpy()})
    ds = BinaryLabelDataset(df=base, label_names=["y"], protected_attribute_names=["g"], favorable_label=1, unfavorable_label=0)
    if pred is not None:
        dp = ds.copy()
        dp.labels = df[pred].astype(int).to_numpy().reshape(-1, 1)
    out = {}
    for g, c in codigos.items():
        un, pr = [{"g": c}], [{"g": o} for o in codigos.values() if o != c] or [{"g": c}]
        if pred is None:
            m = BinaryLabelDatasetMetric(ds, unprivileged_groups=un, privileged_groups=pr)
            out[g] = {"n": int(m.num_instances(privileged=False)), "favorable": int(m.num_positives(privileged=False)), "rate": float(m.base_rate(privileged=False))}
        else:
            m = ClassificationMetric(ds, dp, unprivileged_groups=un, privileged_groups=pr)
            out[g] = {"n": int(m.num_instances(privileged=False)), "real_positives": int(m.num_positives(privileged=False)),
                      "real_negatives": int(m.num_negatives(privileged=False)), "true_positives": int(m.num_true_positives(privileged=False)),
                      "false_positives": int(m.num_false_positives(privileged=False)), "tpr": float(m.true_positive_rate(privileged=False)),
                      "fpr": float(m.false_positive_rate(privileged=False))}
    return out


def aeq_por_grupo(score, label, grupos: pd.Series) -> dict:
    df = pd.DataFrame({"score": score.astype(int).to_numpy(), "label_value": label.astype(int).to_numpy(), "atributo": grupos.to_numpy()})
    x, _ = Group().get_crosstabs(df, attr_cols=["atributo"])
    return {str(r.attribute_value): {"n": int(r.group_size), "favorable": int(r.pp), "rate": float(r.pprev), "real_positives": int(r.group_label_pos),
                                     "real_negatives": int(r.group_label_neg), "true_positives": int(r.tp), "false_positives": int(r.fp),
                                     "tpr": float(r.tpr), "fpr": float(r.fpr)} for r in x.itertuples()}


def main():
    h = json.loads((OUT / "herramienta.json").read_text(encoding="utf-8"))
    res = {"versiones": {"aif360": aif360.__version__, "aequitas": getattr(aequitas, "__version__", "1.1.0"), "pycanon": pycanon.__version__},
           "tasas": {}, "errores": {}, "privacidad": {}}
    for sid, e in h["tasas"].items():
        df = pd.read_csv(DATOS / e["archivo"]).dropna(subset=[e["resultado"], e["atributo"]]).reset_index(drop=True)
        grupos = grupos_de(df[e["atributo"]])
        fav = (df[e["resultado"]].astype(str).str.strip() == str(e["favorable"])).astype(int)
        df = df.assign(_y=fav)
        res["tasas"][sid] = {"aif360": aif_por_grupo(df, "_y", None, grupos), "aequitas": aeq_por_grupo(fav, fav, grupos)}
        print("tasas", sid, flush=True)
    for sid, e in h["errores"].items():
        df = pd.read_csv(DATOS / e["archivo"]).dropna(subset=[e["decision"], e["real"], e["atributo"]]).reset_index(drop=True)
        grupos = grupos_de(df[e["atributo"]])
        d = (df[e["decision"]].astype(str).str.strip() == str(e["favorable"])).astype(int)
        t = (df[e["real"]].astype(str).str.strip() == str(e["positivo"])).astype(int)
        df = df.assign(_d=d, _t=t)
        res["errores"][sid] = {"aif360": aif_por_grupo(df, "_t", "_d", grupos), "aequitas": aeq_por_grupo(d, t, grupos)}
        print("errores", sid, flush=True)
    for sid, e in h["privacidad"].items():
        df = pd.read_csv(DATOS / e["archivo"], dtype=str, keep_default_na=False)
        qi, sa = e["qi"], [e["sensible"]]
        res["privacidad"][sid] = {"pycanon": {"k": int(anonymity.k_anonymity(df, qi)), "clases": len(get_equiv_class(df, qi)),
                                              "l": int(anonymity.l_diversity(df, qi, sa)), "l_entropia": int(anonymity.entropy_l_diversity(df, qi, sa))}}
        print("privacidad", sid, res["privacidad"][sid], flush=True)
    (OUT / "referencia.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
