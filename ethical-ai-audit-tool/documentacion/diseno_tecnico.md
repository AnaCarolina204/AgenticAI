# Documento de diseño técnico — Herramienta de software con Agentic AI para la evaluación ética de datos

**Autora:** Ana Carolina Henao Villota · **Director propuesto:** Jheimer Julián Sepúlveda López · **Versión:** borrador del 2026-10-25 · **Estado del código:** commit `8b92f74` (478 pruebas automáticas en verde)

Este documento corresponde al resultado esperado 2 de la propuesta («Documento de diseño técnico que detalle la arquitectura del sistema, definiendo la ontología de comunicación interna y la especialización de funciones»). Describe lo que **existe en el código hoy**, no lo planeado. Donde algo está pendiente, incompleto o sin fuente, se dice. Los puntos que dependen de una decisión del director están en la sección 12.

---

## 1. Propósito y alcance

La herramienta audita, **antes del entrenamiento**, un conjunto de datos tabular (CSV) con el que se quiere construir un modelo de IA. Recibe una declaración de la persona que audita (qué quiere predecir, qué columna lo registra, qué atributo es sensible, qué factores son legítimos) y devuelve indicios verificados con los datos, un dictamen, métricas y una ficha del dataset.

**Dimensiones del marco de Hoyos (2025) que cubre** (decisión de alcance, pendiente de acuerdo con el director, ver sección 12):

| Dimensión de Hoyos (2025) | Estado |
|---|---|
| Detección y mitigación de sesgos | **Cubierta**: detección. La *mitigación* no está construida (sección 12) |
| Privacidad diferencial y anonimización | **Cubierta**: reidentificación (k-anonimato) y minimización de datos. No hay privacidad diferencial |
| Explicabilidad de la IA (XAI) | Trabajo futuro |
| Gobernanza y gestión de riesgos de IA | Trabajo futuro |

Por eso la Tasa de Cobertura de Dimensiones (TCD) no puede superar el **50 %** (sección 7).

**Qué no hace.** No decide si hay discriminación: produce *indicios* con sus límites. No audita imágenes, texto ni ataques de inferencia de membresía. No verifica base legal, consentimiento ni cumplimiento normativo. Los datos que se analizan se asumen ya limpios; la selección de datasets es una limitación declarada.

## 2. Visión general

```
                         ┌────────────────────────── persona que audita ─────────────────────────┐
                         │  conversa (chat) · declara Y*, Y, atributo sensible, factores legítimos │
                         └───────────────────────────────┬────────────────────────────────────────┘
                                                         ▼
  start_clock ─► CAPA 1: context_agent (RAG + LLM; sin ver filas) ─► plan de auditoría + 3 hipótesis de sesgo
                         │
          ┌──────────────┼───────────────────────────────┬───────────────────────────┐
          ▼              ▼                               ▼                           ▼
    bias_planner   reidentification_agent         minimization_agent        quantitative_evaluator
          │          (privacidad)                   (privacidad)              (Capa 2 cuantitativa)
   ┌──────┴────────┬───────────────┬────────────────┐
   ▼               ▼               ▼                ▼
 disparity    conditional     missingness     error_disparity     ← CAPA 2: verificadores deterministas (en paralelo)
   └──────┬────────┴───────────────┴────────────────┘
          ▼
   bias_consolidator (contrasta sospecha de la Capa 1 con lo medido)
          └──────────────┬──────────────┴───────────────┴───────────────────────────┘
                         ▼
                 root_orchestrator  (coordinación entre dimensiones; art. 10(5))
                         ▼
                 CAPA 3: governance_reporter ─► dictamen, ICA, TCD, latencia, datasheet
                         ▼
                 interfaz web (informe, detalle por hallazgo, descarga del datasheet)
```

Tres capas más un orquestador raíz, sobre un **grafo de estado compartido** (LangGraph). El LLM interviene en dos sitios (la Capa 1 y el agente conversacional); **todo número lo calcula código determinista**.

## 3. Principios de diseño

1. **El LLM propone y redacta; el código calcula y valida.** Las cifras de los hallazgos salen de `pandas`, `SciPy`, `scikit-learn` y `Fairlearn`; el agente conversacional no puede afirmar cifras que no estén en la evidencia (`unverified_numbers` en `interfaz/chat/sesion.py`).
2. **Privacidad por diseño.** El LLM **nunca ve filas del dataset**: solo declaraciones, metadatos (nombres y tipos de columna) y agregados.
3. **Fundamentación en literatura y normas.** Cada umbral y cada criterio se registra con su fuente y su estado: `leida`, `convencion`, `criterio_autor` o `no_leida` (`backend/nucleo/procedencia.py`). `leida` se usa solo si el texto se leyó. Lo que es criterio del autor se rotula así.
4. **Una conclusión honesta es una conclusión válida.** Un hallazgo puede ser `INCONCLUSIVE` y debe decir por qué. Nunca se rellena ni se supone un valor que falte.
5. **Las decisiones que solo una persona puede tomar las declara una persona.** Qué factores son «legítimos», qué es un resultado favorable, qué columnas necesita el modelo, cuál es el grupo de referencia: el sistema no los elige por su cuenta.
6. **Tolerancia a fallos.** Cada nodo está envuelto en `audit_node_guard`: un fallo se escribe en `error_log` y no tumba el grafo. Sin Capa 1 (modelo caído), los verificadores de la Capa 2 corren igual y el sistema lo dice.
7. **Trazabilidad.** Cada hallazgo lleva su estado, cifras, umbrales, límites y motivo; el dictamen y el orquestador raíz dejan constancia de qué se ejecutó.

## 4. Roles funcionales (agentes)

| Agente (nodo) | Rol | LLM | Carpeta |
|---|---|---|---|
| `context_agent` | Capa 1: entiende el caso, clasifica el uso (Anexo III del Reglamento de IA), plantea tres hipótesis de sesgo con evidencia textual y arma el plan de auditoría | Sí (Gemini, con RAG) | `capa1_contexto/` |
| `bias_planner` | Ordena las comprobaciones de sesgo, con las que la Capa 1 sospechaba primero | No | `capa2_verificadores/sesgos/orquestador.py` |
| `disparity_agent` | Disparidad de tasas del resultado favorable por grupo (sesgo histórico) | No | `sesgos/disparidad_tasas/` |
| `conditional_disparity_agent` | La misma disparidad controlando por los factores legítimos declarados | No | `sesgos/condicionada/` |
| `missingness_agent` | ¿De qué depende que Y exista? (sesgo de selección) | No | `sesgos/faltantes/` |
| `error_disparity_agent` | Tasas de error (TPR/FPR) por grupo frente a un resultado real declarado (sesgo de medición/encuadre) | No | `sesgos/disparidad_errores/` |
| `bias_consolidator` | Contrasta, tipo por tipo, la sospecha de la Capa 1 con lo medido | No | `sesgos/orquestador.py` |
| `reidentification_agent` | k-anonimato sobre cuasi-identificadores; identificadores directos | No | `privacidad/reidentificacion/` |
| `minimization_agent` | Columnas sin necesidad declarada; indicios de dato personal | No | `privacidad/minimizacion/` |
| `quantitative_evaluator` | Ejecuta con los datos el plan de la Capa 1 (DIR, SPD, información mutua, V de Cramér, faltantes, k-anonimato) | No | `cuantitativa/` |
| `root_orchestrator` | Registra qué dimensiones corrieron y aplica la regla del atributo protegido | No | `orquestador_raiz/` |
| `governance_reporter` | Capa 3: estado global, ICA, TCD, latencia, datasheet | No | `capa3_dictamen/` |
| Agente conversacional | Conversa con la persona; usa las capas como herramientas y explica los resultados | Sí | `interfaz/chat/` |

> **Autoría de componentes (pendiente):** `capa1_contexto/agente_capa1.py`, `capa2_verificadores/cuantitativa/evaluador_cuantitativo.py` y `capa3_dictamen/reportero_capa3.py` tienen una autoría distinta de los verificadores de sesgos y privacidad, del orquestador raíz y de la interfaz. La tesis debe declarar quién hizo qué.

## 5. Ontología de comunicación interna

Los agentes **no se hablan entre sí**: escriben en un estado común y leen de él. El estado y los contratos de los mensajes son tipados (Pydantic).

### 5.1 Estado compartido (`AuditState`, `grafo/estado.py`)

| Campo | Lo escribe | Contenido |
|---|---|---|
| `dataset_reference`, `dataset_metadata` | quien invoca | ruta del CSV y declaraciones de la persona (dominio, Y\*, Y, atributo sensible, factores legítimos, cuasi-identificadores, columnas necesarias…) |
| `context_analysis` | `context_agent` | hipótesis de sesgo, categoría de riesgo, dimensiones afectadas, citas normativas y `layer1_plan` |
| `findings` | cada verificador (se **añaden**, `operator.add`) | lista de hallazgos (5.2) |
| `bias_plan`, `bias_report` | `bias_planner`, `bias_consolidator` | qué se lanzó y por qué; contraste sospecha–medición |
| `layer2_report` | `quantitative_evaluator` | pruebas de equidad y privacidad cuantitativas |
| `coordination_report` | `root_orchestrator` | dimensiones ejecutadas, decisión sobre el atributo protegido, tensiones |
| `governance_report` | `governance_reporter` | dictamen, métricas y datasheet |
| `error_log` | `audit_node_guard` (se **añade**) | fallos de nodos sin tumbar el grafo |
| `pipeline_started_at` | `start_clock` | arranque real, para medir la latencia |

### 5.2 Contrato de un hallazgo (`esquemas/hallazgos.py`)
Un hallazgo es una **medición con un estado**, no un veredicto de discriminación:

- `status`: `SUPPORTED` (los datos respaldan la hipótesis con los umbrales declarados), `NOT_SUPPORTED` (los datos no muestran el patrón; **no** equivale a descartar el sesgo) o `INCONCLUSIVE` (faltan datos, declaraciones o potencia: ver `reason`).
- `agent`, `dimension` (una de las dos del alcance), `bias_type` (el sesgo de la Capa 1 que verifica), `summary` (lectura en palabras simples, generada de forma determinista), `measurements`, `thresholds`, `limits` (lo que ese cálculo **no** puede decir), `reason` y `context_suspected` (¿la Capa 1 lo sospechaba?).

### 5.3 Contrato de la Capa 1 (`esquemas/contexto.py`)
- **Entrada** (`ProblemContextInput`): lo que la persona declara *antes de ver los datos*: dominio, Y\* (qué se quiere decidir de verdad), Y (la columna), descripción de Y, atributo sensible, proxies, cuasi-identificadores, valores de la organización, y parámetros que solo una persona puede declarar (resultado favorable, umbral, grupos de referencia).
- **Salida** (`ProblemContextAnalysis`): **una hipótesis por cada tipo de sesgo**, siempre las tres y evaluadas de forma independiente, con evidencia *textual literal* y citas a pasajes normativos. Los tipos son decidibles sin mirar filas: **FRAMING** (¿Y mide un sustituto que no equivale a Y\*?), **HISTORICAL** (¿el valor de Y está contaminado por desigualdades pasadas?) y **SELECTION** (¿Y solo existe para quien pasó un filtro previo?). Una sospecha sin evidencia textual verificable se descarta.

### 5.4 Vocabularios cerrados
Dimensiones (dos valores), tipos de sesgo (tres), estados de hallazgo (tres), roles de agente (`nucleo/enumeraciones.py`) y veredictos del orquestador de sesgos: `confirmed`, `found_only_by_data`, `not_confirmed`, `no_signal`, `explained_by_factors`, `supported_without_context`, `no_signal_without_context`, `not_verifiable`, `verification_failed`, `pending_verifier`. Pydantic rechaza cualquier otro texto.

## 6. Protocolos de razonamiento y planificación

### 6.1 Capa 1 — contexto con RAG
1. **Jerarquía de conocimiento** (se respeta al recuperar y en el *system prompt*): (1) ley obligatoria, el Reglamento (UE) 2024/1689; (2) estándares técnicos: NIST AI RMF, ISO/IEC TR 24027, IEEE 7000-2021; (3) soporte académico: Hoyos (2025), que **nunca se cita como norma o ley**.
2. **Recuperación:** índice vectorial (Chroma, `gemini-embedding-001`, 2.225 fragmentos de las normas en `datos/normas/`) con metadatos. Código en `capa1_contexto/conocimiento/`.
3. **Razonamiento:** el modelo produce el análisis estructurado con un resumen de su cadena de razonamiento (`chain_of_thought_summary`) y las tres hipótesis.
4. **Validación por código, no por el modelo:** las citas deben corresponder a pasajes realmente recuperados (un `chunk_id` inexistente rechaza la decisión), la coherencia de las hipótesis se revisa, y `suspected_biases` se recalcula siempre desde las hipótesis, así que no puede contradecirlas.
5. **Respaldo sin modelo:** si el LLM no responde, `analizador.py` y `fundamentacion.py` aplican reglas deterministas y el resultado queda marcado como tal.
6. **Salida hacia la Capa 2:** un *plan de auditoría* con las pruebas solicitadas, los atributos y proxies identificados y los parámetros declarados.

### 6.2 Planificación de sesgos y consolidación
El planificador lanza **todas** las comprobaciones (cuestan poco y cada una explica por qué no puede), con las sospechadas por la Capa 1 primero, y justifica cada prioridad. El consolidador contrasta, por tipo de sesgo, la sospecha con la medición y asigna uno de los veredictos de 5.4. Es determinista.

### 6.3 Criterios de los verificadores y su fuente
Cada criterio tiene su registro de procedencia (`nucleo/procedencia.py`). Resumen de los principales:

| Verificador | Qué mide | Fuente principal (estado) |
|---|---|---|
| Disparidad | Razón de tasas del resultado favorable; chi² o prueba exacta; intervalo de Katz; comparación de cada grupo frente a la referencia (Bonferroni) | Umbral 0,8: 29 CFR 1607.4(D) y Feldman et al. (KDD 2015) (leídas). Paridad demográfica: Mehrabi et al. Def. 3 (leída). Supuesto del chi²: Kim (2017) (leída). Mínimo de 30 casos por grupo: **sin fuente** |
| Condicionada | Disparidad tras controlar por los factores legítimos que declara la persona (modelo logístico, estandarización) | Paridad estadística condicional: Mehrabi Def. 10 y Corbett-Davies et al. (leídas). Paradoja de Simpson: caso Berkeley. Corrección de Firth y Krinsky–Robb: **fuentes sin leer** |
| Faltantes | Si la ausencia de Y depende del grupo o de lo observado | Suresh y Guttag §3.2 y Lakkaraju et al. (leídas). Tipos MCAR/MAR/MNAR (Rubin): **sin leer**. Umbrales (AUC 0,60, razón 1,25): **sin fuente** |
| Disparidad de errores | TPR/FPR por grupo frente a un resultado real declarado; aviso de incompatibilidad con la paridad predictiva | Igualdad de oportunidades y *equalized odds*: Mehrabi Def. 1 y 2 (leídas). Chouldechova (2016) (leída). Umbral 0,8 sobre tasas de error: **criterio del autor** |
| Reidentificación | k-anonimato sobre cuasi-identificadores; k ≥ 5 | NIST SP 800-188 y El Emam y Dankar (2008) (leídas). Sweeney (2002): **sin leer** |
| Minimización | Columnas sin necesidad declarada; indicios de dato personal | Hoyos (2025) y Reglamento de IA, considerando 69 (leídos). Lista de nombres de identificadores: **criterio del autor** |

### 6.4 Coordinación entre dimensiones (orquestador raíz)
Una sola regla, con fuente: **Reglamento (UE) 2024/1689, art. 10, apartado 5** permite tratar categorías especiales de datos «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos, con las condiciones a) a f) (datos alternativos insuficientes, limitación técnica y seguridad, controles de acceso, no transferencia, borrado, registro de razones). Veale y Binns (2017) plantean el choque con la minimización del RGPD y no lo resuelven.

- Si la dimensión de sesgos **usó** el atributo protegido para comparar grupos → decisión «conservar», con la cita y las condiciones a–f listadas **como obligaciones de quien audita** (el sistema no las verifica).
- Si ninguna comprobación pudo compararlo → «necesidad no demostrada» (el artículo exige que sea estrictamente necesario).
- Si además es cuasi-identificador declarado → se registra una **tensión** y no se resuelve sola.

**Límites:** aplica por analogía (el artículo obliga a proveedores de sistemas de alto riesgo que entrenan modelos; aquí se audita un dataset); no es planificación dinámica; el nodo registra y no decide qué verificadores corren.

### 6.5 Agente conversacional
Guía a la persona **una pregunta a la vez**, parte de lo que quiere predecir (no de elegir una columna), propone candidatas a Y con su razón (`suggest_target_columns`), registra declaraciones (`propose_declaration`), ejecuta la auditoría (`run_audit`) y explica hallazgos (`finding_details`). Siete herramientas; el modelo no puede afirmar cifras ausentes de la evidencia.

## 7. Orquestación del grafo (LangGraph)
`construir_grafo.py` define el grafo. Las cuatro comprobaciones de sesgos corren **en paralelo**; reidentificación, minimización y el evaluador cuantitativo corren en paralelo con la dimensión de sesgos; las cuatro ramas **confluyen** en el orquestador raíz y este en la Capa 3 (la confluencia espera a todas, de modo que la latencia que se mide cubre toda la auditoría). Los verificadores corren aunque la Capa 1 falle. Sin plan de la Capa 1, no hay dictamen: el sistema lo indica con el motivo.

## 8. Métricas de la propuesta (Capa 3)
- **ICA — Índice de Coincidencia de Auditoría.** Hoy: pruebas concluyentes reprobadas en la Capa 2 que la Capa 1 había previsto, entre las reprobadas, × 100 (100 si no hay reprobadas). **Es un indicador provisional:** es la coincidencia interna entre capas, porque la Capa 1 elige las pruebas que la Capa 2 ejecuta. La propuesta lo define como el acierto frente a una validación experta; ese ICA real **no existe todavía** (faltan evaluadores).
- **TCD — Tasa de Cobertura de Dimensiones.** Dimensiones realmente evaluadas con datos ÷ 4 × 100. Una dimensión solo cuenta si el sistema la evaluó, no si solo estaba declarada. Con dos dimensiones implementadas, **máximo 50 %**.
- **Latencia.** Segundos desde el arranque del pipeline hasta que empieza el reportero (cubre toda la auditoría salvo ese último paso).
- **Estado global:** `APROBADO`, `REPROBADO` o `INCOMPLETO_CON_ALERTAS` (por ejemplo, si los parámetros los propuso el modelo y no una persona).

## 9. Visualización y reportes
- **Interfaz web** (FastAPI + React 18 + Vite): `./iniciar.sh` la levanta en `http://127.0.0.1:8000`. API: sesiones, perfil de columnas, propuesta de variable objetivo, mensajes del chat, declaraciones, auditoría y carga de CSV (hasta 50 MB, solo `.csv`).
- **Informe:** categoría de riesgo, un bloque por sesgo con la sospecha de la Capa 1 contra lo medido, cada grupo frente a la referencia, minimización y reidentificación, coordinación entre dimensiones, dictamen con ICA, TCD y latencia, y descarga del *Datasheet for Datasets* en Markdown. Cada umbral se muestra con su fuente.
- **Línea de comandos:** `python -m backend.cli profile | context | audit`.

## 10. Evaluación realizada (resumen)
| Qué | Resultado |
|---|---|
| Pruebas automáticas | 478 en verde, herméticas (sin red ni Gemini) |
| Validación con auditorías publicadas, parte 1 (COMPAS de ProPublica; Berkeley 1973, Bickel et al.) | COMPAS archivo completo 12 de 12; muestra filtrada 9 de 12 (3 criterios originales con premisa errónea, visibles); Berkeley 9 de 10 (1 criterio original mal planteado, visible) |
| Validación, parte 2 (Le Quy et al. 2022: Dutch, Credit Card, Communities, Ricci, Bank) | 43 de 45; los 2 fallos son de Bank Marketing (la premisa del criterio era débil; el cálculo coincide con una regresión independiente) |
| Corridas completas con Gemini | Adult, COMPAS y Berkeley |
| Ablación de la Capa 1 (reglas, LLM sin normas, LLM con normas) | **No ejecutada**: 5 casos con etiquetas de auditores publicados, pendientes de revisión del director y de que Gemini responda |

Los criterios se fijaron antes de ejecutar y los fallos se reportan sin ajustar umbrales (`evaluacion/validacion_publicada/criterios.md` e `informe.md`). El inventario de qué fuentes se leyeron, y cuánto, está en `evaluacion/REFERENCIAS.md`.

## 11. Limitaciones y riesgos conocidos
1. **No hay etiquetas negativas publicadas** para las categorías de la Capa 1 (ningún auditor publicó «aquí no hay sesgo»): la ablación mide exhaustividad pero no falsos positivos.
2. **El ICA es provisional** (sección 8).
3. **Varios umbrales son convención o criterio del autor** (sección 6.3) y varias fuentes originales están sin leer. Su sensibilidad se analizó (`evaluacion/sensibilidad_umbrales/informe.md`): 9 de 11 hallazgos reales no cambian al mover la razón de 0,8 entre 0,7 y 0,9; el sistema todavía no avisa cuando una razón queda cerca del umbral.
4. **La regla de los cuatro quintos es insensible** cuando el resultado favorable es muy frecuente (caso Communities and Crime: razón 0,896 con una diferencia de 15 veces en la tasa adversa).
5. **Las etiquetas de los casos de ablación** son traducciones mías de afirmaciones de los auditores a las tres categorías de la Capa 1; tienen que revisarse.
6. **Dependencia de un servicio externo** (Gemini): cuota diaria limitada del nivel gratuito y errores 503; la Capa 1 cae a reglas sin modelo.
7. **La regla del art. 10(5) se aplica por analogía** y no sustituye una revisión legal.
8. **Sin prueba punta a punta con Gemini real** que incluya el chat en la interfaz.

## 12. Decisiones pendientes con el director
1. **Alcance:** acordar dos dimensiones (sesgos y privacidad) frente a las cuatro de la propuesta, y reflejarlo en el título y los objetivos.
2. **Mitigación:** ocultarla como trabajo futuro, marcarla «sin fuente», o construirla solo con fuentes leídas (recomendación: trabajo futuro).
3. **ICA real:** cómo conseguir una validación experta y quién la hace.
4. **Etiquetas de ablación:** revisión del director y, si es posible, un segundo etiquetador.
5. **Autoría de componentes** (sección 4).
6. **Regla de coordinación del art. 10(5):** confirmar que es apropiada como única regla.

## 13. Trazabilidad con la propuesta
| Objetivo específico / resultado esperado | Dónde se cumple | Estado |
|---|---|---|
| Definir la arquitectura, los roles y la ontología de comunicación | Secciones 2, 4 y 5 | Documentado en este archivo |
| Diseñar los protocolos de razonamiento y planificación y los criterios de evaluación | Sección 6 | Documentado; varios umbrales sin fuente (6.3) |
| Desarrollar el núcleo de ejecución y la lógica de orquestación central | Sección 7 y `backend/grafo/`, `backend/orquestador_raiz/` | Construido para dos dimensiones; planificación dinámica no construida |
| Implementar el módulo de visualización con indicadores | Sección 9 y `frontend/` | Construido; ICA provisional |
| Informe de evaluación de la prueba de concepto | Sección 10 y `evaluacion/` | Parcial: falta la ablación y el informe global |
| Repositorio con control de versiones | git local (25 commits en el repositorio) | Cumplido (sin `push`) |

## Anexo A — Estructura del repositorio
```
ethical-ai-audit-tool/
├── backend/        capa1_contexto · capa2_verificadores/{sesgos,privacidad,cuantitativa} · capa3_dictamen ·
│                   orquestador_raiz · grafo · esquemas · nucleo · herramientas · interfaz · arnes_evaluacion
├── frontend/       React 18 + Vite (src/paginas, componentes, servicios)
├── datos/          conjuntos · normas · indice_vectorial · auditorias_guardadas
├── evaluacion/     validacion_publicada · casos · REFERENCIAS.md · ablacion_capa1 · resultados
├── pruebas/        una carpeta por capa
├── utilidades/     scripts de preparación y validación
└── documentacion/  este documento
```
Varios archivos (`esquemas/declaraciones.py`, `esquemas/dictamen.py`, `capa1_contexto/reglas_fallback.py`, `buscador_normas.py`, `validador_citas.py`, `capa3_dictamen/metricas_ica_tcd.py`, `evaluador_dictamen.py`, `generador_datasheet.py`) existen **solo como marcador de nombre**: su lógica vive hoy en otro módulo y el comentario del archivo lo indica.

## Anexo B — Cómo ejecutar
```
python -m venv venv && source venv/bin/activate && pip install -r requirements.txt
cp .env.example .env     # GOOGLE_API_KEY para la Capa 1 y el chat
python -m pytest -q      # pruebas herméticas
./iniciar.sh             # interfaz en http://127.0.0.1:8000
python -m backend.arnes_evaluacion --casos evaluacion/casos --repeticiones 5   # ablación (necesita Gemini)
python utilidades/validar_publicadas.py ; python utilidades/validar_lequy.py   # validaciones
```
