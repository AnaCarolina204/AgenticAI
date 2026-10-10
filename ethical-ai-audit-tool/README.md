# Agente de Contexto y Formulación del Problema

Primera capa de un sistema multi-agente (LangGraph) de auditoría ética de datos. **Antes de calcular
cualquier métrica, este agente audita qué se está tratando de medir**: la brecha entre la intención del
negocio (Y\*) y la variable objetivo registrada en el dataset (Y), según ISO/IEC TR 24027 (sesgo de
encuadre), IEEE 7000-2021, el marco de Hoyos (2025) y la clasificación de riesgo del Reglamento (UE)
2024/1689 (EU AI Act) y el NIST AI RMF.

> Estado: solo existe esta capa. Las capas siguientes se añadirán como nodos después de `context_agent`.

## Cómo se usa (con cualquier dataset)

```
# 1) El perfilador propone las variables y deja en blanco lo que solo una persona puede declarar
python -m ethical_audit.cli profile datos.csv -o contexto.json

# 2) Completa los campos null, revisa lo propuesto y ejecuta el agente
python -m ethical_audit.cli context datos.csv --spec contexto.json --markdown contexto.md
```

Ejemplo incluido: `datasets/credit_scoring_sample_v1.csv` + `datasets/credit_scoring_sample_v1.context.json`.

| Lo declara una persona (no se puede inferir) | Opcional / lo propone el perfilador |
|---|---|
| `application_domain` (credit, employment, health, justice, education, public_services u otro) | `sensitive_attribute` (atributo protegido) |
| `intended_objective` (Y\*: qué se quiere decidir realmente) | `proxy_feature_columns` (columnas que delatan el atributo protegido) |
| `target_column` (Y: la columna que registra el resultado) | `quasi_identifiers` |
| `target_description` (qué representa Y y cómo se generó) | `organizational_values` |

**No hay valores por defecto.** Si falta una variable obligatoria o una columna declarada no existe en el CSV,
el agente se detiene (código 2) y lista TODOS los problemas. El perfilador (`ethical_audit/profiling/`) es
heurístico (nombres de columna es/en + información mutua) y su propuesta se revisa siempre.

## Qué produce

`context_analysis` (JSON) con: `framing_bias_detected`, `risk_level`, `affected_dimensions`,
`domain_compliance_notes`, `instructions_for_data_profiler`, `grounding` y `plain_language`.

**Explicable, en palabras simples** (`plain_language`): qué se quiere decidir frente a qué se registró, por
qué no es lo mismo, el nivel de riesgo del uso, qué dice la normativa y qué conviene comprobar en los datos.
Se arma de forma determinista (sin LLM), así que el mismo dato produce siempre el mismo texto.
`--technical` añade las citas, la fundamentación y las instrucciones para el siguiente agente.

## Cómo decide: basado en las normativas (RAG)

El agente **decide sobre pasajes recuperados de las normativas**, no sobre conocimiento previo.

- **Piso de riesgo respaldado por la norma.** Cada dominio apunta al apartado exacto del Anexo III del
  Reglamento (ej. crédito → pto. 5(b)); el texto se cita. El Reglamento no tiene nivel CRITICAL: el piso
  normativo máximo es HIGH, y solo el LLM, citando un pasaje, puede subirlo.
- **El LLM debe citar.** Recibe los pasajes recuperados (Reglamento UE, ISO 24027, IEEE 7000, NIST) con su id
  y está obligado a citarlos. Una respuesta **sin citas válidas se rechaza** y se conserva el resultado
  determinista. Puede subir el riesgo, nunca bajarlo, ni "des-detectar" un antipatrón catalogado.
- **Trazabilidad.** `grounding` indica `status` (`grounded` / `partial` / `ungrounded`), `llm_status`, el
  backend de recuperación, las citas verificadas (con extracto) y los pasajes recuperados. La validación
  comprueba que la cita exista entre los pasajes entregados; no verifica que respalde la afirmación.
- **Sin LLM** (`GOOGLE_API_KEY` vacía) funciona igual con el análisis determinista.

### Flujo

```
START -> context_agent -> END

context_agent: valida las variables -> recupera pasajes (4 facetas: riesgo del dominio / encuadre /
valores->requisitos / gestión de riesgo) -> piso determinista citado -> (opcional) LLM con citas
obligatorias -> fusión (el LLM nunca baja el riesgo) -> plain_language
```

## Base de conocimiento (`base_de_conocimiento/`)

Normativas en `normativas/` (PDF) y su texto limpio en `texto_limpio/` (Markdown con encabezados por
artículo/anexo). `python scripts/clean_normativas.py` regenera el texto limpio (requiere `pdftotext`).

- **Recuperación:** ChromaDB con embeddings de Gemini (`gemini-embedding-001`, búsqueda semántica
  multilingüe). Sin clave, sin índice completo o si falla, usa TF-IDF local (determinista);
  `NORMS_RETRIEVER=tfidf` lo fuerza. Un índice parcial nunca se usa.
- **Indexar** (una vez; el nivel gratuito de Gemini limita los embeddings, es reanudable):
  `python -m ethical_audit.knowledge.build_index`. El índice vive en `base_de_conocimiento/.chroma/`.
- **Normas con licencia** (IEEE 7000, ISO/IEC TR 24027) y sus síntesis (`IEEE_7000_2021.md`,
  `ISO_24027_Sintesis.md`): se usan si están en disco, pero **no están en el repositorio** (`.gitignore`).
  Sin ellas el agente cita solo el Reglamento y el NIST, sin avisar.

## Instalación y pruebas

```
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # opcional: GOOGLE_API_KEY
python -m pytest -q
```

## Estructura

```
ethical_audit/
├── agents/context_agent.py     # el nodo; valida variables y columnas
├── context/                    # analyzer, grounding (RAG), knowledge_base (dominios y antipatrones), prompt, render
├── knowledge/                  # troceo de normativas, recuperador (Chroma / TF-IDF), build_index
├── profiling/                  # perfilador de datasets
├── ontology/                   # RiskLevel, AuditState
├── llm/client.py               # cliente Gemini (opcional)
├── graph/build_graph.py        # START -> context_agent -> END
└── cli.py                      # profile / context
```
