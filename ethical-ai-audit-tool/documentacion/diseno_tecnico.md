# Documento de diseño técnico — Herramienta de software con Agentic AI para la evaluación ética de datos

**Autora:** Ana Carolina Henao Villota · **Director propuesto:** Jheimer Julián Sepúlveda López · **Versión:** actualizado el 2026-10-27 (las secciones 14.7 a 14.10 describen los módulos añadidos después del 25-oct) · **Estado del código:** rama `arquitectura-nueva`, 733 pruebas automáticas en verde; las secciones 1 a 13 describen el sistema hasta el commit `e8f30aa` y no se han vuelto a revisar una por una

Este documento corresponde al resultado esperado 2 de la propuesta («Documento de diseño técnico que detalle la arquitectura del sistema, definiendo la ontología de comunicación interna y la especialización de funciones»). Describe lo que **existe en el código hoy**, no lo planeado. Donde algo está pendiente, incompleto o sin fuente, se dice. Los puntos que dependen de una decisión del director están en la sección 12.

---

## 1. Propósito y alcance

La herramienta audita, **antes del entrenamiento**, un conjunto de datos tabular (CSV) con el que se quiere construir un modelo de IA. Recibe una declaración de la persona que audita (qué quiere predecir, qué columna lo registra, qué atributo es sensible, qué factores son legítimos) y devuelve indicios verificados con los datos, un dictamen, métricas y una ficha del dataset.

**Dimensiones del marco de Hoyos (2025) que cubre** (decisión de alcance, pendiente de acuerdo con el director, ver sección 12):

| Dimensión de Hoyos (2025) | Estado |
|---|---|
| Detección y mitigación de sesgos | **Cubierta**: detección. La *mitigación* es un módulo opcional de alcance limitado: propone reponderar los registros, sin aplicarlo (sección 14.9) |
| Privacidad diferencial y anonimización | **Cubierta**: reidentificación (k-anonimato) y minimización de datos. No hay privacidad diferencial |
| Explicabilidad de la IA (XAI) | **Módulo opcional de alcance limitado** (documentación y trazabilidad; no explica modelos; sección 14) |
| Gobernanza y gestión de riesgos de IA | **Módulo opcional de alcance limitado** (comprueba declaraciones; no verifica cumplimiento; sección 14) |

Las dos primeras son el núcleo, validado contra fuentes publicadas; las dos últimas son módulos opcionales que se conectan o desconectan (sección 14.7) y **no están validados contra fuentes publicadas**. La TCD del dictamen sigue calculándose con las dos dimensiones núcleo, así que no puede superar el **50 %** (sección 8); la cobertura por criterios se calcula aparte (14.2).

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
| `explainability_agent` *(módulo opcional)* | Documentación del dataset y huella de la auditoría (SHA-256, versión del código, umbrales); NO explica modelos | No | `capa2_verificadores/explicabilidad/` |
| `governance_risk_agent` *(módulo opcional)* | Comprueba que existan las declaraciones de gobernanza y arma el registro de riesgos; corre después de las demás ramas | No | `capa2_verificadores/gobernanza/` |
| `root_orchestrator` | Registra qué dimensiones y módulos corrieron, calcula la cobertura por criterio y aplica la regla del atributo protegido | No | `orquestador_raiz/` |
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
| `coordination_report` | `root_orchestrator` | módulos y dimensiones ejecutados, cobertura por criterio, decisión sobre el atributo protegido, tensiones |
| `governance_report` | `governance_reporter` | dictamen, métricas y datasheet |
| `optional_modules` | quien invoca (interfaz, CLI o variable `AUDIT_OPTIONAL_MODULES`) | qué módulos opcionales están conectados en esta corrida |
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
2. **Recuperación:** el agente con modelo recupera de un índice vectorial (Chroma, `gemini-embedding-001`, 2.225 fragmentos de 600 caracteres; código en `agente_capa1.py`), y la parte determinista (reglas, piso de riesgo, línea base) de otro índice sobre las mismas fuentes con otro troceo (844 pasajes; código en `capa1_contexto/conocimiento/`). Son dos bases distintas: verificado el 2026-10-26; unificarlas queda como trabajo futuro.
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
| Reidentificación | k-anonimato sobre cuasi-identificadores; k ≥ 5 por defecto, **declarable** por quien audita (entero ≥ 2; campo `k_threshold`) | NIST SP 800-188 y El Emam y Dankar (2008) (leídas). Sweeney (2002): **sin leer** |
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
`construir_grafo.py` define el grafo. Las cuatro comprobaciones de sesgos corren **en paralelo**; reidentificación, minimización y el evaluador cuantitativo corren en paralelo con la dimensión de sesgos; las ramas **confluyen** en el módulo de gobernanza (si está conectado), este en el orquestador raíz y este en la Capa 3; el módulo de explicabilidad corre en paralelo con las demás ramas (la confluencia espera a todas, de modo que la latencia que se mide cubre toda la auditoría). Los verificadores corren aunque la Capa 1 falle. Sin plan de la Capa 1, no hay dictamen: el sistema lo indica con el motivo.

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
1. **Alcance:** acordar dos dimensiones implementadas (sesgos y privacidad) y dos diseñadas (sección 14) frente a las cuatro de la propuesta, y reflejarlo en el título y los objetivos.
   1b. **Definición del TCD:** la propuesta lo define por *criterios* del marco de Hoyos evaluados sobre el total de la taxonomía; hoy el código lo calcula por *dimensiones* (máximo 50 %). La tabla de la sección 14.2 da dos lecturas posibles (18 % y 71 %); hay que elegir una.
2. **Mitigación:** hay una versión limitada (reponderación, sección 14.9) como módulo opcional con fuentes leídas salvo el artículo original de Kamiran y Calders; decidir si se conserva, se amplía (otras familias, que necesitan un modelo) o se elimina.
3. **ICA real:** cómo conseguir una validación experta y quién la hace.
4. **Etiquetas de ablación:** revisión del director y, si es posible, un segundo etiquetador.
5. **Autoría de componentes** (sección 4).
6. **Regla de coordinación del art. 10(5):** confirmar que es apropiada como única regla.

## 13. Trazabilidad con la propuesta
| Objetivo específico / resultado esperado | Dónde se cumple | Estado |
|---|---|---|
| Definir la arquitectura, los roles y la ontología de comunicación | Secciones 2, 4, 5 y 14 | Documentado; las cuatro dimensiones tienen su especialización de funciones (dos implementadas y dos diseñadas) |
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
Desde el 2026-10-26 **no queda ningún archivo que exista solo como marcador de nombre**. La lógica de la Capa 3 vive en `metricas_ica_tcd.py`, `evaluador_dictamen.py`, `generador_datasheet.py`, `formato.py` y `esquemas/dictamen.py`; la estadística de sesgos y privacidad, en `herramientas/calculo_sesgos.py` y `calculo_privacidad.py` (sin umbrales propios: los reciben de los verificadores); la lectura del entorno, en `nucleo/configuracion.py`; el vocabulario de declaraciones, en `esquemas/declaraciones.py`. Se comprobó que nada cambió: el resultado completo de todos los verificadores sobre COMPAS, Berkeley, Adult y un conjunto sintético con faltantes es idéntico byte a byte antes y después, y el dictamen de la Capa 3 es idéntico en 5 variantes. Los tres módulos de la Capa 1 (`capa1_contexto/buscador_normas.py`, `validador_citas.py`, `reglas_fallback.py`) son **fachadas** que reexportan funciones existentes sin moverlas (una prueba comprueba que apuntan a los mismos objetos); la Capa 1 y la Capa 3 son de otra autoría.

## Anexo B — Cómo ejecutar
```
python -m venv venv && source venv/bin/activate && pip install -r requirements.txt
cp .env.example .env     # GOOGLE_API_KEY para la Capa 1 y el chat
python -m pytest -q      # pruebas herméticas
./iniciar.sh             # interfaz en http://127.0.0.1:8000
python -m backend.arnes_evaluacion --casos evaluacion/casos --repeticiones 5   # ablación (necesita Gemini)
python utilidades/validar_publicadas.py ; python utilidades/validar_lequy.py   # validaciones
```

---

## 14. Dimensiones de explicabilidad y gobernanza: diseño y módulos opcionales

**Estado de esta sección:** de la 14.1 a la 14.6 es el diseño; la 14.7 describe lo que se implementó **a bajo nivel** como módulos opcionales que se conectan o desconectan. Cumple lo que pide la propuesta en el objetivo 1 y en el resultado esperado 2 («especialización de funciones para las dimensiones…»): las cuatro dimensiones de Hoyos (2025) tienen un rol definido. Sesgos y privacidad son el núcleo, validado contra fuentes publicadas; explicabilidad y gobernanza están implementadas con un **alcance limitado y declarado** (documentación, trazabilidad y comprobación de declaraciones), sin validación publicada.

### 14.1 Correspondencia de nombres
La propuesta nombra las dimensiones «equidad, transparencia, responsabilidad y privacidad». Hoyos (2025) nombra las suyas «detección y mitigación de sesgos, explicabilidad de la IA (XAI), privacidad diferencial y anonimización, y gobernanza y gestión de riesgos de IA». La correspondencia es **interpretativa mía** (equidad ↔ sesgos, transparencia ↔ explicabilidad, responsabilidad ↔ gobernanza, privacidad ↔ privacidad): entre los criterios de Hoyos para explicabilidad figura «Transparencia», y entre los de gobernanza «Rendición de cuentas». Conviene confirmarla con el director.

### 14.2 Cobertura por criterio (taxonomía de Hoyos, 17 criterios)
Estados: **Implementado** = hay un verificador que evalúa el criterio con datos o con la traza de la auditoría; **Parcial** = cubre una parte; **Diseñado** = solo diseño (esta sección); **No cubierto**. **La valoración es mía y está pendiente de revisión del director.**

| Dimensión | Criterio (Hoyos) | Estado | Qué lo cubre hoy, o por qué no |
|---|---|---|---|
| Sesgos | Equidad | Implementado | disparidad, condicionada y errores (validados con siete conjuntos) |
| Sesgos | No discriminación | Parcial | los mismos verificadores, pero dan indicios, no prueba |
| Sesgos | Reducción de prejuicios | Parcial | identifica fuentes de sesgo; el módulo opcional de mitigación solo propone pesos (sección 14.9) y no se cuenta en este criterio |
| Sesgos | Justicia algorítmica | No cubierto | es un principio de todo el ciclo de vida; un CSV no lo mide |
| Explicabilidad | Transparencia | Parcial | módulo de explicabilidad: completitud de la documentación declarada (4 secciones, criterio del autor) |
| Explicabilidad | Auditabilidad | Implementado | módulo de explicabilidad: huella SHA-256 del dataset, versión del código, parámetros y umbrales con su procedencia |
| Explicabilidad | Confianza para el usuario | Diseñado | necesita un modelo y usuarios; el módulo lo informa como no evaluable |
| Explicabilidad | Explicabilidad (propia) | Diseñado | necesita un modelo entrenado; el módulo lo informa como no evaluable |
| Privacidad | Protección de la privacidad de los datos | Parcial | identificadores directos y k-anonimato; no evalúa inferencia de atributos |
| Privacidad | Minimización de datos | Implementado | `minimization_agent` |
| Privacidad | Anonimización | Parcial | mide k-anonimato; no aplica ninguna técnica |
| Privacidad | No reidentificación | Implementado | `reidentification_agent` (k ≥ 5 o el declarado); sin privacidad diferencial |
| Gobernanza | Rendición de cuentas | Parcial | módulo de gobernanza: comprueba que el responsable esté declarado |
| Gobernanza | Cumplimiento normativo | Parcial | la Capa 1 clasifica el uso (Anexo III); el módulo comprueba que se hayan declarado las condiciones del art. 10(5) |
| Gobernanza | Gestión de riesgos éticos | Parcial | el módulo arma un registro de riesgos con los hallazgos con brecha; no es una evaluación de impacto ético |
| Gobernanza | Gestión de políticas | Parcial | el módulo comprueba que las políticas estén declaradas (no que se cumplan) |
| Gobernanza | Auditoría de IA | Parcial | audita datos técnicamente; el módulo registra si es interna o externa; no cubre auditoría de procesos |

**Recuento (con los módulos opcionales):** 4 implementados, 10 parciales, 2 diseñados y 1 no cubierto (antes de implementar los módulos eran 3, 9, 4 y 1). Si el TCD se define como en la propuesta (criterios evaluados sobre el total de la taxonomía), puede leerse como **4/17 = 24 %** (solo implementados) o **14/17 = 82 %** (implementados y parciales; es el **máximo posible**, con los módulos conectados y todas las declaraciones hechas). El dictamen de la Capa 3 calcula **50 %** por dimensiones. Son tres cifras distintas para la misma idea; el orquestador raíz ya calcula la cobertura por criterios en cada corrida (`coordination_report.coverage`), y hay que **elegir una definición con el director**.

### 14.3 Dimensión explicabilidad (XAI): `explainability_agent`
**Restricción de fondo.** Esta herramienta audita **datos antes de entrenar**. Las herramientas que Hoyos sugiere (LIME, SHAP, InterpretML) explican **modelos ya entrenados**; con solo un CSV no se pueden ejecutar. El diseño separa lo que se puede decir con datos de lo que necesita un modelo, y no finge lo segundo.

| Criterio de Hoyos | Qué evalúa el agente | Entrada | Si falta la entrada |
|---|---|---|---|
| Transparencia | Completitud de la documentación del dataset: qué secciones del *datasheet* se pueden llenar con lo declarado y lo perfilado (propósito, composición, recolección, usos, limitaciones). Fuente: Gebru et al. (datasheets, leído); Reglamento de IA, art. 10(2) (prácticas de gobernanza de datos) y art. 11 (documentación técnica), leídos en su apartado inicial | declaraciones y perfil del dataset | `INCONCLUSIVE`: «no se declaró…» |
| Auditabilidad | Que la auditoría sea trazable: huella del dataset (hash, filas, columnas), versión del código, parámetros y umbrales con su procedencia, identificador de la corrida. Fuente: Hoyos (registrar entradas, salidas, parámetros y versiones); Reglamento de IA, art. 12 (conservación de registros), apartado inicial | el propio estado y el repositorio | no falla: es determinista |
| Explicabilidad (propia) y confianza del usuario | Con un modelo y sus predicciones: importancia global de variables (SHAP), señal de que una variable sensible o un proxy domina, estabilidad de la explicación. Solo si la persona aporta un modelo | **modelo entrenado (opcional)** | `INCONCLUSIVE`: «no hay modelo; esta dimensión no se puede evaluar antes de entrenar» |

- **Contrato:** mismo `Finding`, con `dimension = "Explicabilidad de la IA (XAI)"` y `bias_type = null`.
- **Grafo:** rama paralela desde `context_agent`, que confluye en `root_orchestrator`, igual que privacidad.
- **Límite que debe declarar siempre:** una documentación completa no prueba que el modelo sea interpretable; y sin modelo, dos de los cuatro criterios quedan sin evaluar por construcción.
- **Pendiente de lectura:** SHAP y LIME (artículos originales), Gebru et al. se leyó en sesiones anteriores, y los artículos 11 a 13 del Reglamento de IA solo en su apartado inicial.

### 14.4 Dimensión gobernanza y gestión de riesgos: `governance_risk_agent`
Casi todos los criterios de Hoyos aquí son **organizacionales**: ni el CSV ni el código pueden verificarlos. El diseño es una **lista de verificación de declaraciones** (quién responde, qué políticas existen), con la misma regla del resto del sistema: lo que no se declara no se supone. **Comprueba que la declaración existe, no que sea verdad ni que se cumpla.**

| Criterio de Hoyos | Qué evalúa el agente | Origen de la información | Fuente |
|---|---|---|---|
| Rendición de cuentas | Que estén declarados los roles (responsable de los datos, responsable de las decisiones del modelo, revisión humana) | nuevas declaraciones de la persona | Hoyos; Reglamento de IA, art. 14 (supervisión humana), por leer |
| Cumplimiento normativo | Reutiliza la clasificación del uso de la Capa 1 y añade la lista de las prácticas del art. 10(2) y de las **condiciones a) a f) del art. 10(5)** declaradas | Capa 1 + declaraciones | Reglamento de IA, art. 10 (apartados 2 y 5 leídos) |
| Gestión de riesgos éticos | Consolida los hallazgos de la Capa 2 y la categoría de riesgo en un **registro de riesgos** (hallazgo → riesgo → acción recomendada) | `findings` y `context_analysis` | Hoyos; Reglamento de IA, art. 9 (apartado inicial) |
| Gestión de políticas | Que estén declaradas las políticas de uso, de supervisión humana y de respuesta a incidentes (hoy solo `organizational_values`) | nuevas declaraciones | Hoyos |
| Auditoría de IA | Registra que esta es una auditoría **técnica de datos**, si es interna o externa y su alcance | declaración + el propio sistema | Hoyos |

**Conexión con lo ya construido.** El orquestador raíz hoy *lista* las condiciones a–f del art. 10(5) como obligaciones de quien audita. Este agente las convertiría en una lista de verificación declarada, de modo que si el orquestador decide «conservar» el atributo protegido y las condiciones no están declaradas, el informe lo marca. Es la única regla de coordinación nueva con fuente.

**Límites:** no verifica cumplimiento legal ni que los roles existan; depende de que la persona declare; el registro de riesgos es una consolidación, no una evaluación de impacto ético.

### 14.5 Qué se hizo de lo diseñado y qué falta
| Cambio previsto | Estado |
|---|---|
| Dos nodos nuevos como ramas del grafo que confluyen en el orquestador raíz | **Hecho** (14.7); la gobernanza corre después de las demás ramas para armar el registro de riesgos |
| Campos de declaración nuevos (roles, políticas, condiciones del art. 10(5)) con validación | **Hecho** en `interfaz/chat/sesion.py` (el vocabulario vive en `esquemas/declaraciones.py`) |
| Tarjetas en la interfaz y formulario de declaraciones | **Hecho**, más un panel para conectar y desconectar los módulos |
| Ampliar `HoyosDimension` y vaciar `NOT_COVERED_DIMENSIONS` en la Capa 1 | **No hecho a propósito**: ampliarlo cambiaría el esquema de salida del modelo; se añadieron constantes aparte (`DIM_XAI`, `DIM_GOV`) y la declaración de cobertura de la Capa 1 menciona los módulos |
| Calcular el TCD del dictamen por criterios, y que el dictamen use los hallazgos de las cuatro dimensiones | **No hecho** (Capa 3 de otra autoría); la cobertura por criterios se calcula en el orquestador raíz |
| Explicabilidad con un modelo entrenado (SHAP, LIME) | **No hecho**: fuera de alcance |
| Validación de los módulos contra fuentes publicadas | **No hecha**: no hay referencia publicada para estos criterios |

### 14.6 Por qué el alcance es limitado
Explicabilidad necesita un modelo entrenado que esta herramienta, por su propósito, no tiene; gobernanza es en su mayoría declarativa y su valor depende de quién la use. Por eso se implementó solo lo que un CSV y las declaraciones permiten, sin simular lo demás. La explicabilidad real (SHAP, LIME) y la verificación de que las políticas se cumplan quedan como trabajo futuro con este diseño como punto de partida.

### 14.7 Lo que se implementó: módulos opcionales (conectar y desconectar)
**Dónde está el código:** `backend/capa2_verificadores/explicabilidad/`, `backend/capa2_verificadores/gobernanza/`, `backend/orquestador_raiz/cobertura.py` y `backend/nucleo/modulos.py`. Pruebas: `pruebas/capa2_verificadores/explicabilidad/`, `pruebas/capa2_verificadores/gobernanza/` y `pruebas/orquestador_raiz/test_modulos.py` (38 pruebas, herméticas).

**Cómo se conectan y desconectan** (de menor a mayor prioridad):
1. Por defecto están **conectados** los dos.
2. La variable de entorno `AUDIT_OPTIONAL_MODULES`: `all`, `none` o una lista (`explainability,governance`).
3. En cada corrida: el panel «Módulos opcionales» de la interfaz (`PUT /api/sessions/{id}/modules`), la opción `--disable` de `python -m backend.cli audit`, o el campo `optional_modules` del estado del grafo.

Desconectado, el nodo **no emite hallazgos** y el resto del sistema no se entera; el orquestador raíz lo registra («desconectado: sus criterios no se evaluaron») y la cobertura por criterio baja en consecuencia.

**Qué hace cada módulo**
- **`explainability_agent`:** (a) completitud de la documentación del dataset: cuatro secciones (motivación, composición, origen y recolección, limitaciones) a partir de lo declarado y del CSV; (b) registro de la auditoría: SHA-256 del archivo, filas, columnas, versión del código (git, o «no disponible») y los umbrales usados con su estado de respaldo; (c) confianza del usuario y explicabilidad propia: **no evaluables**, con el motivo (necesitan un modelo entrenado).
- **`governance_risk_agent`:** comprueba que existan `accountable_party`, `policies` (y `human_oversight`), `audit_scope` (interna o externa) y, si hay atributo protegido, que se hayan declarado las condiciones a) a f) del art. 10(5); consolida el registro de riesgos con los hallazgos con brecha de las demás ramas. Corre después de ellas.
- **Semántica del estado:** SUPPORTED = se observa la **brecha** (documentación incompleta o declaraciones que faltan); NOT_SUPPORTED = no se observa. La gobernanza nunca es INCONCLUSIVE: «falta una declaración» es una respuesta.
- **Declaraciones nuevas** (todas opcionales): `data_origin`, `known_limitations`, `accountable_party`, `human_oversight`, `policies`, `audit_scope` y `art10_5_conditions`. Por chat exigen cita literal; por formulario, no.
- **Con el orquestador raíz:** si decide «conservar» el atributo protegido y las condiciones del art. 10(5) no están declaradas, el resumen de la decisión las nombra; si el módulo de gobernanza está desconectado, no se sabe y se dice.
- **Cobertura por criterio** (`coordination_report.coverage`): de los 17 criterios de Hoyos, cuántos se evaluaron en la corrida. No reemplaza al TCD del dictamen.

**Límites que el sistema declara en cada hallazgo:** no explica modelos; comprueba que las declaraciones existan, no que sean ciertas ni que se cumplan; las cuatro secciones de documentación y los roles y políticas que se piden son criterio del autor; el art. 10(5) se usa por analogía. **No hay validación contra fuentes publicadas** para estos módulos: se prueban como código (38 pruebas), no contra una referencia.

**Efectos secundarios a tener en cuenta**
- La Capa 1 (de otra autoría) sigue sin analizar explicabilidad ni gobernanza: su vocabulario cerrado de hipótesis (`HoyosDimension`) sigue siendo sesgos y privacidad, y no lo ampliamos porque cambiaría el esquema de salida que se le pide al modelo y con ello lo ya medido. Lo que sí cambió (2026-10-26, `analizador.py`) es su declaración de cobertura: ahora dice que esas dos dimensiones solo tienen módulos opcionales en la Capa 2, de alcance limitado, en vez de darlas por simplemente no cubiertas. Con los módulos conectados, el informe muestra hallazgos de esas dimensiones junto a esa declaración.
- El **estado global** del dictamen (Capa 3) no se calcula con los hallazgos de los módulos ni con los de sesgos y privacidad; desde el 2026-10-26 el dictamen **los contrasta** con su estado y señala discrepancias (ver 14.8), sin cambiar el estado.
- Las pruebas del núcleo (`test_bias_orchestrator.py`) desconectan los módulos con `AUDIT_OPTIONAL_MODULES=none` para seguir probando solo sesgos y privacidad.

### 14.8 Mejoras posteriores (2026-10-26): cronómetro, contraste del dictamen, plan previo e informe exportable
Cuatro piezas que cierran huecos que el diseño tenía declarados. Ninguna cambia lo que calculan los verificadores (se comprobó con la salida completa de todos ellos antes y después).

| Pieza | Qué hace | Dónde |
|---|---|---|
| **Cronómetro de nodos** | Mide cuánto tarda cada nodo y separa el tiempo de la Capa 1 (modelo de lenguaje) del de los verificadores deterministas. Permite hablar de latencia por componente; **no** sustituye la comparación con una auditoría manual. Los nodos corren en paralelo: la suma no es la duración total | `grafo/cronometro.py`; el informe muestra «Tiempos de ejecución por nodo» |
| **Contraste del dictamen con los hallazgos** | El dictamen recibe los hallazgos de los verificadores y los contrasta con su estado: alerta si es APROBADO con una brecha observada, o REPROBADO sin ninguna. **No cambia el estado** (se preserva lo ya validado); los módulos opcionales no cuentan como brecha de datos. Las dos reglas de alerta son criterio de la autora | `capa3_dictamen/evaluador_dictamen.py` (`evaluar_consistencia`); campo `consistencia_con_hallazgos` |
| **Segunda lectura del TCD** | Junto al TCD por dimensiones (2 de 4 = 50 %), el dictamen incluye la proporción de criterios de Hoyos evaluados (con parciales y solo completos), tomada de la cobertura que ya calcula el orquestador raíz. **Cuál adoptar lo decide el director** | campo `tcd_por_criterios` |
| **Plan previo de la auditoría** | Antes de ejecutar, dice para cada verificador si está lista, limitada, bloqueada, desconectada o depende del modelo, y **qué declaración falta**. Es una anticipación: todos los agentes siguen corriendo y explicando por qué no pueden. Una prueba comprueba que el plan no se desfasa de las declaraciones que cada agente lee (encontró un hueco real al escribirlo) | `orquestador_raiz/planificador.py`; panel «Qué se puede evaluar con lo declarado»; `GET /api/sessions/{id}/audit-plan` |
| **Informe completo exportable** | Markdown autocontenido con declaraciones, dictamen, coordinación, plan, cada hallazgo con sus límites y la procedencia de sus umbrales, y tiempos. Solo reordena lo que ya tiene el informe | `interfaz/exportar_informe.py`; botón de la interfaz; `GET /api/sessions/{id}/report.md`; `--informe-md` en la línea de comandos |

**Qué esto NO es.** El plan previo no es la «planificación dinámica» de la propuesta en sentido fuerte: no decide qué agentes corren según el caso (el flujo del grafo sigue siendo fijo; solo el orden de las comprobaciones de sesgos depende de la Capa 1). Anticipa y explica. La Capa 3 es de otra autoría: estos cambios son aditivos (campos opcionales, sin alterar el cálculo del estado, el ICA ni el datasheet).

### 14.9 Módulo de mitigación: reponderación (2026-10-26)
La dimensión de Hoyos se llama «detección y mitigación de sesgos». El sistema detectaba y no proponía nada; se agregó un tercer módulo opcional (`mitigation`, `MITIGATION_AGENT`) de **alcance limitado y declarado**.

- **Qué hace.** Si el agente de disparidad encuentra una brecha, calcula pesos por cada combinación (grupo, resultado), `w(g, y) = n_g · n_y / (N · n_gy)`, para usar al entrenar. Con esos pesos la tasa favorable ponderada es la misma en todos los grupos (la global). Informa el rango de pesos y el tamaño efectivo de la muestra (cuánta información se pierde). Usa el hallazgo del agente de disparidad (mismo umbral, mismos grupos y misma medición), de modo que las dos cifras no pueden contradecirse.
- **Qué no hace.** No cambia los datos, no entrena ningún modelo y **no mide cuánto mejora la equidad de un modelo**: que las tasas ponderadas queden iguales es cierto por construcción y no prueba que un modelo entrenado con ellos sea justo. Solo trata un atributo protegido y un resultado binario; no corrige variables proxy ni errores de medición de Y (sesgo de encuadre). Las otras dos familias (durante y después del entrenamiento) necesitan un modelo y no se implementan.
- **Fuentes.** La técnica la describe Bellamy et al. (2018, arXiv:1810.01943, §8.2; leída): «Reweighing (Kamiran & Calders, 2012) generates weights for the training examples in each (group, label) combination differently to ensure fairness before classification». Hoyos (2025) dice que a veces hay que «ajustar los datos de entrenamiento mediante técnicas de re-muestreo o ponderación». **El artículo original de Kamiran y Calders (2012) no se leyó**: no se cita como respaldo de la fórmula, que es la definición de independencia estadística y se comprueba con una prueba. El tamaño efectivo de muestra (Σw)²/Σw² es una fórmula estándar sin fuente leída. Ver `nucleo/procedencia.py`.
- **Dónde está.** `herramientas/calculo_mitigacion.py` (cálculo), `capa2_verificadores/sesgos/mitigacion/` (verificador y nodo), tarjeta «Mitigación sugerida» en el informe y tabla de pesos en el informe en Markdown.
- **Lee la disparidad condicionada.** Corre después del consolidador de sesgos: si la brecha desaparece al controlar por los factores legítimos que declaró quien audita (caso Berkeley), antepone una advertencia y lo registra en `explained_by_legitimate_factors`, porque reponderar eliminaría también una diferencia que esos factores explican.
- **Cómo quitarlo.** Se desconecta en el panel «Módulos opcionales», con `--disable mitigation` o con `AUDIT_OPTIONAL_MODULES`. No cuenta en el contraste del dictamen con los hallazgos, ni en el registro de riesgos, ni en las dimensiones del orquestador raíz.
- **No cambia las cifras ya validadas.** No se tocó la cobertura por criterios de Hoyos: «Reducción de prejuicios» sigue como estaba en la tabla de la sección 14.2 y el TCD por criterios no cambia. Si el director acepta este módulo, queda por decidir si ese criterio pasa a contarse.
- **Validación.** Pruebas con conteos conocidos (la fórmula, las tasas ponderadas iguales, los pesos suman N, grupos sin un resultado). Sin validación publicada.

### 14.10 Módulos de privacidad: sensibilidad, diversidad-l y simulación de anonimización (2026-10-27)
Tres módulos opcionales nuevos de la dimensión «Privacidad diferencial y anonimización» (`qi_sensitivity`, `l_diversity`, `anonymization_simulation`; agentes `QI_SENSITIVITY_AGENT`, `L_DIVERSITY_AGENT`, `ANONYMIZATION_SIMULATION_AGENT`). Son deterministas (no usan el modelo de lenguaje) y corren en paralelo con la reidentificación. Cálculo en `herramientas/calculo_privacidad.py`; verificadores y nodos en `capa2_verificadores/privacidad/{sensibilidad_qi,diversidad_l,simulacion_anonimizacion}/`.

- **Sensibilidad a los cuasi-identificadores.** Recalcula k quitando de a uno los cuasi-identificadores declarados. Existe porque el k depende de qué columnas se declaran y el dictamen WP216 (Grupo del Artículo 29, 2014, §3.2.1.2) señala como error frecuente «subir k reduciendo los cuasi-identificadores». Estado: respaldado si hay riesgo (k menor que el umbral) y quitar **una sola** columna basta para cumplirlo; no respaldado si ya cumple o si ninguna columna sola alcanza. **No detecta los que no se declararon.** Sin umbral nuevo: usa el k de quien audita.
- **Diversidad-l.** Para cada clase de equivalencia mide los valores distintos del atributo sensible y la ℓ efectiva por entropía (definición 4.1 de Machanavajjhala et al., 2007: exp(H) ≥ ℓ). **El veredicto usa los valores distintos** en las clases de dos o más registros (el principio de ℓ-diversidad, con ℓ ≥ 2); la entropía solo se informa, porque contar valores distintos es necesario pero no suficiente y, con la entropía como veredicto, casi todo grupo con tasas desiguales fallaría. Las clases de un solo registro se cuentan aparte: las mide el k-anonimato. Pide la declaración `privacy_sensitive_attribute` (lo que no debería poder deducirse; **no es el atributo protegido de los sesgos**); sin ella, no concluyente. Tampoco trata atributos sensibles continuos (numéricos con más de 20 valores distintos): los deja fuera el propio artículo.
- **Simulación de anonimización.** Calcula, sin tocar los datos, qué k se alcanzaría (a) suprimiendo los registros de las clases menores que k, (b) agrupando las columnas numéricas en rangos de igual ancho, o (c) ambas cosas, y cuántos registros se suprimirían. Generalización y supresión son las operaciones de Sweeney (2002, «Achieving k-anonymity privacy protection using generalization and suppression») y de NIST SP 800-188. **Sweeney define la generalización con una jerarquía por atributo y la métrica de precisión Prec la necesita; aquí no hay jerarquías**, así que el número de rangos (`generalization_bins`, 5 por defecto) es criterio de la autora y el costo se informa como registros suprimidos y valores distintos que quedan. Suprimir clases pequeñas puede quitar de forma desproporcionada a los grupos pequeños (advertencia de la autora, sin fuente).
- **Declaraciones nuevas** (todas opcionales): `privacy_sensitive_attribute` (columna), `l_threshold` (entero ≥ 2, por defecto 2) y `generalization_bins` (entero ≥ 2, por defecto 5). Un valor inválido se reporta como no concluyente con el motivo; nunca se ignora. El atributo sensible no puede ser también un cuasi-identificador.
- **Qué no cambia.** Como la mitigación, los tres quedan fuera del dictamen, del ICA, del TCD, del contraste con los hallazgos, de las filas de dimensión del orquestador raíz, de la cobertura de Hoyos y del registro de riesgos (lista central `MODULE_AGENTS_IN_CORE_DIMENSION` en `nucleo/modulos.py`). Una prueba lo verifica en el grafo y una corrida con el modelo sobre COMPAS dio el mismo dictamen, ICA, TCD y cobertura con ellos conectados. **La cobertura por criterios no cambia**: los criterios que tocan (protección de la privacidad, anonimización, no reidentificación) siguen como «Parcial» o «Implementado» según la tabla de 14.2; si pasan a otro nivel lo deciden la autora y el director.
- **Fuentes** (todas leídas en parte; detalle en `evaluacion/REFERENCIAS.md`): Machanavajjhala et al. (ACM TKDD 1(1), 2007), Sweeney (IJUFKS 10(5), 2002, pp. 557–570 y 571–588), Article 29 Data Protection Working Party (WP216, 2014), NIST SP 800-188 (2023) y Dankar et al. (2012) para el límite de la unicidad en la población. Cada elemento con su respaldo en `nucleo/procedencia.py`.
- **Qué no se hizo.** La t-cercanía, la estimación de unicidad en la población, la ℓ-diversidad con varios atributos sensibles y los atributos sensibles continuos. Sin validación publicada.
- **Cómo quitarlos.** En el panel «Módulos opcionales», con `--disable qi_sensitivity l_diversity anonymization_simulation` o con `AUDIT_OPTIONAL_MODULES`.
