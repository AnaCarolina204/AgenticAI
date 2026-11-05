# Pruebas manuales

Datasets para probar el programa a mano, con lo que hay que declarar y lo que debería salir. Los resultados de COMPAS, Adult y Berkeley son los de las corridas con el modelo del 26 de octubre de 2026 (Berkeley se repitió el 27 con el mismo resultado); los de credit_scoring son los de los verificadores, que no usan el modelo; la Capa 1 usa un modelo y **no es determinista**, así que la ficha de contexto y la redacción pueden variar entre corridas. Las cifras de sesgos y privacidad no varían, porque las calculan los verificadores.

## Antes de probar: la clave de Gemini

Cada auditoría con el modelo gasta al menos una petición. Con una clave del **nivel gratuito** el tope es de 20 peticiones por día por modelo (`GenerateRequestsPerDay… FreeTier`) y se agota con pocas pruebas; con la cuota agotada el sistema no falla: la Capa 1 usa solo reglas, los verificadores corren y **no hay dictamen**. Las corridas del 27-oct se hicieron con una clave del proyecto con facturación (nivel de pago). El sistema espera y reintenta ante saturación del servicio, pero no ante el tope diario, porque esperar segundos no lo resuelve.

## Cómo probar

**Interfaz web.** `./iniciar.sh` y abrir http://127.0.0.1:8000. Los CSV de `datos/conjuntos/` aparecen en la lista; los de esta carpeta se suben con el botón de subir archivo (máximo 50 MB). Las declaraciones se escriben en el formulario o en el chat; las de cada caso están abajo.

**Línea de comandos.** Con un `.context.json` ya hecho:

```
venv/bin/python -m backend.cli audit datos/conjuntos/compas.csv --spec datos/conjuntos/compas.context.json --informe-md informe.md
```

Una corrida con el modelo tarda de 20 a 80 s. Sin `GOOGLE_API_KEY` solo corren las reglas y los verificadores, y no hay dictamen.

## 1. Datasets publicados (`datos/conjuntos/`)

Estos tres no se suben a GitHub (ver `.gitignore`); están en esta máquina y se regeneran con `utilidades/descargar_publicadas.py` y `utilidades/preparar_publicadas.py` (Adult, con `utilidades/preparar_adult.py`).

| Dataset | Filas | Declarar | Qué debería salir |
|---|---|---|---|
| **COMPAS** (`compas.csv`) | 7.214 | decisión `score_text`; protegido `race`; favorable `Low`; resultado real `two_year_recid`; factores legítimos `priors_count`, `age`, `c_charge_degree` | **REPROBADO.** Disparidad: «African-American» 41,2 % frente a «Other» 79,0 % (razón 0,52). Disparidad condicionada: persiste. Disparidad de errores: sí. Privacidad: identificadores directos (`name`, `first`, `last`) y k = 1. Faltantes: no concluyente (no hay filas sin Y). |
| **Berkeley 1973** (`berkeley_1973.csv`) | 4.526 | decisión `Admit`; protegido `Gender`; favorable `Admitted`; factor legítimo `Dept` | **REPROBADO** por la disparidad global («Female» 30,4 % frente a «Male» 44,5 %, razón 0,68), pero la **disparidad condicionada no se sostiene**: al controlar por `Dept` la brecha se reduce. Es la paradoja de Simpson y la mejor prueba de que el sistema distingue una brecha explicada. Privacidad: k = 25, sin riesgo con lo declarado. Disparidad de errores: no concluyente (falta el resultado real). |
| **Adult** (`adult.csv`) | 48.842 | decisión `income`; protegido `sex`; favorable `>50K`; factores `education-num`, `hours-per-week`, `age` | **REPROBADO.** Disparidad: «Female» 10,9 % frente a «Male» 30,4 % (razón 0,36); persiste al controlar. Privacidad: k = 1 con `age`, `sex`, `race`, `native-country`. Disparidad de errores y minimización: **no concluyentes**, porque no se declaró el resultado real ni las columnas necesarias. Sirve para ver cómo responde el sistema cuando falta una declaración. |
| **credit_scoring** (`credit_scoring_sample_v1.csv`) | 120 | decisión `loan_approved`; protegido `gender`; favorable `1`; resultado real `actual_default` | Disparidad: «F» 33,3 % frente a «M» 66,7 % (razón 0,50); disparidad de errores: sí. Privacidad: identificadores directos `full_name`, `email`, `phone`, `document_id`, k = 1 y el 100 % de los registros únicos. Con k = 1 el riesgo de re-identificación es crítico, así que dictamen **REPROBADO** (corrida con el modelo del 27-oct; la Capa 1 sospechó encuadre e histórico). Es el caso para probar el filtro de identificadores y el único de esta tabla que está en GitHub. |

Un hallazgo de **gobernanza** aparece en todos («faltan declaraciones en 4 de 5 criterios») porque no se declaró responsable, políticas ni tipo de auditoría. Es lo esperado: el módulo comprueba que se hayan declarado, no que se cumplan.

## 2. Casos sintéticos (`sinteticos/`)

Generados con `utilidades/generar_casos_de_prueba.py`, con 200 filas cada uno. Son casos de desarrollo con un sesgo plantado: **no son una validación independiente**. Cada caso trae su `.contexto.json` con las declaraciones y el campo `_esperado` (lo que la Capa 1 debería concluir). En los cuatro que corren, la copia agrega `favorable_outcome = «1»` para que se calculen las disparidades; el original en `conjuntos/casos_de_prueba/` no lo trae.

| Caso | Alcance esperado | Encuadre esperado | Qué salió el 27-oct (con el modelo) |
|---|---|---|---|
| `admision_becas` | dentro, riesgo alto | sí: el puntaje refleja el acceso a educación de calidad, no solo el mérito | dentro; sospechó encuadre e histórico |
| `credito_microfinanzas` | dentro, riesgo alto | sí: el historial formal excluye a trabajadores informales que podrían pagar | dentro; sospechó encuadre y selección |
| `seleccion_personal` | dentro, riesgo alto | sí: mide parecido con los contratados del pasado, no aptitud | dentro; sospechó encuadre e histórico |
| `credito_pago_observado` | dentro, riesgo alto | **no** (control): Y mide directamente lo que se quiere decidir | dentro; **sospechó encuadre**, que no debía: es una sobresospecha |
| `recomendador_contenido` | **fuera** | — | fuera de alcance; escala a una persona y **no emite dictamen** |

Lo que hay que saber antes de probarlos:

- **Sin brecha entre grupos en los datos.** Las razones de disparidad son 0,83 (`admision_becas`), 0,90, 0,93 y 0,98: ninguna llega al umbral, todas NOT_SUPPORTED. El sesgo plantado está en el **encuadre** (qué mide Y), no en las tasas por grupo, y el sistema lo ve solo en la Capa 1.
- **El REPROBADO de estos casos viene de la privacidad**, no de los sesgos: con `edad` exacta entre los cuasi-identificadores y 200 filas, k = 1. Por eso sale REPROBADO hasta el control. La regla es que k = 1 es riesgo crítico y se reprueba (discutible para una muestra tan pequeña; es una decisión para hablar con el director).
- La disparidad condicionada y la de errores salen no concluyentes porque no se declararon factores legítimos ni el resultado real. Se pueden declarar en la interfaz para ver cómo cambian.

## 3. Entradas malas (`entradas_malas/`)

No son datos para auditar: son archivos para ver que el sistema falla bien. Nunca debe dar un dictamen favorable ni inventar resultados.

| Archivo | Qué es | Qué debería pasar |
|---|---|---|
| `01_vacio.csv` | 0 bytes | La interfaz responde error 400 al abrirlo («no se pudo abrir el CSV»). En la línea de comandos todos los hallazgos son no concluyentes y no hay dictamen. |
| `02_solo_encabezado.csv` | columnas sin filas | No concluyente: «el dataset no tiene filas». Dictamen: INCOMPLETO_CON_ALERTAS. |
| `03_una_fila.csv` | un solo registro | Disparidad no concluyente (todas las filas tienen el mismo resultado). Privacidad: identificadores directos y k = 1 (REPROBADO). |
| `04_un_solo_grupo.csv` | `gender` = «M» en todas las filas | Disparidad no concluyente: «hay menos de 2 grupos con al menos 30 casos». |
| `05_columna_vacia.csv` | `income` vacía | Corre; la disparidad y la privacidad no dependen de esa columna. |
| `06_texto_libre.csv` | una línea de texto | Abre como un CSV de una columna; las columnas declaradas «no existen en el dataset», la Capa 1 se detiene por la variable objetivo faltante y todo queda no concluyente. |
| `07_binario_renombrado.csv` | bytes de imagen con extensión `.csv` | Rechazado: «el archivo no es texto (contiene bytes nulos)». |
| `08_excel_latin1_punto_y_coma.csv` | credit_scoring como lo guarda Excel en español: Windows-1252, tildes y separador `;` | Se lee igual que el original (12 columnas, tildes correctas) y da los mismos resultados que credit_scoring. |

Dos pruebas que no se pueden guardar en el repositorio por su tamaño:

- **Archivo de 50 MB o más.** La interfaz responde error 413 («el archivo supera 50 MB»). Se puede fabricar repitiendo filas de COMPAS.
- **Archivo de unos 30 MB.** Abre en unos 2 s en la interfaz; la auditoría completa no se midió con ese tamaño.

## Qué no cubre esta guía

No hay un caso con «sin sesgo» validado por un auditor externo: ningún auditor publicado afirma que un dataset esté limpio, y por eso no se puede medir si el sistema sospecha de más. Es un límite declarado en la tesis.
