# Segmentación de países productores de café con K-Means

**Informe técnico-ejecutivo** · Datos al 17 de diciembre de 2026 · Fuentes: FAOSTAT (vía Our World in Data) y USDA FAS PSD

---

## Resumen ejecutivo

**Problema.** Un programa que verifica prácticas sostenibles en café necesita decidir dónde concentrar su esfuerzo y con qué países comparar a los suyos. Sin una tipología, todos los países se tratan igual o se ordenan solo por tamaño. Este estudio agrupa a **31 países productores** (de 116 en la base) según siete rasgos de su mercado: escala, rendimiento, crecimiento, variabilidad, orientación exportadora, proporción de arábica y peso del consumo interno.

**Hallazgo central.** Hay tres perfiles. El que más se distingue es el de los **países que consumen casi todo lo que producen** (exportan una mediana de 12 %, frente a 93-95 % en los demás). El resto se reparte por escala: **13 exportadores de mayor escala**, que concentran el 90,5 % de la producción del conjunto, y **12 exportadores de menor escala**, cuya producción mediana retrocede −1,8 % al año. Colombia, Honduras, Guatemala y Perú (países de interés del programa) caen juntos en el primero, y ese resultado no depende de ellos: al reentrenar sin los cuatro, la solución no cambia (ARI = 1,000).

**Qué tan firme es.** La separación es **débil**: silueta de 0,18 (por debajo de 0,25 se considera que no hay estructura sustancial), y la solución cambia según la inicialización y la muestra. Sirve como **mapa de trabajo** para priorizar y plantear hipótesis, no como clasificación definitiva. Los países en la frontera (9 de 31 con estabilidad inferior a 0,70) deben tratarse como dudosos.

| Segmento | n (% de países) | Perfil breve | Acción recomendada (hipótesis a validar) | KPI principal |
|---|---|---|---|---|
| **Exportadores de mayor escala** | 13 (41,9 %) | Mediana de 364.126 t; 93 % exportado; crecimiento +2,6 % anual; incluye COL, HND, GTM, PER | Usarlos como grupo de referencia y mantener monitoreo regular, porque cubren el 90,5 % de la producción | % de la producción del segmento cubierta por la muestra de verificación |
| **Exportadores de menor escala** | 12 (38,7 %) | Mediana de 45.988 t; 95 % exportado; producción en retroceso (−1,8 % anual); rendimiento 0,46 t/ha | Investigar por qué retroceden antes de ampliar cobertura; revisar la frontera con el segmento grande | Variación anual de la producción a 5 años |
| **Orientados al consumo interno** | 6 (19,4 %) | Mediana de 52.009 t; 12 % exportado; consumo interno equivale al 95 % de lo producido | No compararlos con exportadores: usar indicadores propios del mercado interno | Exportado / producido y consumo interno / producido |

*Lectura: el esfuerzo y el valor no se reparten como el número de países. El segmento más pequeño en producción (3,0 %) es el más distinto en comportamiento; el más grande (90,5 %) es donde están los países de interés, con alta estabilidad.*

**Lo que falta para priorizar por valor económico.** El análisis no incluye precios, ingresos, número de productores, superficie por productor ni costos de verificación. Por eso la priorización de la sección 5 es cualitativa. Tampoco hay una variable externa para validar los segmentos (anexo D).

---

## 1. Introducción

**Contexto.** La base es el *mart* de países `v_mart_pais_features`, construido en la fase 2 del proyecto con datos oficiales de producción y rendimiento (FAOSTAT) y de oferta y demanda (USDA PSD). Tiene **116 países, una fila por país**, con una ventana de 5 años que termina en 2024 (último año con datos FAO).

**Objetivo.** Identificar tipos de país productor para (a) elegir con qué países comparar a los de interés del programa y (b) orientar dónde concentrar esfuerzo de monitoreo.

**Mapa del informe.** La sección 2 describe y prepara los datos; la 3 explica el método y qué tan sólido es; la 4 presenta los segmentos; la 5 traduce a acciones; el anexo reúne los detalles técnicos.

**Reproducibilidad.** Todo se genera con código versionado en https://github.com/JoseRomo16/coffe-analytics:

| Qué | Dónde |
|---|---|
| Filtros, transformaciones y escalado | `fase3_segmentacion/seg/preparacion.py` |
| K-means, estabilidad, Ward, sensibilidad | `fase3_segmentacion/seg/modelo.py` |
| Ejecución y gráficos | `fase3_segmentacion/run_segmentacion.py`, `seg/graficos.py` |
| Análisis de este informe (VIF, GMM, DBSCAN, pruebas, reglas, robustez) | `fase3_segmentacion/analisis_informe.py` |
| Resultados | `fase3_segmentacion/outputs/` y `outputs/informe/` |

---

## 2. Análisis exploratorio y preprocesamiento

### 2.1 Granularidad y calidad
- **Unidad de análisis:** país. **Periodo:** media de 2020-2024 (el crecimiento compara con 2010-2014). 116 filas y **0 códigos ISO3 duplicados**.
- **Nulos.** 37 países no tienen producción FAO en la ventana y 76 no tienen razones USDA (un país puede estar en uno y no en el otro). Entre los países con producción ≥ 10.000 t solo faltan los datos USDA de cuatro: **CAF, MWI, TLS y YEM**, que quedan fuera del modelo. Se podrían imputar, pero con 31 puntos la imputación distorsionaría más de lo que aporta.

| Variable | Nulos de 116 países | Nulos entre los países con producción ≥ 10.000 t |
|---|---|---|
| Producción media 5 años (t) | 37 | 0 |
| Rendimiento (t/ha) | 37 | 0 |
| Crecimiento anual 10 años | 39 | 0 |
| Variabilidad (coef. de variación) | 37 | 0 |
| Exportado / producido | 76 | 4 |
| Proporción arábica | 76 | 4 |
| Consumo interno / producido | 76 | 4 |

*Lectura: casi todos los nulos desaparecen al exigir una producción mínima; el único hueco que importa es USDA en 4 países.*

- **Embudo de selección (116 países):** 43 con producción media inferior a 10.000 t, 38 con menos de 3 años de producción FAO y 4 sin datos USDA → **31 segmentados**. Cada excluido queda registrado con su motivo en `segmentacion_paises.csv`.

### 2.2 Variables que entran al clustering y variables que no

| Entra (7) | Transformación |
|---|---|
| Producción media 5 años | log10 |
| Rendimiento (t/ha) | log10 |
| Crecimiento anual compuesto a 10 años | ninguna |
| Variabilidad de la producción (coef. de variación a 10 años) | ninguna |
| Exportado / producido | recorte a [0, 1] |
| Proporción de arábica | ninguna |
| Consumo interno / producido | log1p |

Todas se **estandarizan** (z-score) antes de ajustar, porque K-means mide distancias.

**Quedan fuera** (solo descriptivas): el área cosechada, la participación mundial y las existencias.
- *Área:* correlaciona **0,87** con la producción (en logaritmos). Con ambas, el VIF de la producción sería de **7.294** (el umbral habitual de alarma es 5 a 10): el tamaño contaría doble.
- *Participación mundial:* es la producción dividida por un total, y repetiría el tamaño.
- *Existencias:* aportan ruido (cocientes inestables en países pequeños).

| Variable | VIF, modelo de 7 variables | VIF si se agrega el área |
|---|---|---|
| Producción media 5 años (t) | 1,46 | 7.294,1 |
| Rendimiento (t/ha) | 1,40 | 1.843,7 |
| Crecimiento anual 10 años | 1,39 | 1,4 |
| Variabilidad (coef. de variación) | 1,43 | 1,6 |
| Exportado / producido | 2,00 | 2,1 |
| Proporción arábica | 1,28 | 1,3 |
| Consumo interno / producido | 2,42 | 2,4 |
| Área cosechada (log10), excluida | — | 6.124,4 |

*Lectura: con las siete variables elegidas el VIF máximo es 2,42, sin colinealidad problemática. Agregar el área lo dispara a más de 6.000.*

### 2.3 Distribuciones y atípicos

| Variable | Media | Mediana | Desv. | Mín. | Máx. | Asim. orig. | Curt. orig. | Asim. transf. | Curt. transf. |
|---|---|---|---|---|---|---|---|---|---|
| Producción media 5 años (t) | 341.339 | 79.832 | 666.005 | 19.262 | 3.321.375 | 3,618 | 14,281 | 0,594 | -0,350 |
| Rendimiento (t/ha) | 0,862 | 0,614 | 0,734 | 0,140 | 3,419 | 2,285 | 5,471 | 0,334 | 0,559 |
| Crecimiento anual 10 años | 0,016 | 0,011 | 0,056 | -0,074 | 0,236 | 2,009 | 7,336 | 2,009 | 7,336 |
| Variabilidad (coef. de variación) | 0,141 | 0,128 | 0,081 | 0,035 | 0,370 | 1,212 | 1,222 | 1,212 | 1,222 |
| Exportado / producido | 0,761 | 0,909 | 0,327 | 0,000 | 1,256 | -1,235 | 0,699 | -1,427 | 0,879 |
| Proporción arábica | 0,589 | 0,868 | 0,436 | 0,000 | 1,000 | -0,291 | -1,867 | -0,291 | -1,867 |
| Consumo interno / producido | 0,868 | 0,195 | 2,623 | 0,000 | 14,676 | 5,199 | 27,986 | 3,347 | 13,558 |

*Lectura: la producción (asimetría 3,62 → 0,59 con log) y el rendimiento se corrigen con el logaritmo. **No se corrigen** el crecimiento (asimetría 2,01, curtosis 7,34) ni del todo el consumo interno (asimetría 3,35 y curtosis 13,56 tras log1p, por Filipinas con 14,68). Estas dos variables conservan atípicos que pueden mover los centroides.*

**Advertencias de datos.**
1. **Exportado / producido supera 1 en 3 de los 31 países** (IND 1,09, KEN 1,01, THA 1,26). Es un artefacto: reexportaciones, existencias y desfase entre el año calendario de FAO y el año de mercado de USDA. Se **recorta a 1**, y la solución resulta **muy sensible a esa decisión** (sección 4.3).
2. FAO y USDA miden **café verde**, y los años no coinciden exactamente.
3. El promedio de 5 años suaviza choques (heladas, roya) que podrían cambiar el perfil de un país.

---

## 3. Metodología de segmentación

### 3.1 Por qué K-means (con k-means++)
- Es simple, reproducible y produce **centroides interpretables en unidades originales**, útil para nombrar y explicar los segmentos a un público no técnico. Se usa `k-means++` con 50 inicializaciones.
- Se contrastó con tres alternativas (3.3). **Ninguna describe claramente mejor los datos:** el jerárquico de Ward coincide bastante (ARI 0,71); el modelo de mezclas gaussianas (GMM) discrepa (ARI 0,21); y DBSCAN solo encuentra un grupo y algunos países como ruido, es decir, no detecta regiones densas separadas.
- Con 31 observaciones y 7 variables todas las opciones son frágiles. K-means supone grupos compactos y de tamaño parecido.

### 3.2 Elección de k

| k | Inercia | Silueta | Davies-Bouldin | Calinski-Harabasz | Tamaño mín. de cluster | ARI de remuestreo | Elegido |
|---|---|---|---|---|---|---|---|
| 2 | 170,5 | 0,178 | 1,749 | 7,91 | 14 | 0,529 |  |
| 3 | 137,2 | 0,178 | 1,532 | 8,14 | 6 | 0,599 | **sí** |
| 4 | 118,2 | 0,180 | 1,228 | 7,53 | 1 | 0,507 |  |
| 5 | 101,8 | 0,195 | 1,148 | 7,35 | 1 | 0,489 |  |
| 6 | 90,8 | 0,174 | 1,086 | 6,95 | 1 | 0,507 |  |

*Notas: la estabilidad de esta tabla usa 100 remuestreos del 80 % (el valor principal, con 200, es 0,591).*

*Lectura: ninguna métrica señala un k claro. La silueta es prácticamente igual en k = 2, 3 y 4 (0,178 a 0,180) y sube a 0,195 en k = 5; Davies-Bouldin mejora siempre al aumentar k; Calinski-Harabasz es máximo en k = 3 (8,14). Desde k = 4 aparecen clusters de un solo país.*

![Figura 1. Elección del número de clusters: inercia (codo), silueta promedio y Davies-Bouldin para k = 2 a 6.](../fase3_segmentacion/outputs/graficos/g3_seleccion_k.png)

**Criterio y decisión.** Se aplicó una regla fijada antes de mirar los resultados: (1) se descartan los k con algún cluster de menos de 3 países; (2) entre los restantes se toma la mayor silueta, y si hay varias a menos de 0,01 de la mejor, desempata el menor Davies-Bouldin. Resultó **k = 3**. La elección prioriza que los segmentos sean **utilizables y explicables** (tamaño mínimo y lectura de negocio) por sobre un óptimo estadístico, que no existe: k = 5 tiene la mejor silueta pero deja dos clusters con un solo país. k = 3 es además el de mayor estabilidad por remuestreo (0,599).

### 3.3 Alternativas evaluadas

| Método | Clusters | Países como ruido | ARI vs. K-means |
|---|---|---|---|
| GMM (diagonal), k = 3 fijo | 3 | — | 0,211 |
| GMM (diagonal), k por BIC = 4 | 4 | — | 0,133 |
| Jerárquico Ward, k = 3 | 3 | — | 0,707 |
| DBSCAN eps = P50 de dist. al 3.º vecino (2.19), min_samples = 3 | 1 | 7 | 0,051 |
| DBSCAN eps = P75 de dist. al 3.º vecino (2.57), min_samples = 3 | 1 | 5 | 0,094 |
| DBSCAN eps = P90 de dist. al 3.º vecino (3.39), min_samples = 3 | 1 | 2 | 0,020 |

*Notas: GMM con covarianza diagonal y 10 inicializaciones. El BIC del GMM elige k = 4, pero esa solución se parece poco a la de K-means (ARI 0,133). DBSCAN con min_samples = 3 y radio entre los percentiles 50 y 90 de la distancia al 3.º vecino.*

*Lectura: solo Ward reproduce de forma razonable la partición de K-means. Que DBSCAN no encuentre grupos separados por densidad es coherente con una silueta baja.*

### 3.4 Estabilidad

| Prueba | Resultado |
|---|---|
| **Semillas** (100 corridas con una sola inicialización, comparadas con la mejor de 50) | ARI medio **0,38**; mínimo -0,05; solo **4 %** de las corridas reproduce la solución exacta |
| **Remuestreo** (200 veces, 80 % de los países) | ARI medio **0,59**; percentil 10 = **0,21** |
| **Ward vs. K-means** | ARI 0,71 |

*Lectura: la solución publicada es la **mejor de 50 inicializaciones**, no una configuración a la que casi cualquier arranque converge. Existen muchas particiones casi igual de buenas. Por eso se reporta la estabilidad por país (anexo G) y no solo la etiqueta.*

---

## 4. Resultados: perfil de los segmentos

### 4.1 Tabla comparativa (medianas en unidades originales)

| Segmento | n | % de países | % de la producción | Producción (t) | Rend. (t/ha) | Crecim. anual | Variab. | Exportado | Arábica | Consumo int. |
|---|---|---|---|---|---|---|---|---|---|---|
| Exportadores de mayor escala | 13 | 41,9 % | 90,5 % | 364.126 | 0,85 | +2,6 % | 0,12 | 93 % | 67 % | 13 % |
| Exportadores de menor escala | 12 | 38,7 % | 6,5 % | 45.988 | 0,46 | -1,8 % | 0,13 | 95 % | 70 % | 17 % |
| Orientados al consumo interno | 6 | 19,4 % | 3,0 % | 52.009 | 0,55 | -1,2 % | 0,06 | 12 % | 100 % | 95 % |

*Notas: «% de la producción» se refiere a los 31 países segmentados (suma de producción media 5 años: 10.581.502 t, el 95,9 % de la suma de los 116 países del mart). Variab. = coeficiente de variación de la producción a 10 años.*

*Lectura: los segmentos se diferencian sobre todo por **escala** (364.126 t frente a unas 46.000-52.000 t), por **orientación exportadora** (12 % frente a 93-95 %) y por **tendencia** (+2,6 % frente a −1,8 % y −1,2 %). Rendimiento, variabilidad y proporción de arábica separan menos.*

![Figura 2. Los 31 países proyectados en dos componentes principales; los países foco aparecen etiquetados.](../fase3_segmentacion/outputs/graficos/g1_mapa_clusters.png)

![Figura 3. Perfil de cada segmento: medianas en unidades originales y distancia del centroide a la media.](../fase3_segmentacion/outputs/graficos/g2_perfil_clusters.png)

### 4.2 Descripción de cada segmento

**Exportadores de mayor escala (13 países):** BRA, COL, ETH, GIN, GTM, HND, IDN, IND, LAO, NIC, PER, UGA, VNM.
Producción mediana de 364.126 t (rango de 158.371 a 3.321.375 t); exportan el 93 % (rango de 61 % a 109 %); crecen +2,6 % al año; tienen el mayor rendimiento (0,85 t/ha). Incluyen a los cuatro países de interés (COL, HND, GTM, PER), con estabilidad por país de 0,82 a 0,88, de las más altas del estudio. **Cautela:** el segmento mezcla gigantes (Brasil, Vietnam) con productores desde unas 158.000 t (Nicaragua); GIN y UGA tienen estabilidad de 0,61 y 0,52.

**Exportadores de menor escala (12 países):** CIV, CMR, COD, CRI, KEN, MEX, PNG, RWA, SLV, TGO, THA, TZA.
Mediana de 45.988 t (de 19.262 a 185.603 t); exportan el 95 %; su producción retrocede −1,8 % anual y su rendimiento mediano es el más bajo (0,46 t/ha). **Cautela:** CRI (0,56), PNG (0,61), COD (0,69) y TGO (0,70) están cerca de la frontera.

**Orientados al consumo interno (6 países):** BOL, CHN, DOM, MDG, PHL, VEN.
Exportan una mediana de 12 % (rango de 0 % a 58 %) y consumen internamente el 95 % de lo producido. Es el segmento más claramente separado en las variables que lo definen (ε² = 0,47 en exportado y 0,41 en consumo interno), pero **sus miembros son los menos seguros**: BOL, CHN y DOM tienen silueta **negativa** (se parecen más a otro segmento que al suyo) y CHN tiene la estabilidad más baja del estudio (0,39). Se lee mejor como «países con alto consumo interno relativo» que como un grupo compacto.

### 4.3 Robustez

| Escenario | Países | ARI vs. solución base | Silueta |
|---|---|---|---|
| Sin los dos mayores productores (BRA, VNM) | 29 | 0,907 | 0,185 |
| Sin países con exportado/producido > 1 (recortados) | 28 | 0,291 | 0,216 |
| Sin los 4 países foco (COL, HND, GTM, PER) | 27 | 1,000 | 0,181 |
| Umbral de producción 5.000 t | 37 | 0,692 | — |
| Umbral de producción 20.000 t | 30 | 0,919 | — |
| Sin la variable Producción media 5 años (t) | 31 | 0,174 | 0,243 |
| Sin la variable Rendimiento (t/ha) | 31 | 0,886 | 0,195 |
| Sin la variable Crecimiento anual 10 años | 31 | 0,524 | 0,207 |
| Sin la variable Variabilidad (coef. de variación) | 31 | 0,885 | 0,205 |
| Sin la variable Exportado / producido | 31 | 0,436 | 0,200 |
| Sin la variable Proporción arábica | 31 | 0,920 | 0,242 |
| Sin la variable Consumo interno / producido | 31 | 0,436 | 0,192 |

*Lectura: la solución es **estable al quitar a los gigantes** (ARI 0,907), **a los países foco** (1,000) y al subir el umbral de producción (0,919). Es **frágil** en tres frentes: (1) sin los 3 países con exportado/producido > 1 (IND, KEN, THA) el ARI cae a **0,291**; (2) sin la producción (0,174), la proporción exportada (0,436) o el consumo interno (0,436) la partición cambia mucho, de modo que estas tres variables construyen los segmentos, mientras que arábica, rendimiento y variabilidad casi no influyen (ARI de 0,885 a 0,920); (3) con el umbral de 5.000 t el ARI es 0,692.*

*Pendiente (no se probó): reentrenar sin Filipinas (consumo interno extremo) y con otra ventana temporal (el mart tiene una de 5 años fija).*

---

## 5. Recomendaciones y plan de acción

### 5.1 Regla de asignación para activar los segmentos
Un árbol de decisión de profundidad 2 replica la partición con **93,5 % de coincidencia sobre los mismos 31 países**, pero **77,4 % al validar dejando un país fuera (LOO)**. La regla sirve para clasificar rápido, con esa pérdida frente al modelo exacto.

| Si… | Entonces |
|---|---|
| Producción media 5 años **> 134.385 t** | **Exportadores de mayor escala** |
| Producción ≤ 134.385 t y consumo interno / producido **≤ 0,56** | **Exportadores de menor escala** |
| Producción ≤ 134.385 t y consumo interno / producido **> 0,56** | **Orientados al consumo interno** |

*Lectura: con dos variables (tamaño y peso del consumo interno) se recupera la mayor parte de la estructura. Para un país nuevo, **usar la regla como primera aproximación y reasignar con el modelo completo** cuando se actualicen los datos. Con profundidad 3 no mejora (93,5 % y 77,4 %); con profundidad 1 baja a 77,4 % y 71,0 %.*

### 5.2 Plan de acción por segmento
*Las acciones son hipótesis de trabajo, no resultados del modelo; requieren validación con quien opera el programa.*

| Segmento | Objetivo | Palanca | Intervención | Timing | KPI |
|---|---|---|---|---|---|
| Mayor escala | Mantener una línea base comparable | Monitoreo regular y comparación entre países foco y sus pares (BRA, VNM, ETH, IDN, NIC…) | Tomar el segmento como referencia para los indicadores de la encuesta | Continuo | % de la producción del segmento cubierta por la muestra |
| Menor escala | Entender la caída | Revisión de causas (rendimiento bajo, ciclo de precios, variabilidad) antes de ampliar | Estudio corto de 3 o 4 países de la frontera con el segmento grande (GIN, CRI, PNG) | Primeros 60 días | Variación anual de la producción a 5 años |
| Consumo interno | Evitar conclusiones erróneas | Indicadores propios de mercado interno, sin mezclarlos con exportadores | Marcar al segmento como «no comparable» en el tablero | Inmediato | Exportado / producido; consumo interno / producido |

### 5.3 Priorización: impacto esperado frente a esfuerzo
*Juicio cualitativo del equipo analítico; no se cuantificó.*

| | Esfuerzo bajo | Esfuerzo alto |
|---|---|---|
| **Impacto alto** | **Marcar el segmento de consumo interno como no comparable**; usar la regla de asignación (5.1) | Validar la frontera exportadores grandes y pequeños con variables nuevas |
| **Impacto bajo** | Publicar la estabilidad por país en el tablero | Ampliar a más países o a otras ventanas temporales |

### 5.4 Escenario ilustrativo (no es un pronóstico)
**Supuestos:** el programa dispone de **100 unidades de esfuerzo de monitoreo** (visitas, encuestas u horas) para repartir entre los tres segmentos; no hay datos de costos ni de valor económico. Tres reglas posibles de reparto, calculadas con los pesos reales de la tabla 4.1:

| Segmento | Proporcional a la producción | Proporcional al número de países | Mezcla 50/50 |
|---|---|---|---|
| Mayor escala | 90,5 | 41,9 | 66,2 |
| Menor escala | 6,5 | 38,7 | 22,6 |
| Consumo interno | 3,0 | 19,4 | 11,2 |

*Lectura: repartir solo por producción deja al segmento de consumo interno con 3,0 unidades de 100 y al de menor escala con 6,5; repartir por número de países les da 19,4 y 38,7. El segmento grande pasa de 90,5 a 41,9 unidades. Es una decisión de prioridades, y los datos de esta base no permiten escoger entre las reglas.*

### 5.5 Hoja de ruta 30/60/90 días
| Plazo | Acciones |
|---|---|
| **30 días** | Presentar los segmentos con su estabilidad por país; acordar con el equipo de programa qué países de frontera importan; decidir el tratamiento de las reexportaciones (recorte a 1 o corrección del desfase de años). |
| **60 días** | **Validación temporal:** repetir la segmentación con ventanas pasadas (por ejemplo 2015-2019) y medir cuántos países cambian de segmento. Agregar variables económicas (precio recibido, número de productores, superficie por productor) y reentrenar. Estudio corto de los países de frontera del segmento menor. |
| **90 días** | Contrastar los segmentos con una **variable externa** (por ejemplo, resultados de verificación en campo), que hoy no existe en la base. Decidir si la tipología pasa a producción o se descarta. Automatizar la actualización anual (la fase 2 ya recarga las fuentes). |

### 5.6 Limitaciones explícitas
1. **Muestra de 31 países:** toda estimación es poco precisa; las pruebas de diferencia entre segmentos son **optimistas** porque los segmentos se formaron con los mismos datos (inferencia posterior a la selección).
2. **Estructura débil** (silueta 0,18) y **sensibilidad** a tres decisiones: el recorte de exportado/producido, la inicialización y las variables de producción y exportación.
3. **Sin validación externa** ni variables económicas: la tipología describe mercado, no causas ni valor.
4. Datos de **café verde**; año calendario (FAO) frente a año de mercado (USDA); promedios de 5 años.
5. No se evaluó el efecto de Filipinas ni de otras ventanas temporales.
6. Los datos de la encuesta del proyecto (fase 1) son sintéticos y **no entran** en este modelo.

---

## Anexo técnico

### A. Calidad de datos
Ver tabla de nulos en 2.1 y embudo de selección (116 → 31). Códigos ISO3 duplicados: 0. Países con producción ≥ 10.000 t excluidos por falta de USDA: CAF, MWI, TLS, YEM.

### B. Estadísticos descriptivos y VIF
Ver tablas de 2.3 y 2.2. Correlaciones más altas entre las 7 variables transformadas: exportado ~ consumo interno = **-0,68**; producción ~ rendimiento = 0,41; rendimiento ~ variabilidad = -0,39; producción ~ crecimiento = 0,34. Matriz completa: `outputs/informe/correlaciones.csv`.

### C. Métricas por k y estabilidad
Ver 3.2 y 3.4. BIC del GMM por k (menor es mejor): 2 → 582,2; 3 → 588,1; 4 → 481,4; 5 → 513,8; 6 → 530,5.

### D. Validación con variables externas
**No disponible.** La base no incluye una variable ajena al modelo contra la cual contrastar los segmentos (resultados de verificación, precios, ingresos). Es la principal tarea pendiente (hoja de ruta, 90 días).

### E. Comparación con otros algoritmos y sensibilidad
Ver 3.3 y 4.3.

### F. Pruebas de diferencia entre segmentos (con tamaño de efecto)

| Variable | H (Kruskal-Wallis) | p | p ajustado (Bonferroni, 7 pruebas) | Tamaño de efecto ε² |
|---|---|---|---|---|
| Producción media 5 años (t) | 21,19 | 0,000 | 0,000 | 0,71 |
| Rendimiento (t/ha) | 7,34 | 0,025 | 0,178 | 0,24 |
| Crecimiento anual 10 años | 11,86 | 0,003 | 0,019 | 0,40 |
| Variabilidad (coef. de variación) | 7,03 | 0,030 | 0,208 | 0,23 |
| Exportado / producido | 14,00 | 0,001 | 0,006 | 0,47 |
| Proporción arábica | 1,02 | 0,601 | 1,000 | 0,03 |
| Consumo interno / producido | 12,28 | 0,002 | 0,015 | 0,41 |

*Notas: Kruskal-Wallis (no paramétrica, apropiada para n pequeño y distribuciones asimétricas); ε² = H / (n − 1), tomando como referencia aproximada los umbrales de Cohen para η² (0,01 pequeño, 0,06 mediano, 0,14 grande). No se hicieron comparaciones por pares. Los p-valores son optimistas (los segmentos se formaron con estos mismos datos).*

*Lectura: tras ajustar por 7 pruebas, difieren de forma significativa la producción, el crecimiento, la proporción exportada y el consumo interno, con efectos grandes. **No** difieren de forma significativa el rendimiento, la variabilidad ni la proporción de arábica (p ajustado ≥ 0,18).*

### G. Especificación de gráficos clave
Todos en `fase3_segmentacion/outputs/graficos/`, con colores de una paleta validada para daltonismo (azul, naranja y teal), marcador distinto por segmento y etiquetas visibles.

| Archivo | Qué muestra |
|---|---|
| `g1_mapa_clusters.png` (Figura 2) | Proyección PCA en 2 componentes (explican 29,5 % y 25,4 % de la varianza); países foco etiquetados |
| `g2_perfil_clusters.png` (Figura 3) | Medianas por segmento en unidades originales; color = distancia del centroide a la media, en desviaciones estándar |
| `g3_seleccion_k.png` (Figura 1) | Inercia, silueta (con la línea de 0,25) y Davies-Bouldin para k = 2 a 6 |
| `g4_estabilidad_paises.png` (Figura 4) | Estabilidad por país en los remuestreos |

![Figura 4. Estabilidad por país: fracción de remuestreos en que el país queda con sus compañeros de segmento.](../fase3_segmentacion/outputs/graficos/g4_estabilidad_paises.png)

### H. Reproducibilidad
```bash
cd fase3_segmentacion
pip install -r requirements.txt
python run_segmentacion.py          # segmentación, tablas y gráficos
python analisis_informe.py          # cifras de este informe (outputs/informe/)
pytest -q                           # tests con clusters sintéticos de verdad conocida
```
Semilla fija (42); clusters numerados por tamaño; el código se integra por pull request con CI (ruff y pytest). Fuentes: FAO (2025), con procesamiento de Our World in Data; USDA Foreign Agricultural Service, PSD Online.
