"""API local para la interfaz web (React). Envuelve el agente conversacional y la auditoría; no añade lógica de análisis.

Un turno del chat o una auditoría pueden tardar (llamadas al LLM), así que corren en un hilo y la interfaz consulta el estado.
La confirmación de cada declaración la da la PERSONA desde la interfaz: el hilo del agente espera su respuesta.
"""
from __future__ import annotations

import threading
import uuid
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ...nucleo import rutas
from ...nucleo.modulos import MODULES
from ..chat.agente import ChatAgent, greeting_text
from ..chat.sesion import FIELDS, ChatSession

ROOT = rutas.RAIZ
DATASETS_DIR = rutas.CONJUNTOS
UPLOADS_DIR = rutas.AUDITORIAS / "subidas"
WEB_DIST = rutas.FRONTEND_DIST
CONFIRM_TIMEOUT_S = 600
MAX_UPLOAD_BYTES = 50 * 1024 * 1024

warnings.filterwarnings("ignore")


class WebSession:
    def __init__(self, dataset_path: Path, llm: Any = None):
        self.id = uuid.uuid4().hex[:12]
        self.dataset_name = dataset_path.name
        self.lock = threading.Lock()
        self.status = "idle"  # idle | thinking | awaiting_confirmation | auditing
        self.pending: Optional[dict[str, Any]] = None
        self._decision = threading.Event()
        self._accepted = False
        self.messages: list[dict[str, str]] = []
        self.audit_error: Optional[str] = None
        self.chat = ChatSession(str(dataset_path), confirm=self._ask, llm=llm)
        self.agent = ChatAgent(self.chat, llm) if llm is not None else None
        self.messages.append({"role": "assistant", "text": greeting_text(self.chat)})

    def _ask(self, field: str, value: Any) -> bool:
        """Se ejecuta en el hilo del agente: publica la propuesta y espera a que la persona decida."""
        self._decision.clear()
        with self.lock:
            self.pending = {"field": field, "value": value}
            self.status = "awaiting_confirmation"
        answered = self._decision.wait(CONFIRM_TIMEOUT_S)
        with self.lock:
            self.pending = None
            self.status = "thinking"
        return bool(answered and self._accepted)

    def resolve(self, accept: bool) -> None:
        self._accepted = accept
        self._decision.set()

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return {
                "id": self.id, "dataset": self.dataset_name, "status": self.status, "pending": self.pending,
                "chat_enabled": self.agent is not None, "messages": list(self.messages),
                "declarations": dict(self.chat.declarations), "missing_required": self.chat.missing_required(), "modules": dict(self.chat.modules),
                "audit_error": self.audit_error, "report": self.chat.report(), "reception": self.chat.reception, "ficha_pendiente": self.chat.ficha_pendiente(),
            }

    def persist(self) -> None:
        transcript = [{"rol": "persona" if m["role"] == "user" else "asistente", "texto": m["text"]} for m in self.messages]
        self.chat.save(ROOT / "datos" / "auditorias_guardadas" / f"web-{self.id}.json", transcript)


SESSIONS: dict[str, WebSession] = {}


class Dataset(BaseModel):
    name: str


class Message(BaseModel):
    text: str


class Decision(BaseModel):
    accept: bool


class Objective(BaseModel):
    objective: str


class Declaration(BaseModel):
    field: str
    value: Any


class ModuleSwitch(BaseModel):
    module: str
    enabled: bool


def _csv_files() -> dict[str, Path]:
    found = {p.name: p for p in sorted(DATASETS_DIR.glob("*.csv"))} if DATASETS_DIR.exists() else {}
    if UPLOADS_DIR.exists():
        found.update({p.name: p for p in sorted(UPLOADS_DIR.glob("*.csv"))})
    return found


def _get(session_id: str) -> WebSession:
    session = SESSIONS.get(session_id)
    if session is None:
        raise HTTPException(404, "sesión desconocida")
    return session


def create_app(llm_factory=None) -> FastAPI:
    """`llm_factory`: función que devuelve el LLM (o None si no hay). Por defecto usa Gemini si hay clave."""
    if llm_factory is None:
        def llm_factory():
            from ...nucleo.llm.cliente import get_llm, is_llm_available

            return get_llm() if is_llm_available() else None

    app = FastAPI(title="Auditoría ética de datos")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "chat_enabled": llm_factory() is not None}

    @app.get("/api/datasets")
    def datasets() -> list[dict[str, Any]]:
        return [{"name": name, "size_kb": round(path.stat().st_size / 1024, 1)} for name, path in _csv_files().items()]

    @app.post("/api/datasets/upload")
    async def upload(file: UploadFile = File(...)) -> dict[str, str]:
        name = Path(file.filename or "").name
        if not name.lower().endswith((".csv", ".ficha.json")):
            raise HTTPException(400, "solo se aceptan el dataset (.csv) y su ficha (.ficha.json)")
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "el archivo supera 50 MB")
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        (UPLOADS_DIR / name).write_bytes(data)
        return {"name": name}

    @app.post("/api/sessions")
    def create_session(body: Dataset) -> dict[str, Any]:
        path = _csv_files().get(body.name)
        if path is None:
            raise HTTPException(404, "dataset desconocido")
        try:
            session = WebSession(path, llm_factory())
        except Exception as exc:  # noqa: BLE001 - CSV ilegible u otro fallo al abrirlo
            raise HTTPException(400, f"no se pudo abrir el CSV: {type(exc).__name__}: {exc}") from exc
        SESSIONS[session.id] = session
        return jsonable_encoder(session.snapshot() | {"overview": session.chat.overview(), "profile": session.chat.profile()})

    @app.get("/api/sessions/{session_id}")
    def get_session(session_id: str) -> dict[str, Any]:
        return jsonable_encoder(_get(session_id).snapshot())

    @app.put("/api/sessions/{session_id}/ficha")
    def load_ficha(session_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Recibe la ficha del dataset (columnas, origen, antecedentes, limpieza). Con errores no se aplica nada y se devuelven en `errores`."""
        result = _get(session_id).chat.load_ficha(body)
        if not result["ok"] and "reception" not in result:
            raise HTTPException(422, result["reason"])
        return jsonable_encoder(result)

    @app.get("/api/sessions/{session_id}/overview")
    def overview(session_id: str) -> dict[str, Any]:
        return jsonable_encoder(_get(session_id).chat.overview())

    @app.get("/api/sessions/{session_id}/profile")
    def profile(session_id: str) -> dict[str, Any]:
        return jsonable_encoder(_get(session_id).chat.profile())

    @app.post("/api/sessions/{session_id}/target-proposal")
    def target_proposal(session_id: str, body: Objective) -> dict[str, Any]:
        result = _get(session_id).chat.suggest_targets(body.objective)
        if not result.pop("ok"):
            raise HTTPException(422, result["reason"])
        return jsonable_encoder(result)

    @app.get("/api/sessions/{session_id}/columns/{column}")
    def column(session_id: str, column: str) -> dict[str, Any]:
        return jsonable_encoder(_get(session_id).chat.column_values(column, top=30))

    @app.post("/api/sessions/{session_id}/messages", status_code=202)
    def send(session_id: str, body: Message) -> dict[str, str]:
        session = _get(session_id)
        text = body.text.strip()
        if session.agent is None:
            raise HTTPException(503, "El chat necesita el modelo de lenguaje (GOOGLE_API_KEY). Puedes declarar con el formulario.")
        if not text:
            raise HTTPException(400, "mensaje vacío")
        with session.lock:
            if session.status != "idle":
                raise HTTPException(409, "el asistente está ocupado")
            session.status = "thinking"
            session.messages.append({"role": "user", "text": text})

        def work() -> None:
            try:
                answer = session.agent.turn(text)
            except Exception as exc:  # noqa: BLE001
                answer = f"No pude responder ({type(exc).__name__}). Vuelve a intentarlo."
            with session.lock:
                session.messages.append({"role": "assistant", "text": answer})
                session.status = "idle"
            session.persist()

        threading.Thread(target=work, daemon=True).start()
        return {"status": "thinking"}

    @app.post("/api/sessions/{session_id}/confirm")
    def confirm(session_id: str, body: Decision) -> dict[str, bool]:
        session = _get(session_id)
        if session.pending is None:
            raise HTTPException(409, "no hay nada pendiente de confirmar")
        session.resolve(body.accept)
        return {"ok": True}

    @app.put("/api/sessions/{session_id}/declarations")
    def declare(session_id: str, body: Declaration) -> dict[str, Any]:
        session = _get(session_id)
        result = session.chat.declare_direct(body.field, body.value)
        if not result["ok"]:
            raise HTTPException(422, result["reason"])
        return jsonable_encoder(result)

    @app.delete("/api/sessions/{session_id}/declarations/{field}")
    def undeclare(session_id: str, field: str) -> dict[str, Any]:
        session = _get(session_id)
        if field not in FIELDS:
            raise HTTPException(404, "campo desconocido")
        session.chat.declarations.pop(field, None)
        return {"ok": True, "missing_required": session.chat.missing_required()}

    @app.get("/api/faq")
    def faq() -> dict[str, Any]:
        """Preguntas frecuentes con respuestas fijas (no pasan por el modelo)."""
        from ..preguntas_frecuentes import FAQ
        return {"faq": FAQ}

    @app.get("/api/sessions/{session_id}/audit-plan")
    def audit_plan(session_id: str) -> dict[str, Any]:
        """Qué se puede evaluar con lo declarado hasta ahora y qué declaración falta para cada cosa."""
        return _get(session_id).chat.audit_plan()

    @app.get("/api/sessions/{session_id}/report.md")
    def report_markdown(session_id: str) -> Response:
        """Informe completo en Markdown (autocontenido), para compartirlo o conservarlo."""
        from ..exportar_informe import render_report_markdown

        session = _get(session_id)
        report = session.chat.report()
        if report is None:
            raise HTTPException(409, "todavía no se ejecutó la auditoría")
        return Response(render_report_markdown(report, session.dataset_name), media_type="text/markdown; charset=utf-8")

    @app.get("/api/modules")
    def modules() -> dict[str, Any]:
        """Módulos opcionales que se pueden conectar o desconectar (nucleo/modulos.py)."""
        return {"modules": [{"module": name, **spec} for name, spec in MODULES.items()]}

    @app.put("/api/sessions/{session_id}/modules")
    def switch_module(session_id: str, body: ModuleSwitch) -> dict[str, Any]:
        session = _get(session_id)
        result = session.chat.set_module(body.module, body.enabled)
        if not result["ok"]:
            raise HTTPException(404, result["reason"])
        return result

    @app.post("/api/sessions/{session_id}/audit", status_code=202)
    def audit(session_id: str) -> dict[str, Any]:
        session = _get(session_id)
        missing = session.chat.missing_required()
        if missing:
            raise HTTPException(422, f"faltan declaraciones: {', '.join(missing)}")
        if session.chat.ficha_pendiente():
            raise HTTPException(422, "falta la ficha del dataset: " + "; ".join(session.chat.ficha_pendiente()))
        with session.lock:
            if session.status not in ("idle",):
                raise HTTPException(409, "hay otra operación en curso")
            session.status = "auditing"
            session.audit_error = None

        def work() -> None:
            try:
                result = session.chat.run_audit()
                if not result.get("ok"):
                    session.audit_error = result.get("reason", "la auditoría no se pudo ejecutar")
            except Exception as exc:  # noqa: BLE001
                session.audit_error = f"{type(exc).__name__}: {exc}"
            with session.lock:
                session.status = "idle"
            session.persist()

        threading.Thread(target=work, daemon=True).start()
        return {"status": "auditing"}

    if WEB_DIST.exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            candidate = (WEB_DIST / path).resolve()
            if path and candidate.is_file() and WEB_DIST.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(WEB_DIST / "index.html")

    return app


app = create_app()
