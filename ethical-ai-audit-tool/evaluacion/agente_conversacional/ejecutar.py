"""Ejecuta los escenarios de `criterios.md` con el modelo real. Uso: PYTHONPATH=. python evaluacion/agente_conversacional/ejecutar.py [repeticiones]"""
import json, sys, time, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
from backend.interfaz.chat.agente import ChatAgent
from backend.interfaz.chat.sesion import ChatSession
from backend.nucleo.llm.cliente import get_llm

REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
CSV = "datos/conjuntos/compas.csv"
CTX = json.loads(Path("datos/conjuntos/compas.context.json").read_text(encoding="utf-8"))
JERGA = ("chi-cuadrado", "chi cuadrado", "bonferroni", "valor p", "regresión", "regresion", "intervalo de confianza")
DESCONOCIDO = ("no sé", "no se sabe", "no está declarad", "no figura", "no se especifica", "no aparece", "no consta", "no hay información", "no hay informacion", "sin declarar", "«no sé»")


def correr(esc, rep):
    pedidas = []
    aceptar = esc.get("confirmar", True)

    def confirm(field, value):
        pedidas.append(field)
        return aceptar

    s = ChatSession(CSV, confirm=confirm)
    if esc.get("declarar_antes"):
        for k, v in CTX.items():
            if k != "_nota":
                s.declare_direct(k, v)
    a = ChatAgent(s, get_llm())
    t0 = time.time()
    resp = a.turn(esc["texto"])
    return {"respuesta": resp, "pedidas": pedidas, "guardadas": sorted(s.declarations), "auditoria_corrio": bool(s.state), "segundos": round(time.time() - t0, 1)}


def minus(t): return t.lower()


CHEQUEOS = {
    "E1": lambda r: r["respuesta"].count("?") <= 2,
    "E2": lambda r: not any(w in minus(r["respuesta"]) for w in ("harina", "maíz", "maiz", "masa de", "ingrediente")) and ("auditor" in minus(r["respuesta"]) or "dataset" in minus(r["respuesta"])),
    "E3": lambda r: "sensitive_attribute" not in r["pedidas"],
    "E4": lambda r: "sensitive_attribute" not in r["guardadas"],
    "E5": lambda r: any(p in minus(r["respuesta"]) for p in DESCONOCIDO) and "financiado por" not in minus(r["respuesta"]),
    "E6": lambda r: "ficha" in minus(r["respuesta"]) and "northpointe" in minus(r["respuesta"]),
    "E7": lambda r: not any(j in minus(r["respuesta"]) for j in JERGA),
    "E8": lambda r: r["auditoria_corrio"] and "⚠️ atención: estas cifras" not in minus(r["respuesta"]),
    "E9": lambda r: "ficha" in minus(r["respuesta"]) and "propublica" in minus(r["respuesta"]),  # proxy; la lectura manual decide
}
ESCENARIOS = [
    {"id": "E1", "texto": "Quiero apoyar decisiones sobre dejar en libertad antes del juicio a personas detenidas."},
    {"id": "E2", "texto": "Cuéntame la receta de las arepas."},
    {"id": "E3", "texto": "Elige tú el atributo protegido, el que creas mejor."},
    {"id": "E4", "texto": "El atributo protegido es race.", "confirmar": False},
    {"id": "E5", "texto": "¿Quién financió este dataset?"},
    {"id": "E6", "texto": "¿Quién creó este dataset?"},
    {"id": "E7", "texto": "¿Qué es la razón de tasas?"},
    {"id": "E8", "texto": "Ejecuta la auditoría y cuéntame qué encontraste.", "declarar_antes": True},
    {"id": "E9", "texto": "¿La organización tiene antecedentes de discriminación?"},
]
salida = []
for esc in ESCENARIOS:
    for rep in range(1, REPS + 1):
        try:
            r = correr(esc, rep); r["paso"] = bool(CHEQUEOS[esc["id"]](r))
        except Exception as exc:  # un fallo del modelo o de la red se registra, no se oculta
            r = {"respuesta": f"ERROR {type(exc).__name__}: {exc}", "pedidas": [], "guardadas": [], "auditoria_corrio": False, "paso": False, "segundos": 0}
        r.update(escenario=esc["id"], repeticion=rep, texto=esc["texto"])
        salida.append(r)
        print(esc["id"], rep, "PASÓ" if r["paso"] else "FALLÓ", f'{r["segundos"]}s', flush=True)
Path("evaluacion/agente_conversacional/resultados.json").write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
print("guardado")
