"""API de la interfaz web: sesiones, declaraciones directas, confirmación humana y auditoría (sin LLM)."""
import time

import pytest
from fastapi.testclient import TestClient

from backend.interfaz.api import app as api
from backend.interfaz.api.app import create_app
from utilidades.sesgo_plantado import disparity_dataset


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")  # vacío: python-dotenv no lo sobrescribe, y no se gasta cuota
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")
    datasets = tmp_path / "datasets"
    datasets.mkdir()
    disparity_dataset({"A": 500, "B": 500}, {"A": 0.6, "B": 0.3}, seed=1).to_csv(datasets / "caso.csv", index=False)
    monkeypatch.setattr(api, "DATASETS_DIR", datasets)
    monkeypatch.setattr(api, "UPLOADS_DIR", tmp_path / "subidas")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    return TestClient(create_app(llm_factory=lambda: None))


def _open(client):
    return client.post("/api/sessions", json={"name": "caso.csv"}).json()


FICHA_COMPLETA = {
    "origen": {k: "no sé" for k in ("proposito", "creador", "financiador", "fuente_documentacion", "como_se_recogio", "periodo", "consentimiento",
                                     "revision_etica", "usos_previos", "usos_no_recomendados", "limitaciones_conocidas")},
    "antecedentes": "no encontré", "limpieza": {"filas_eliminadas": False},
}


def _con_ficha(client, sid):
    ficha = {**FICHA_COMPLETA, "columnas": [{"nombre": c["name"], "descripcion": "columna de prueba"} for c in client.get(f"/api/sessions/{sid}/overview").json()["columns"]]}
    assert client.put(f"/api/sessions/{sid}/ficha", json=ficha).json()["reception"]["completa"]


def _wait_idle(client, session_id, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        snap = client.get(f"/api/sessions/{session_id}").json()
        if snap["status"] == "idle":
            return snap
        time.sleep(0.2)
    raise AssertionError("la sesión no volvió a 'idle'")


def test_lists_datasets_and_opens_a_session_with_a_deterministic_greeting(client):
    assert [d["name"] for d in client.get("/api/datasets").json()] == ["caso.csv"]
    session = _open(client)

    assert session["chat_enabled"] is False and session["overview"]["rows"] == 1000
    assert "1.000 filas" in session["messages"][0]["text"]


def test_unknown_dataset_and_unknown_session_are_404(client):
    assert client.post("/api/sessions", json={"name": "../../etc/passwd"}).status_code == 404
    assert client.get("/api/sessions/nope").status_code == 404


def test_chat_without_an_llm_explains_that_the_form_is_the_alternative(client):
    session = _open(client)
    response = client.post(f"/api/sessions/{session['id']}/messages", json={"text": "hola"})

    assert response.status_code == 503 and "formulario" in response.json()["detail"]


def test_direct_declarations_are_validated_against_the_data(client):
    sid = _open(client)["id"]

    bad = client.put(f"/api/sessions/{sid}/declarations", json={"field": "target_column", "value": "no_existe"})
    ok = client.put(f"/api/sessions/{sid}/declarations", json={"field": "target_column", "value": "resultado"})

    assert bad.status_code == 422 and "no existe" in bad.json()["detail"]
    assert ok.status_code == 200 and "target_column" not in ok.json()["missing_required"]


def test_audit_requires_the_minimum_declarations(client):
    sid = _open(client)["id"]

    assert client.post(f"/api/sessions/{sid}/audit").status_code == 422


def test_full_audit_returns_a_structured_report_with_provenance(client):
    sid = _open(client)["id"]
    for field, value in [("application_domain", "credit"), ("intended_objective", "Estimar la capacidad de pago."),
                         ("target_column", "resultado"), ("target_description", "Decisión histórica de aprobación (1=aprobado)."),
                         ("sensitive_attribute", "grupo"), ("favorable_outcome", "1")]:
        assert client.put(f"/api/sessions/{sid}/declarations", json={"field": field, "value": value}).status_code == 200

    assert client.post(f"/api/sessions/{sid}/audit").status_code == 422  # sin la ficha completa no se analiza el contexto
    _con_ficha(client, sid)
    assert client.post(f"/api/sessions/{sid}/audit").status_code == 202
    snap = _wait_idle(client, sid)

    assert snap["audit_error"] is None
    report = snap["report"]
    disparity = next(f for f in report["findings"] if f["agent"] == "DISPARITY_AGENT")
    assert disparity["status"] == "SUPPORTED"
    assert any(p["status"] == "convencion" for p in disparity["provenance"])
    assert report["context"]["available"] is True
    # sin modelo de lenguaje no hay plan de la Capa 1: el informe lo dice en lugar de inventar un dictamen
    assert report["governance"]["available"] is False and "plan de auditoría" in report["governance"]["reason"]


def test_upload_accepts_only_csv(client):
    assert client.post("/api/datasets/upload", files={"file": ("x.txt", b"a,b\n1,2\n")}).status_code == 400
    assert client.post("/api/datasets/upload", files={"file": ("nuevo.csv", b"a,b\n1,2\n")}).status_code == 200
    assert "nuevo.csv" in [d["name"] for d in client.get("/api/datasets").json()]


class _FakeLLM:
    """LLM simulado que pide registrar una declaración y luego responde."""
    def __init__(self):
        self.calls = 0

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        from langchain_core.messages import AIMessage

        self.calls += 1
        if self.calls == 1:
            return AIMessage(content="", tool_calls=[{"name": "propose_declaration", "id": "c1", "args": {"field": "target_column", "value": "resultado"}}])
        return AIMessage(content="Listo, quedó registrado.")


def test_the_agent_waits_for_the_human_confirmation(client, tmp_path, monkeypatch):
    app = create_app(llm_factory=_FakeLLM)
    c = TestClient(app)
    sid = c.post("/api/sessions", json={"name": "caso.csv"}).json()["id"]

    c.post(f"/api/sessions/{sid}/messages", json={"text": "la columna resultado es Y"})
    end = time.time() + 20
    while time.time() < end and c.get(f"/api/sessions/{sid}").json()["status"] != "awaiting_confirmation":
        time.sleep(0.1)
    waiting = c.get(f"/api/sessions/{sid}").json()
    assert waiting["status"] == "awaiting_confirmation" and waiting["pending"]["field"] == "target_column"
    assert "target_column" not in waiting["declarations"]

    c.post(f"/api/sessions/{sid}/confirm", json={"accept": True})
    done = _wait_idle(c, sid)

    assert done["declarations"]["target_column"] == "resultado"
    assert done["messages"][-1]["text"] == "Listo, quedó registrado."


def test_session_opens_with_a_descriptive_profile_of_the_dataset(client):
    session = _open(client)
    profile = session["profile"]

    assert profile["rows"] == 1000 and profile["note"].startswith("Descripción")
    assert any(c["name"] == "grupo" for c in profile["columns"])
    assert client.get(f"/api/sessions/{session['id']}/profile").json()["rows"] == 1000


def test_target_proposal_endpoint_works_without_a_model_and_validates_the_objective(client):
    sid = _open(client)["id"]

    ok = client.post(f"/api/sessions/{sid}/target-proposal", json={"objective": "Quiero saber si el grupo recibe resultado favorable"})
    short = client.post(f"/api/sessions/{sid}/target-proposal", json={"objective": "x"})

    assert ok.status_code == 200 and ok.json()["status"] == "sin_modelo" and any(c["column"] == "resultado" for c in ok.json()["candidates"])
    assert short.status_code == 422


def test_governance_block_carries_the_verdict_and_the_thesis_metrics(tmp_path):
    from backend.interfaz.chat.sesion import ChatSession

    csv = tmp_path / "d.csv"
    disparity_dataset({"A": 100, "B": 100}, {"A": 0.6, "B": 0.3}, seed=1).to_csv(csv, index=False)
    session = ChatSession(str(csv), confirm=lambda *_: True)
    metrics = {"indice_coincidencia_auditoria_ica": 100.0, "tasa_cobertura_dimensiones_tcd": 50.0, "latencia_total_segundos": 12.3,
               "dimensiones_evaluadas": ["Equidad", "Privacidad"], "dimensiones_fuera_de_alcance": ["Transparencia", "Responsabilidad"],
               "ica_validado_por_expertos": None, "nota_ica": "provisional"}
    session.state = {"context_analysis": {"layer1_plan": {"x": 1}}, "governance_report": {"estado_global": "REPROBADO", "resumen_ejecutivo": "Dictamen: REPROBADO.",
                     "metricas_tesis": metrics, "datasheet_markdown": "# Datasheet"}, "layer2_report": {"resumen_ejecucion": {"total_pruebas": 3, "aprobadas": 0}}}
    governance = session._governance()
    assert governance["available"] and governance["state"] == "REPROBADO" and governance["metrics"]["tasa_cobertura_dimensiones_tcd"] == 50.0
    assert governance["layer2"]["total_pruebas"] == 3 and governance["datasheet_markdown"] == "# Datasheet"
    session.state = {"context_analysis": {"layer1_plan": {"x": 1}}}  # hay plan pero no dictamen: otro motivo, no «sin plan»
    assert session._governance()["reason"].startswith("el dictamen no se generó")


def test_governance_connects_the_conditional_test_the_layer2_cannot_run_with_the_conditional_verifier(tmp_path):
    from backend.interfaz.chat.sesion import ChatSession

    csv = tmp_path / "d.csv"
    disparity_dataset({"A": 100, "B": 100}, {"A": 0.6, "B": 0.3}, seed=1).to_csv(csv, index=False)
    session = ChatSession(str(csv), confirm=lambda *_: True)
    gov = {"estado_global": "REPROBADO", "resumen_ejecutivo": "x", "metricas_tesis": {}, "datasheet_markdown": ""}
    layer2 = {"resumen_ejecucion": {"total_pruebas": 3, "aprobadas": 0, "pruebas_no_soportadas": ["Análisis de Disparidad Condicional por Departamento", "Otra prueba"]}}
    cond = {"agent": "CONDITIONAL_DISPARITY_AGENT", "status": "NOT_SUPPORTED", "summary": "la brecha se explica"}
    session.state = {"context_analysis": {"layer1_plan": {"x": 1}}, "governance_report": gov, "layer2_report": layer2, "findings": [cond]}
    resolved = session._governance()["conditional_resolution"]
    assert resolved == [{"requested_test": "Análisis de Disparidad Condicional por Departamento", "status": "NOT_SUPPORTED", "summary": "la brecha se explica"}]
    session.state["findings"] = []  # sin la verificación condicionada no se inventa ninguna resolución
    assert session._governance()["conditional_resolution"] == []


def test_la_ficha_entra_por_la_api_y_con_errores_no_aplica_nada(client):
    session = _open(client)
    sid = session["id"]
    assert session["reception"]["presente"] is False

    malo = client.put(f"/api/sessions/{sid}/ficha", json={"columnas": [{"nombre": "inventada", "descripcion": "x"}]}).json()
    assert malo["ok"] is False and any("no existe en el CSV" in e for e in malo["reception"]["errores"])
    assert client.get(f"/api/sessions/{sid}").json()["declarations"] == {}

    ficha = {"origen": {"creador": {"valor": "Oficina X", "fuente": "creador"}}, "antecedentes": "no encontré"}
    bueno = client.put(f"/api/sessions/{sid}/ficha", json=ficha).json()
    snap = client.get(f"/api/sessions/{sid}").json()
    assert bueno["ok"] and snap["reception"]["presente"] and snap["declarations"]["dataset_creator"].startswith("Oficina X [fuente: autodeclarado")


def test_la_ficha_junto_al_csv_se_carga_al_abrir_la_sesion(client, tmp_path):
    (tmp_path / "datasets" / "caso.ficha.json").write_text('{"origen": {"creador": "Oficina X"}}', encoding="utf-8")
    snap = _open(client)
    assert snap["reception"]["presente"] and "dataset_creator" in snap["declarations"]
