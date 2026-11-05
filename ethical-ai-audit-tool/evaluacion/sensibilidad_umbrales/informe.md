# Análisis de sensibilidad de umbrales — informe

**Fecha:** 2026-10-25 · **Plan (fijado antes de ejecutar):** `plan.md` · **Código:** `utilidades/sensibilidad_umbrales.py` y `sensibilidad_umbrales_ext.py` · **Resultados crudos:** `resultados.json` y `resultados_ext.json` · **Código evaluado:** commit `0a372c9`

## 1. Qué se hizo y qué no
Varios umbrales de la Capa 2 son criterio del autor o convención sin fuente (`backend/nucleo/procedencia.py`). Este análisis **no les da fuente**: mide **de qué umbrales dependen las conclusiones**. Se movió cada umbral dentro de una banda y se registró si el estado del hallazgo (SUPPORTED, NOT_SUPPORTED, INCONCLUSIVE) cambiaba. **Ningún umbral se cambió por lo que salió.**

Datos: los 11 hallazgos de las validaciones con auditorías publicadas (datos reales) y datos sintéticos con la verdad sembrada para faltantes y para la condicionada (no independientes). Dos enmiendas posteriores al plan, ambas en `plan.md`: un detector erróneo en la parte D (corregido y repetido) y una extensión con efectos débiles que no estaba planeada.

## 2. Resultados por umbral

### 2.1 Razón de tasas (0,8; banda 0,7 a 0,9)
El estado de un hallazgo cambia exactamente cuando el umbral cruza la razón observada, así que el **umbral crítico de cada hallazgo es su razón observada**.

| Hallazgo | Razón observada | Estado actual | ¿Cambia entre 0,7 y 0,9? |
|---|---|---|---|
| COMPAS · errores (oportunidad / FPR) | 0,721 / 0,586 | SUPPORTED | no |
| COMPAS · disparidad (todas las razas) | 0,521 | SUPPORTED | no |
| Berkeley · disparidad | 0,682 | SUPPORTED | no (cambia a 0,6) |
| Berkeley · condicionada por departamento | 1,051 | NOT_SUPPORTED | no |
| Dutch · disparidad | 0,523 | SUPPORTED | no |
| Dutch · condicionada | 0,644 | SUPPORTED | no (cambia a 0,6) |
| Credit Card · disparidad por sexo | 0,957 | NOT_SUPPORTED | no |
| Communities · disparidad | 0,896 | NOT_SUPPORTED | **sí**: SUPPORTED con 0,9 |
| Ricci · disparidad | 0,498 | SUPPORTED | no |
| Bank · condicionada, estado civil | 0,779 | SUPPORTED | **sí**: NOT_SUPPORTED con 0,75 o menos |
| Bank · condicionada, edad | 0,532 | SUPPORTED | no |

**9 de 11 hallazgos son robustos en la banda; 2 son frágiles** y los dos tienen la razón observada a menos de 0,05 del umbral. **Consecuencia para la validación:** el fallo de Bank Marketing (enmienda 3 de `criterios.md`) es sólido para la **edad** (razón 0,53) pero **frágil para el estado civil** (0,779; con un umbral de 0,75 el criterio habría cumplido). Esa mitad del fallo depende de una convención.

**Lectura general:** un hallazgo cuya razón queda cerca del umbral es una decisión del umbral, no del dato. Hoy el sistema no avisa de eso.

### 2.2 Mínimo de casos por grupo (30; banda 10 a 300)
Solo cambia **un** hallazgo: Ricci pasa de SUPPORTED (con 10 y 30) a INCONCLUSIVE (con 100 y 300), porque el grupo menor tiene 50 casos. Los otros diez no cambian. Entre 10 y 30 no cambia ninguno. **El valor 30 no es decisivo en estos datos; importa solo con grupos de entre 30 y 100 casos**, y en ese caso el efecto es hacia lo conservador (INCONCLUSIVE), no hacia un falso positivo.

### 2.3 Filas por parámetro (10; banda 5 a 20), condicionada
**Ningún** hallazgo cambia (los cuatro condicionados).

### 2.4 Avisos de la disparidad de errores
- **Aviso de prevalencias** (0,05; banda 0,02 a 0,10): se muestra en COMPAS con los tres valores. **Cobertura limitada:** la brecha real de COMPAS (0,12) supera toda la banda, así que no se probó la frontera.
- **Aviso de etiquetas selectivas** (0,20; banda 0,10 a 0,30), con la brecha de faltantes sembrada sobre COMPAS (**parte D corregida**):

| Brecha medida | Umbral 0,10 | Umbral 0,20 | Umbral 0,30 |
|---|---|---|---|
| 0,046 | no | no | no |
| 0,150 | **sí** | no | no |
| 0,245 | sí | **sí** | no |
| 0,354 | sí | sí | sí |

Este es un umbral que **decide cuándo aparece el aviso**: con 0,20, una brecha de 15 puntos entre decisiones no lo activa. Es el umbral con efecto directo y sin fuente.

### 2.5 Faltantes: razón 1,25, AUC 0,60 y mínimo 50 (datos sintéticos, 20 semillas)
- **Mecanismos fuertes** (15 % contra 40 %, y dependencia de una variable): detección de 1,00 con todas las configuraciones. **No discriminan** (por eso se añadió la extensión de abajo).
- **Falsas alarmas** (faltantes al azar o sin diferencia): **0** con razón 1,25 o 1,50; **10 a 15 %** con razón 1,10.
- **Mínimo de casos (30, 50, 100):** sin efecto en estos datos de 3 000 filas (no se probó con pocas filas).
- **Efectos débiles (extensión, no planeada; A siempre 20 % de faltantes):**

| Faltantes en B (razón real) | Razón 1,10 | Razón 1,25 (actual) | Razón 1,50 |
|---|---|---|---|
| 20 % (1,00, sin efecto) | 0,10 (falsa alarma) | 0,00 | 0,00 |
| 25 % (1,25) | 0,75 | **0,50** | 0,00 a 0,15 |
| 30 % (1,50) | 1,00 | 1,00 | 0,45 a 0,80 |
| 35 % (1,75) | 1,00 | 1,00 | 0,95 a 1,00 |

(Con razón 1,50 el rango depende del AUC: 0,55 detecta más; 0,60 y 0,65 dan lo mismo. Con 1,10 y 1,25 el AUC no cambia nada.) **La razón es el umbral que importa; el AUC casi no.** Con el valor actual (1,25) el verificador detecta de forma fiable una diferencia de 1,5 veces y pierde la mitad de las de 1,25.

### 2.6 Condicionada con efecto sembrado (parte F)
Con un efecto directo sembrado, la razón estandarizada que mide el verificador sale **entre 0,015 y 0,025 por debajo de la razón verdadera** (verdad 0,805 contra medida 0,791; 0,716 contra 0,695; 0,594 contra 0,569). Por eso un efecto sembrado de −0,4 en log-odds (razón verdadera 0,805, por encima de 0,8) se declara SUPPORTED con el umbral 0,8. **No investigué la causa** (puede ser la población de estandarización o el estimador). Es coherente con 2.1: cerca del umbral, la decisión es un cara o cruz.

## 3. Qué se puede afirmar y qué no
**Se puede:**
- 9 de 11 conclusiones sobre datos reales no cambian si la razón de 0,8 se mueve entre 0,7 y 0,9; las dos que cambian estaban a menos de 0,05 del umbral.
- El mínimo de 30 casos y las filas por parámetro casi no condicionan estas conclusiones.
- Lo que sí tiene efecto directo y sin fuente: el umbral de 0,20 de las etiquetas selectivas y la razón de 1,25 de faltantes.

**No se puede:**
- Decir que un umbral «es correcto»: solo se muestra de qué conclusiones depende.
- Generalizar más allá de estos 11 hallazgos y de datos sintéticos de dos mecanismos: la cobertura de los avisos y de los mínimos es limitada (2.4 y 2.5).

## 4. Qué cambia en la tesis y en el sistema
- **En la tesis:** los umbrales sin fuente se declaran como convención con este análisis de sensibilidad como respaldo parcial, y se dice cuáles condicionan conclusiones (razón de 0,8 cerca del umbral, 0,20 de etiquetas selectivas, 1,25 de faltantes).
- **Posible mejora del sistema (no hecha, requiere decisión):** que un hallazgo marque «cerca del umbral» cuando su razón está a menos de 0,05 del umbral (2.1), y que el aviso de etiquetas selectivas muestre la brecha aunque no alcance el umbral. Es un cambio de comportamiento: se haría como enmienda con fecha.
- **Sigue pendiente de otra fuente:** las listas de nombres de identificadores, el IDC de la Capa 1 y el diseño del prompt (no numéricos; fuera de este análisis).

## 5. Cómo repetirlo
```
python utilidades/sensibilidad_umbrales.py       # ~17 minutos
python utilidades/sensibilidad_umbrales_ext.py   # ~10 minutos
```
