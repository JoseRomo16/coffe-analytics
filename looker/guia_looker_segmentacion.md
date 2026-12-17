# Página 5 — Segmentación de países productores (paso a paso en Looker Studio)

Es la **página 5 del tablero existente** (las páginas 1 y 2 vienen de `guia_looker_studio.md` y usan Google Sheets). Va en el mismo informe, pero con **otra fuente de datos** (BigQuery), así que no se mezcla con las hojas: cada página usa su propia fuente y los controles de una no afectan a la otra. Si prefieres un informe aparte para no depender de la hoja de la fase 1, los pasos son idénticos.

| Fuente | Dónde vive | Para qué |
|---|---|---|
| `v_segmentacion_paises` (vista de BigQuery) | `<tu-proyecto>.cafe_global.v_segmentacion_paises` | Toda la página: 116 filas (una por país), de las que 31 están segmentadas |

Looker Studio **no lee DuckDB**, por eso la fase 3 publica la vista en BigQuery (`python run_segmentacion.py --destino bigquery --proyecto <tu-proyecto>`). La vista se define en `fase3_segmentacion/sql/vistas.sql`.

## 0. Qué decide la página y qué dice

- **Decisión que apoya:** al equipo del programa de verificación, con qué países comparar a Colombia, Honduras, Guatemala y Perú y dónde concentrar el monitoreo, sabiendo qué tan firme es cada asignación.
- **Mensaje principal:** hay tres perfiles de país productor, y los cuatro países foco caen juntos en el de exportadores de mayor escala; pero la separación es **débil** (silueta 0,18; ARI de remuestreo 0,59), así que el resultado es un mapa de trabajo y no una clasificación definitiva.
- **La limitación no se esconde:** va en una franja visible bajo el título (sección 3, componente B), en la lectura de cada gráfico y en una nota de límites en la propia página.

## 1. Conectar la fuente (5 min)

1. En el informe: Recurso > Administrar fuentes de datos > **Agregar una fuente de datos** > conector **BigQuery**.
2. Pestaña **Mis proyectos**: proyecto `<tu-proyecto>` > conjunto de datos `cafe_global` > tabla **`v_segmentacion_paises`** (las vistas aparecen en la misma lista que las tablas) > Conectar.
3. Renómbrala **`seg`**. Agrega la **misma vista una segunda vez** y renómbrala **`seg_fijo`** (sección 6, paso 1: sirve para que los KPI y la tabla de perfil no cambien al usar los controles).
4. Idioma del informe: Archivo > Configuración del informe > Idioma **Español** (para que los decimales salgan con coma).
5. Revisa los tipos de cada campo en las dos fuentes (Editar). Los reales de la vista son 20:

| Campo | Tipo en BigQuery | Tipo en Looker | Rol | Agregación por defecto | Formato |
|---|---|---|---|---|---|
| `iso3` | STRING | Texto | Dimensión | — | — |
| `pais` | STRING | Texto (no lo pongas como Geográfico: no hace falta mapa) | Dimensión | — | — |
| `grupo` | STRING (`foco (práctica)`, `gran productor`, `resto`) | Texto | Dimensión | — | — |
| `segmentado` | BOOLEAN | Booleano | Dimensión | — | — |
| `cluster` | INTEGER (0, 1, 2; vacío en los 85 no segmentados) | Número | Dimensión (pon agregación **Ninguna**) | Ninguna | Número, 0 dec. |
| `cluster_nombre` | STRING | Texto | Dimensión | — | — |
| `motivo_exclusion` | STRING | Texto | Dimensión | — | — |
| `anio_ref` | INTEGER | **Número** (no lo cambies a Fecha: es un año suelto) | Dimensión | Ninguna | Número, sin separador de miles |
| `produccion_media_5a_t` | FLOAT (toneladas) | Número | Métrica | **Suma** (una fila por país) | Número, 0 dec. |
| `rendimiento_medio_5a_t_ha` | FLOAT | Número | Métrica | **Promedio** | Número, 2 dec. |
| `crecimiento_anual_compuesto_10a` | FLOAT, **fracción** (0,026 = +2,6 %) | Número | Métrica | **Promedio** | **Porcentaje**, 1 dec. |
| `coef_variacion_produccion_10a` | FLOAT, fracción | Número | Métrica | **Promedio** | Número, 2 dec. (el informe lo muestra como 0,12, no como %) |
| `proporcion_exportada` | FLOAT, **fracción** (0,93 = 93 %) | Número | Métrica | **Promedio** | **Porcentaje**, 0 dec. |
| `proporcion_arabica` | FLOAT, fracción | Número | Métrica | **Promedio** | **Porcentaje**, 0 dec. |
| `consumo_interno_sobre_produccion` | FLOAT, fracción | Número | Métrica | **Promedio** | **Porcentaje**, 0 dec. |
| `estabilidad_pais` | FLOAT, **fracción 0–1** de remuestreos en que el país queda con sus compañeros | Número | Métrica | **Promedio** | Número, 2 dec. (como en el informe: 0,82; no lo pases a %) |
| `silueta_pais` | FLOAT (−1 a 1) | Número | Métrica | **Promedio** | Número, 2 dec. |
| `distancia_centroide` | FLOAT | Número | Métrica | **Promedio** | Número, 2 dec. |
| `pc1`, `pc2` | FLOAT (proyección PCA) | Número | Métrica | Promedio | no se usan en esta página; déjalas ocultas |

> **Ojo con los porcentajes.** Vienen como fracción (0–1). Con formato **Porcentaje**, Looker multiplica por 100 al mostrar; no lo dividas ni multipliques en una fórmula. Dos valores pasan de 100 % y es correcto: `proporcion_exportada` llega a 1,26 (IND, KEN y THA superan 1 por reexportaciones y desfase de años; el modelo los recorta a 1, la vista guarda el dato sin recortar) y `consumo_interno_sobre_produccion` llega a 14,68 (Filipinas).
>
> **Ojo con la agregación por defecto.** Looker pone **Suma** a todo número. Sumar proporciones, rendimientos o estabilidades no significa nada: en cuanto una tarjeta o una tabla agrupe varios países, mostraría un total absurdo. Pon **Promedio** en todas las métricas de la tabla de arriba menos la producción.

### Campos calculados (Agregar un campo, en la fuente `seg` y en `seg_fijo`)

Las comillas son dobles, como pide Looker Studio.

| Campo | Fórmula | Tipo / formato |
|---|---|---|
| `País foco` (dimensión) | `CASE WHEN CONTAINS_TEXT(grupo, "foco") THEN "País foco" ELSE "Otros países" END` | Texto |
| `ISO3 (marca foco)` (dimensión) | `CASE WHEN CONTAINS_TEXT(grupo, "foco") THEN CONCAT("★ ", iso3) ELSE iso3 END` | Texto |
| `País (marca foco)` (dimensión) | `CASE WHEN CONTAINS_TEXT(grupo, "foco") THEN CONCAT("★ ", pais) ELSE pais END` | Texto |
| `Lectura de estabilidad` (dimensión) | `CASE WHEN estabilidad_pais < 0.70 THEN "Dudoso (menor a 0,70)" ELSE "Firme" END` | Texto |
| `Países segmentados` | `COUNT_DISTINCT(iso3)` | Número, 0 dec. |
| `% producción segmento mayor` | `SUM(CASE WHEN cluster_nombre = "Exportadores de mayor escala" THEN produccion_media_5a_t END) / SUM(produccion_media_5a_t)` | Porcentaje, 1 dec. |
| `Estabilidad media` | `AVG(estabilidad_pais)` | Número, 2 dec. |
| `Países dudosos` | `COUNT_DISTINCT(CASE WHEN estabilidad_pais < 0.70 THEN iso3 END)` | Número, 0 dec. |
| `Log10 producción (t)` | `LN(SUM(produccion_media_5a_t)) / LN(10)` | Número, 1 dec. |
| `Exportado / producido` | `AVG(proporcion_exportada)` | Porcentaje, 0 dec. |
| `Mediana producción (t)` | `MEDIAN(produccion_media_5a_t)` | Número, 0 dec. |
| `Mediana rendimiento (t/ha)` | `MEDIAN(rendimiento_medio_5a_t_ha)` | Número, 2 dec. |
| `Mediana crecimiento anual` | `MEDIAN(crecimiento_anual_compuesto_10a)` | Porcentaje, 1 dec. |
| `Mediana exportado / producido` | `MEDIAN(proporcion_exportada)` | Porcentaje, 0 dec. |
| `Mediana consumo interno / producido` | `MEDIAN(consumo_interno_sobre_produccion)` | Porcentaje, 0 dec. |

> `Log10 producción` usa `LN(x)/LN(10)` en lugar de `LOG10` para no depender de qué funciones traiga tu versión del editor. Los resultados esperados en el gráfico: 5 = 100.000 t; 6 = 1.000.000 t.

### Filtro común: solo países segmentados

Los 85 países restantes no tienen segmento (`cluster_nombre` vacío), y los gráficos de esta página son solo de los 31 segmentados. Crea **un filtro reutilizable** (en cualquier componente: Propiedades > Filtro > Agregar un filtro > Crear un filtro):

- Nombre: `Solo segmentados` · **Incluir** · campo `cluster_nombre` · condición **No es nulo**.

Aplícalo a **todos** los componentes de la página (cada uno: Propiedades > Filtro > elegir `Solo segmentados`). Si lo olvidas en una tarjeta, esta contará 116 países en vez de 31.

## 2. Estilo común (léelo antes de dibujar)

Criterios de la skill de visualización del proyecto: el color significa una sola cosa, no se depende solo del color, nada de doble eje, nada de rejilla pesada.

- **Color categórico fijo por segmento**, siempre el mismo en todos los gráficos:

| Segmento | Color | Hex |
|---|---|---|
| Exportadores de mayor escala | azul | `#257de0` |
| Exportadores de menor escala | naranja | `#f47230` |
| Orientados al consumo interno | verde | `#00b894` |

- **Aviso de contraste.** Los tres tienen diferencia suficiente entre sí (también para daltonismo; peor par adyacente: naranja/verde, ΔE 12,6 en deuteranopía), pero el naranja (2,9:1) y el verde (2,5:1) quedan por debajo de 3:1 sobre blanco. Por eso **nunca** dependas solo del color: hay una leyenda manual con el nombre de cada segmento (componente D), los puntos son grandes, el color nunca se usa para texto, y la tabla de países repite el nombre del segmento en texto.
- **Texto:** títulos `#191919`, subtítulos y notas `#666666`, ejes `#666666`. Nada de texto en azul, naranja ni verde.
- **Fondo del informe y de los gráficos:** blanco `#FFFFFF`, sin borde. Rejilla: ninguna en barras; en la dispersión solo líneas horizontales en `#E6E6E6` (o ninguna).
- **Tipografía:** la misma de las páginas 1 y 2. Título 22 pt negrita, subtítulos 12 pt, lecturas 11 pt, etiquetas de ejes 10 pt.
- **Sin doble eje**: cada gráfico tiene un único indicador por eje.

### Cómo fijar el color por segmento (Looker asigna otros por defecto y en otro orden)

Looker pinta los valores de una dimensión de desglose con su paleta por defecto (el primero azul, el segundo rojo, el tercero amarillo...). Hay que sobrescribirlo en cada gráfico y **no basta con hacerlo una vez**: cada gráfico tiene su propia configuración.

1. Selecciona el gráfico > pestaña **Estilo** > sección **Series** (en la dispersión, **Colores** o la sección equivalente del campo de color).
2. Para cada serie, abre su selector de color > **+ Personalizado** > pega el hex.
3. Orden de las series: **alfabético por valor** de `cluster_nombre`, que coincide con el que queremos: 1.ª `Exportadores de mayor escala` = `#257de0`; 2.ª `Exportadores de menor escala` = `#f47230`; 3.ª `Orientados al consumo interno` = `#00b894`.
4. **Comprueba pasando el cursor** sobre una barra o punto de cada segmento (la etiqueta flotante dice a qué segmento pertenece). Si un filtro deja solo dos segmentos, algunas versiones de Looker reasignan las series por posición y repintan los que quedan: mira los colores también con un filtro puesto.
5. **Plan B si tu versión no deja fijar colores por valor** (en dispersión es lo más probable): duplica el gráfico una vez por segmento, a cada copia ponle un filtro `cluster_nombre = <ese segmento>` y **un solo color** fijo, y superpón las tres copias exactamente en el mismo rectángulo, con fondo transparente y **los mismos mínimos y máximos fijos de ejes** (sección 4). Es menos elegante pero el color queda atado al valor sin duda.

## 3. Lienzo y componentes

Página: Configuración de la página > Tamaño **Personalizado 1280 × 1320 px**. Márgenes de 24 px; contenido en 1232 px de ancho; separación entre componentes de 16 px. Todo lo que está en el lado izquierdo mide 700 px de ancho y el lado derecho 516 px.

```
x=24                                                          x=1256
┌──────────────────────────────────────────────────────────────┐ y=24
│ A  Título-conclusión + subtítulo                              │
├──────────────────────────────────────────────────────────────┤ y=96
│ B  Franja de advertencia: solidez débil                       │
├──────────────────────────────────────────────────────────────┤ y=152
│ C  [Segmento ▼] [País foco ▼]   D  ■ azul ■ naranja ■ verde ★ │
├────────────┬────────────┬────────────┬───────────────────────┤ y=208
│ E1 Países  │ E2 % prod. │ E3 Estabi- │ E4 Países dudosos     │
│ segmentados│ seg. mayor │ lidad media│ (<0,70)               │
├────────────┴────────────┴────────────┼───────────────────────┤ y=324
│ F  Dispersión: producción (log) vs   │ G  Estabilidad por    │
│    proporción exportada, por segmento│    país (barras,      │
│    (700 × 420)                       │    31 países,         │
├──────────────────────────────────────┤    ordenadas)         │
│ H  Perfil por segmento (medianas)    │    (516 × 700)        │
│    (700 × 190)                       │                       │
├──────────────────────────────────────┤───────────────────────┤ y=966
│ I  Tabla de países, con filtro       │ J  Nota de límites    │
│    (700 × 330)                       │    del modelo         │
└──────────────────────────────────────┴───────────────────────┘ y=1296
```

| Id | Componente | x | y | Ancho × alto |
|---|---|---|---|---|
| A | Texto: título + subtítulo | 24 | 24 | 1232 × 64 |
| B | Texto con borde izquierdo (franja de advertencia) | 24 | 96 | 1232 × 44 |
| C1 | Control: lista desplegable `cluster_nombre` | 24 | 152 | 300 × 40 |
| C2 | Control: lista desplegable `País foco` | 340 | 152 | 220 × 40 |
| D | Leyenda manual (3 cuadrados de color + textos) | 580 | 152 | 676 × 40 |
| E1–E4 | 4 tarjetas de resultados | 24, 336, 648, 960 | 208 | 296 × 100 cada una |
| F-t | Texto: título + lectura del gráfico F | 24 | 324 | 700 × 44 |
| F | Gráfico de dispersión | 24 | 368 | 700 × 376 |
| G-t | Texto: título + lectura del gráfico G | 740 | 324 | 516 × 60 |
| G | Gráfico de barras horizontales | 740 | 384 | 516 × 640 |
| H-t | Texto: título + lectura de la tabla H | 24 | 760 | 700 × 56 |
| H | Tabla de perfil por segmento | 24 | 816 | 700 × 134 |
| I-t | Texto: título + lectura de la tabla I | 24 | 966 | 700 × 44 |
| I | Tabla de países | 24 | 1010 | 700 × 286 |
| J | Texto: nota de límites del modelo | 740 | 1040 | 516 × 256 |

**Jerarquía visual:** lo primero que se lee es el título (22 pt) y la franja de advertencia; luego las 4 tarjetas (número grande 28 pt); luego la dispersión, que es el gráfico más grande a la izquierda; las barras de estabilidad, altas, a la derecha; y al final las tablas de detalle. La advertencia está arriba, antes de cualquier número.

## 4. Construcción, componente por componente

### Antes de empezar
- Cada componente indica su fuente (`seg` o `seg_fijo`). Un control solo filtra los componentes que usan **su misma fuente**.

### A. Encabezado
1. Insertar > Texto. Pega los textos exactos de la sección 5 (A). Título 22 pt negrita `#191919`; subtítulo 12 pt `#666666`.

### B. Franja de advertencia
1. Insertar > Texto con **borde izquierdo** de 4 px `#666666`, fondo `#F5F5F5`, texto 12 pt `#191919`. Texto exacto en la sección 5 (B).
2. Debe verse sin desplazarse: no la muevas debajo de los gráficos.

### C. Controles (una sola fila)
1. **C1 — Segmento:** Agregar un control > **Lista desplegable**, fuente `seg`, campo de control `cluster_nombre`, métrica `Países segmentados`. Marca "Selección múltiple". Etiqueta de texto encima: "Segmento".
2. **C2 — País foco:** igual, campo `País foco` (valores: "País foco" / "Otros países"). Etiqueta: "Países foco del programa (COL, HND, GTM, PER)".
3. Ambos llevan el filtro `Solo segmentados`, así el desplegable no lista un "(vacío)".
4. Ponlos pegados, en una sola fila, antes de las tarjetas.

### D. Leyenda manual
1. Insertar > Forma > rectángulo de 14 × 14 px, relleno `#257de0`, sin borde. Al lado, un texto 11 pt `#191919`: "Exportadores de mayor escala (13)".
2. Repite con `#f47230` y "Exportadores de menor escala (12)", y con `#00b894` y "Orientados al consumo interno (6)".
3. Al final, un texto 11 pt `#666666`: "★ = país foco del programa".
4. Agrúpalos (clic derecho > Agrupar) para moverlos juntos. Es la leyenda de toda la página.

### E. Tarjetas de resultados (fuente **`seg_fijo`**)
Insertar > Cuadro de resultados, uno por indicador, número 28 pt `#191919`, etiqueta 12 pt `#666666`, **sin comparación de periodo**:

| Tarjeta | Métrica | Resultado esperado | Etiqueta |
|---|---|---|---|
| E1 | `Países segmentados` | 31 | "Países segmentados (de 116 en la base)" |
| E2 | `% producción segmento mayor` | 90,5 % | "De la producción de los 31 países está en el segmento de mayor escala" |
| E3 | `Estabilidad media` | 0,76 | "Estabilidad media por país (1 = siempre con sus compañeros)" |
| E4 | `Países dudosos` | 9 | "Países con estabilidad menor a 0,70" |

Todas con el filtro `Solo segmentados`. Usan `seg_fijo` para que **no cambien** cuando alguien filtra por segmento: son cifras del modelo completo. Dilo en un pie de 10 pt: "Las tarjetas y el perfil no cambian con los filtros".

### F. Dispersión: escala frente a orientación exportadora (fuente `seg`)
1. Insertar > **Gráfico de dispersión**.
2. Dimensión: `ISO3 (marca foco)`. Métrica X: `Log10 producción (t)`. Métrica Y: `Exportado / producido`. Dimensión de color (si aparece en tu versión): `cluster_nombre`. Tamaño de burbuja: ninguno (puntos de tamaño fijo, 10–12 px).
3. Filtro `Solo segmentados`.
4. Estilo: colores por segmento (sección 2, con los hex de la tabla). Etiquetas de datos: activa las del campo `ISO3 (marca foco)` a 9 pt `#666666` si tu versión las ofrece (31 etiquetas de tres letras caben). Si no, quedan en el tooltip y en la tabla.
5. **Ejes y escala logarítmica.** La dispersión de Looker Studio **no siempre ofrece escala logarítmica en sus ejes** (en algunas versiones sí, en Estilo > Eje X). No dependas de eso: el campo `Log10 producción (t)` ya hace el logaritmo en la fórmula. La alternativa honesta, y la que usa el informe, es graficar el logaritmo y **decirlo en el eje**: título del eje X = "Producción media 5 años (log10 de toneladas; 5 = 100.000 t, 6 = 1.000.000 t)". Si en tu versión sí existe la escala logarítmica, deja el eje X con la métrica `SUM(produccion_media_5a_t)` y actívala, con el título "Producción media 5 años (t, escala logarítmica)".
6. Eje X: mínimo 4 y máximo 6,6 (los valores van de 19.262 t a 3.321.375 t, es decir de 4,3 a 6,5). Eje Y: mínimo 0 y máximo 1,3 (porque `proporcion_exportada` llega a 1,26). **Fíjalos a mano** (no "automático"): si no, al filtrar un segmento los ejes se reescalan y los puntos dejan de ser comparables; y son obligatorios en el Plan B de superposición.
7. Sin doble eje. Sin rejilla vertical; rejilla horizontal `#E6E6E6` a 1 px o ninguna. Título del eje Y: "Proporción exportada de lo producido (0 % a 126 %)".
8. Texto F-t: título y lectura de la sección 5.

### G. Barras de estabilidad por país (fuente `seg`)
1. Insertar > **Gráfico de barras** (horizontales).
2. Dimensión: `País (marca foco)`. Dimensión de desglose: `cluster_nombre`. Métrica: `Estabilidad media` (o `estabilidad_pais` con agregación Promedio).
3. Estilo: activa **Barras apiladas** (cada país solo tiene un segmento, así que cada barra tiene un solo color y su largo es la estabilidad). Colores por segmento (sección 2).
4. Orden: por `Estabilidad media`, **descendente** (el más estable arriba) o ascendente si quieres ver los dudosos primero. Filas a mostrar: **31** (por defecto Looker corta en 10; súbelo).
5. Etiquetas de datos activadas, 2 decimales, 9 pt `#666666`. Eje X fijo: mínimo 0, máximo 1. Sin rejilla. Eje X con título "Estabilidad (fracción de remuestreos en que el país queda con sus compañeros)".
6. **Línea de referencia** en 0,70 (Estilo > Líneas de referencia > constante 0,70, gris `#666666` discontinua) con la etiqueta "0,70: debajo, el país es dudoso". Si tu versión no la ofrece, déjala escrita en la lectura.
7. **Resaltado de los países foco:** el color es del segmento, no del foco, así que el foco se marca con la estrella del nombre (`★ Colombia`) y se nombra en la lectura. No uses un cuarto color.
8. Leyenda del gráfico: **visible**, arriba, con los tres segmentos (acompaña a la manual).
9. **Plan B si no se puede fijar el color por valor o no se ordena como esperas:** tres gráficos de barras pequeños apilados verticalmente (uno por segmento, cada uno con filtro `cluster_nombre = ...`, un solo color, ordenados por estabilidad, con el mismo eje 0–1). Alturas de 280, 260 y 140 px (13, 12 y 6 países).

### H. Tabla de perfil por segmento (fuente **`seg_fijo`**)
1. Insertar > **Tabla**. Dimensión: `cluster_nombre`. Métricas, en este orden:
   - `Países segmentados` (cabecera "Países")
   - `produccion_media_5a_t` con agregación **Suma** y, en Configuración de la métrica, **Cálculo comparativo > Porcentaje del total** (cabecera "% de la producción")
   - `Mediana producción (t)`
   - `Mediana rendimiento (t/ha)`
   - `Mediana crecimiento anual`
   - `Mediana exportado / producido`
   - `Mediana consumo interno / producido`
2. Filtro `Solo segmentados`. Orden: `Países segmentados` descendente (13, 12, 6). Filas por página: 3. Sin paginación.
3. Estilo: sin rejilla gruesa, filas con una línea horizontal fina `#E6E6E6`, encabezado `#191919` en negrita 10 pt, cifras alineadas a la derecha. Sin mapa de calor (el color significa segmento).
4. Resultado esperado (medianas; coinciden con la tabla 4.1 del informe): 
   - Mayor escala: 13 países, 90,5 %, 364.126 t, 0,85 t/ha, +2,6 %, 93 %, 13 %.
   - Menor escala: 12 países, 6,5 %, 45.988 t, 0,46 t/ha, −1,8 %, 95 %, 17 %.
   - Consumo interno: 6 países, 3,0 %, 52.009 t, 0,55 t/ha, −1,2 %, 12 %, 95 %.
5. **Ojo con la mediana.** Looker puede calcular `MEDIAN` de forma aproximada (BigQuery usa cuantiles aproximados). Con 13 países coincide con el informe; con 12 y 6 (cantidades pares) se ha comprobado que una mediana aproximada de la producción da 44.300 y 47.611 t en lugar de 45.988 y 52.009 t exactas. Si te pasa, deja la nota "Medianas calculadas por Looker; las exactas están en el informe (tabla 4.1)" en el pie, o muestra las exactas con una tabla estática. Es una diferencia de método, no un error de los datos.
6. El color del segmento en la tabla: la columna `cluster_nombre` va con su nombre completo en texto `#191919`, no coloreado (por la advertencia de contraste).

### I. Tabla de países, con filtro (fuente `seg`)
1. Insertar > **Tabla**. Dimensiones: `pais`, `iso3`, `cluster_nombre`. Métricas: `produccion_media_5a_t` (Suma, "Producción (t)"), `Exportado / producido`, `estabilidad_pais` (Promedio, "Estabilidad"), `Lectura de estabilidad` como dimensión, `silueta_pais` (Promedio, "Silueta").
2. Filtro `Solo segmentados`. Orden por defecto: `Estabilidad` ascendente (los más dudosos arriba). Filas por página: 10, con paginación (31 filas). Muestra **barras de datos** solo en la estabilidad, en gris `#666666`.
3. Marca de los países foco: activa "País (marca foco)" como la primera columna en lugar de `pais`, así salen con la ★.
4. Responde a los controles C1 y C2 (misma fuente `seg`).
5. Texto I-t: título y lectura de la sección 5.

### J. Nota de límites del modelo
1. Insertar > Texto, 11 pt `#191919` con un borde fino `#E6E6E6`. Texto exacto en la sección 5 (J). Va siempre visible, no en un tooltip.

## 5. Textos exactos

**A. Título y subtítulo**
- Título: `Tres perfiles de país productor de café, con una separación débil: un mapa de trabajo, no una clasificación`
- Subtítulo: `31 países productores agrupados con K-means según escala, rendimiento, crecimiento, variabilidad, orientación exportadora, proporción de arábica y consumo interno. Medias de 2020-2024. Fuentes: FAOSTAT y USDA FAS PSD. Datos al 17 de diciembre de 2026.`

**B. Franja de advertencia**
- `Solidez débil. La silueta es de 0,18 (por debajo de 0,25 no se considera que haya estructura sustancial) y el ARI de remuestreo es de 0,59: la solución cambia según la inicialización y la muestra. 9 de los 31 países tienen una estabilidad inferior a 0,70 y deben tratarse como dudosos.`

**Pie bajo las tarjetas (10 pt, `#666666`)**
- `Las tarjetas y la tabla de perfil describen la solución completa y no cambian con los controles de arriba.`

**F. Dispersión**
- Título: `Escala y orientación exportadora de cada país`
- Lectura: `Lectura: los países orientados al consumo interno (verde) se separan por exportar poco (mediana de 12 % frente a 93-95 % en los demás). Entre los exportadores, la escala separa los segmentos solo en parte: sus rangos se solapan (el de menor escala llega a 185.603 t y el de mayor escala empieza en 158.371 t). IND, KEN y THA superan 100 % porque hay reexportaciones y desfase entre años (el modelo los recorta a 100 %).`

**G. Barras de estabilidad**
- Título: `Qué tan firme es la asignación de cada país`
- Lectura: `Lectura: Colombia, Honduras, Guatemala y Perú (★) tienen estabilidad de 0,82 a 0,88, de las más altas del estudio. El segmento de consumo interno es el menos seguro: China tiene la estabilidad más baja (0,39). Debajo de 0,70, el país queda dudoso.`

**H. Perfil**
- Título: `Perfil de cada segmento (medianas en unidades originales)`
- Lectura: `Lectura: los segmentos se diferencian sobre todo por escala (364.126 t frente a unas 46.000-52.000 t), por orientación exportadora (12 % frente a 93-95 %) y por tendencia (+2,6 % frente a −1,8 % y −1,2 %). Rendimiento, variabilidad y proporción de arábica separan menos. El segmento más pequeño en producción (3,0 %) es el más distinto en comportamiento; el más grande (90,5 %) es donde están los países de interés.`

**I. Tabla de países**
- Título: `Los 31 países segmentados`
- Lectura: `Lectura: ordena por estabilidad para ver primero los dudosos. Bolivia, China y República Dominicana tienen silueta negativa (se parecen más a otro segmento que al suyo). El segmento de consumo interno es «no comparable» con los exportadores: usa indicadores propios del mercado interno.`

**J. Nota de límites del modelo** (cada línea, un renglón)
- `Límites del modelo`
- `1. Solo 31 países: toda estimación es poco precisa, y las diferencias entre segmentos son optimistas porque los segmentos se formaron con los mismos datos.`
- `2. Estructura débil (silueta 0,18). La solución es sensible a tres decisiones: el recorte de exportado / producido, la inicialización y las variables de producción y exportación. Sin los países con exportado / producido mayor que 1, el ARI cae a 0,29.`
- `3. Sin validación externa ni variables económicas (precios, ingresos, productores, costos): la tipología describe mercado, no causas ni valor.`
- `4. Datos de café verde; año calendario (FAO) frente a año de mercado (USDA); promedios de 5 años.`
- `5. El resultado no depende de los países foco: reentrenando sin ellos la solución no cambia (ARI = 1,000).`
- `Las acciones asociadas a cada segmento son hipótesis de trabajo, no resultados del modelo.`

## 6. Controles y comportamiento

1. **Dos fuentes, una vista.** Los controles C1 y C2 usan `seg`; las tarjetas y la tabla de perfil usan `seg_fijo`. Así, al elegir "Orientados al consumo interno" la dispersión, las barras y la tabla de países se filtran, pero las tarjetas y el perfil no (si no, "% producción del segmento mayor" pasaría a 0 % o 100 %). Comprueba esto al terminar (sección 8).
2. Los filtros de esta página no se mezclan con los de las páginas 1 y 2: sus fuentes son distintas.
3. Con un segmento filtrado, los ejes de F y G quedan fijos (pasos F.6 y G.5), de modo que las comparaciones visuales no se distorsionan.

## 7. Verificación contra BigQuery

Corre estas consultas en la consola de BigQuery (o con `bq query --use_legacy_sql=false`). Son solo de lectura. Sustituye `<tu-proyecto>`.

**1. Esquema: 20 columnas**
```sql
SELECT COUNT(*) AS columnas
FROM `<tu-proyecto>.cafe_global.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name = 'v_segmentacion_paises';
-- esperado: 20
```

**2. Conteo por segmento (13 / 12 / 6) y % de la producción**
```sql
SELECT
  cluster_nombre,
  COUNT(*) AS paises,
  ROUND(100 * SUM(produccion_media_5a_t) / SUM(SUM(produccion_media_5a_t)) OVER (), 1) AS pct_produccion
FROM `<tu-proyecto>.cafe_global.v_segmentacion_paises`
WHERE cluster_nombre IS NOT NULL
GROUP BY cluster_nombre
ORDER BY paises DESC;
-- esperado:
-- Exportadores de mayor escala    13   90.5
-- Exportadores de menor escala    12    6.5
-- Orientados al consumo interno    6    3.0
```

**3. Suma de países, duplicados, estabilidad y silueta**
```sql
SELECT
  COUNT(*)                                 AS paises_total,
  COUNT(DISTINCT iso3)                     AS iso3_unicos,
  COUNTIF(cluster_nombre IS NOT NULL)      AS segmentados,
  COUNTIF(cluster_nombre IS NULL)          AS sin_segmento,
  ROUND(MIN(estabilidad_pais), 2)          AS estabilidad_min,
  ROUND(MAX(estabilidad_pais), 2)          AS estabilidad_max,
  ROUND(AVG(estabilidad_pais), 2)          AS estabilidad_media,
  COUNTIF(estabilidad_pais < 0.70)         AS dudosos,
  ROUND(AVG(silueta_pais), 2)              AS silueta_media,
  COUNTIF(silueta_pais < 0)                AS silueta_negativa
FROM `<tu-proyecto>.cafe_global.v_segmentacion_paises`;
-- esperado: 116 | 116 | 31 | 85 | 0.39 | 0.89 | 0.76 | 9 | 0.18 | 3
-- (13 + 12 + 6 = 31 segmentados; 31 + 85 = 116)
```

**4. Países de menor y mayor estabilidad**
```sql
SELECT iso3, pais, cluster_nombre, ROUND(estabilidad_pais, 3) AS estabilidad
FROM `<tu-proyecto>.cafe_global.v_segmentacion_paises`
WHERE estabilidad_pais IN (
  (SELECT MIN(estabilidad_pais) FROM `<tu-proyecto>.cafe_global.v_segmentacion_paises`),
  (SELECT MAX(estabilidad_pais) FROM `<tu-proyecto>.cafe_global.v_segmentacion_paises`));
-- esperado: CHN (consumo interno) 0.394 y IDN (mayor escala) 0.888
```

**5. Los cuatro países foco**
```sql
SELECT iso3, cluster_nombre, ROUND(estabilidad_pais, 2) AS estabilidad
FROM `<tu-proyecto>.cafe_global.v_segmentacion_paises`
WHERE grupo LIKE 'foco%'
ORDER BY iso3;
-- esperado: COL 0.88, GTM 0.82, HND 0.88, PER 0.87; los cuatro en "Exportadores de mayor escala"
```

**6. Medianas exactas (para comparar con la tabla de perfil)**
```sql
SELECT DISTINCT
  cluster_nombre,
  ROUND(PERCENTILE_CONT(produccion_media_5a_t, 0.5) OVER (PARTITION BY cluster_nombre)) AS med_produccion_t,
  ROUND(PERCENTILE_CONT(rendimiento_medio_5a_t_ha, 0.5) OVER (PARTITION BY cluster_nombre), 2) AS med_rendimiento,
  ROUND(PERCENTILE_CONT(crecimiento_anual_compuesto_10a, 0.5) OVER (PARTITION BY cluster_nombre), 3) AS med_crecimiento,
  ROUND(PERCENTILE_CONT(proporcion_exportada, 0.5) OVER (PARTITION BY cluster_nombre), 2) AS med_exportado,
  ROUND(PERCENTILE_CONT(consumo_interno_sobre_produccion, 0.5) OVER (PARTITION BY cluster_nombre), 2) AS med_consumo
FROM `<tu-proyecto>.cafe_global.v_segmentacion_paises`
WHERE cluster_nombre IS NOT NULL;
-- esperado:
-- mayor escala   364126  0.85  0.026  0.93  0.13
-- menor escala    45988  0.46 -0.018  0.95  0.17
-- consumo interno 52009  0.55 -0.012  0.12  0.95
```

> **Qué se comprobó.** Estos seis resultados se ejecutaron contra la vista real en BigQuery (solo lectura) y coinciden con el informe (`docs/informe_segmentacion_paises.md`) y con DuckDB local. La construcción en Looker (campos, gráficos, colores, controles) **no** se probó: depende de tu versión del editor y de lo que haga tu cuenta.

## 8. Lista de chequeo visual al terminar

- [ ] La tarjeta E1 dice **31**, E2 **90,5 %**, E3 **0,76**, E4 **9** (si E1 dice 116, falta el filtro `Solo segmentados`).
- [ ] Los tres segmentos tienen **siempre el mismo color** en la dispersión, las barras y la leyenda manual: azul = mayor escala, naranja = menor escala, verde = consumo interno. Compruébalo también con un control filtrado.
- [ ] La advertencia de solidez débil (franja B) se ve sin desplazarse y la nota J está completa.
- [ ] Ningún texto va en azul, naranja ni verde; todo en `#191919` o `#666666`.
- [ ] Un solo eje por gráfico; el eje X de la dispersión dice que es log10 de toneladas.
- [ ] Los ejes de la dispersión y de las barras están fijos (X 4–6,6; Y 0–1,3; barras 0–1).
- [ ] Las barras muestran los **31** países (no 10), ordenadas, con la ★ en COL, HND, GTM y PER, y la referencia de 0,70.
- [ ] Los porcentajes salen en %, no como 0,93; la estabilidad y la silueta salen con 2 decimales y coma.
- [ ] La tabla de perfil coincide con la sección 4.1 del informe (con la salvedad de las medianas aproximadas; paso H.5).
- [ ] Elegir "Orientados al consumo interno" en C1 filtra F, G e I y **no** cambia las tarjetas ni el perfil.
- [ ] Sin la ayuda del color, todo se entiende: leyenda manual con nombres, tooltips y la tabla con el nombre del segmento en texto.
- [ ] Todos los componentes alineados a la cuadrícula de 24 px de margen y 16 px de separación; nada sale de los 1280 px.

## 9. Problemas comunes

| Síntoma | Causa y solución |
|---|---|
| "No se pudo conectar a la fuente de datos" / la vista no aparece en la lista | Estás en otra cuenta o proyecto. Usa la cuenta que cargó los datos y busca el proyecto en **Mis proyectos**; si no aparece, escribe el id a mano en **ID de proyecto**. |
| "Access Denied" / "Permission denied" al leer la vista | Hace falta el rol **Lector de datos de BigQuery** sobre el conjunto `cafe_global` y **Usuario de trabajos de BigQuery** sobre el proyecto (para correr la consulta). Si tu proyecto es el *sandbox* (sin facturación), basta con ser el dueño del proyecto. |
| La conexión funcionaba y ahora da "Not found: Table" | En el *sandbox* de BigQuery las **tablas vencen a los 60 días**; la vista sigue existiendo pero apunta a tablas que ya no están. Regenera todo (ver abajo). |
| Todo aparece vacío o con valores raros tras regenerar | Looker guarda en caché: Recurso > Administrar fuentes de datos > **Actualizar campos** y luego recarga (Ctrl+Mayús+R). |
| Los porcentajes salen 0,93 o 9300 % | Formato mal asignado: el campo debe ser **Número con formato Porcentaje**, y los datos ya vienen como fracción. No multipliques por 100 en la fórmula. |
| Una tarjeta muestra 116 en lugar de 31 | Falta el filtro `Solo segmentados` en ese componente. |
| Las tarjetas cambian cuando uso un control | Están en la fuente `seg` y no en `seg_fijo`. Cámbiales la fuente. |
| Las barras se cortan en 10 países | Sube "Filas a mostrar" a 31 en Propiedades del gráfico. |
| Los colores de los segmentos cambian al filtrar | Looker reasigna por posición. Fija los colores por serie (sección 2) o usa el plan B. |

**Regenerar los datos** (desde la raíz del repositorio, con las credenciales de Google ya iniciadas):

```bash
python run_pipeline.py --destino duckdb bigquery --proyecto <tu-proyecto>
python run_segmentacion.py --destino bigquery --proyecto <tu-proyecto>
```

El primero recarga las tablas de la fase 2 (incluye `v_mart_pais_features`); el segundo recalcula la segmentación y recrea `segmentacion_paises` y la vista `v_segmentacion_paises`. Después ejecuta las consultas de la sección 7: deben devolver los mismos resultados (la semilla es fija).

## 10. Compartir

Igual que en la guía de la fase 1: compartir con enlace **solo si la prueba lo pide**. Para la entrega bastan capturas de la página (Archivo > Descargar > PDF). La vista no contiene datos personales: son indicadores agregados por país, de fuentes públicas.

## Supuestos sobre Looker Studio que conviene confirmar al construirlo

- Que el gráfico de dispersión tenga **color por dimensión** y etiquetas de datos (si no, plan B de superposición).
- Que la escala logarítmica no esté disponible en la dispersión (por eso se grafica el logaritmo calculado).
- Que se puedan fijar colores **por valor** en las barras con dimensión de desglose.
- Que las medianas de Looker coincidan con las exactas (paso H.5).
- Que los controles solo afecten a los componentes de su misma fuente de datos (sección 6).
