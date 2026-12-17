# Parte C — Tablero en Looker Studio (paso a paso)

Fuentes de datos (generadas por `python src/run_qc.py`):

| Archivo | Filas | Para qué |
|---|---|---|
| `outputs/looker_base_limpia.csv` | 328 | Página 1: indicadores (solo encuestas no excluidas) |
| `outputs/looker_calidad.csv` | 408 | Página 2: calidad del trabajo de campo (todas las filas, con decisión y motivo) |

Los dos usan **punto decimal**, sin nombres de productores ni coordenadas GPS (no hace falta subir datos personales a la nube).

## 1. Subir a Google Sheets (5 min)

1. Crea una hoja nueva en sheets.new.
2. **Antes de importar:** Archivo > Configuración > Configuración regional = **Estados Unidos**. Si la dejas en Colombia, Sheets lee `4.0459` como texto o como 40.459 porque espera coma decimal.
3. Archivo > Importar > Subir `looker_base_limpia.csv` > "Reemplazar hoja actual". Renombra la pestaña `base_limpia`.
4. Archivo > Importar > `looker_calidad.csv` > "Insertar hojas nuevas". Pestaña `calidad`.
5. Comprueba: `precio_usd_kg` debe estar alineado a la derecha (número) y valer ~4.

## 2. Conectar en Looker Studio (3 min)

1. lookerstudio.google.com > Crear > Informe > conector **Hojas de cálculo de Google** > tu hoja > pestaña `base_limpia` > "Usar la primera fila como encabezados" > Agregar.
2. Recurso > Administrar fuentes de datos > Editar. Revisa los tipos:
   - `usa_fertilizante`, `usa_pesticidas`, `riesgo_trabajo_infantil`: **Número**, agregación Promedio.
   - `pais`: tipo **Geográfico > País**; `region`: Texto.
   - `fecha_encuesta`: **Fecha (AAAAMMDD)**.
3. Agrega los campos calculados (botón "Agregar un campo"):

| Campo | Fórmula | Formato |
|---|---|---|
| `Encuestas válidas` | `COUNT_DISTINCT(survey_id)` | Número |
| `% usa fertilizante` | `AVG(usa_fertilizante)` | Porcentaje |
| `% usa pesticidas` | `AVG(usa_pesticidas)` | Porcentaje |
| `Precio USD/kg` | `AVG(precio_usd_kg)` | Número, 2 decimales |
| `Rendimiento mediano kg/ha` | `MEDIAN(rendimiento_kg_ha)` | Número, 0 decimales |
| `% alerta trabajo infantil` | `AVG(riesgo_trabajo_infantil)` | Porcentaje |

> Por qué `AVG` de una columna 1/0 da un porcentaje: el promedio de 1 y 0 es la proporción de unos. Los vacíos no cuentan, así que el denominador es "quienes respondieron".

## 3. Página 1 — Indicadores (15 min)

Tamaño de página 1200 × 900. Distribución:

```
┌──────────────────────────────────────────────────────────────────────┐
│ Prácticas en fincas cafeteras · oct–nov 2026       [Filtro: país ▼]  │
│ Corte: 30-nov-2026. Solo encuestas válidas (328 de 408).             │
├──────────────┬──────────────┬──────────────┬─────────────────────────┤
│ Encuestas    │ % usa        │ Precio       │ Rendimiento mediano     │
│ válidas 328  │ fertiliz. 64%│ USD/kg 4,20  │ 1.026 kg/ha             │
├──────────────┴──────────────┴──────────────┴─────────────────────────┤
│ Barras: % fertilizante por región    │ Barras: rendimiento mediano   │
├──────────────────────────────────────┼───────────────────────────────┤
│ Barras: % alerta trabajo infantil    │ Tabla por encuestador         │
└──────────────────────────────────────┴───────────────────────────────┘
```

1. **Cuadros de resultados** (Insertar > Cuadro de resultados): `Encuestas válidas`, `% usa fertilizante`, `Precio USD/kg`, `Rendimiento mediano kg/ha`.
2. **Gráfico de barras** (Insertar > Gráfico de barras): dimensión `region`; métrica `% usa fertilizante`; ordenar descendente por la métrica. Duplícalo y cambia la métrica a `Rendimiento mediano kg/ha`. Un indicador por gráfico: no mezcles % y kg/ha en el mismo eje.
3. **Tabla** (Insertar > Tabla): dimensión `enumerator_id`; métricas `Record Count` (o `Encuestas válidas`) y `duracion_min` con agregación Promedio. Activa "Mapa de calor" en la duración.
4. **Control de filtro** (Agregar un control > Lista desplegable): campo `pais`. Colócalo arriba a la derecha; filtra todos los gráficos de la página.
5. **Texto** (Insertar > Texto): título y la nota "Corte: 30-nov-2026. Solo incluye encuestas válidas (328 de 408). Datos sintéticos de práctica."

## 4. Página 2 — Calidad del trabajo de campo (opcional, 5 min)

Página > Nueva página. Agrega la fuente `calidad` (pestaña de la misma hoja).

- Cuadro de resultados: `AVG(excluida)` como "% excluidas" (debe dar 19,6%).
- Barras: dimensión `enumerator_id`, métrica `AVG(excluida)`, orden descendente → ENU07 aparece con 100%.
- Tabla: `survey_id`, `enumerator_id`, `decision`, `motivo`, con filtro `decision = Excluida`.

## 5. Compartir

Compartir > "Cualquier persona con el enlace puede ver" **solo si la prueba lo pide**. Para la entrega basta con capturas (Archivo > Descargar > PDF).

## Si no alcanzas a hacer Looker

Mismo tablero en Google Sheets: tabla dinámica por `region` (promedio de `usa_fertilizante`, mediana no existe en dinámicas → usa `=MEDIAN(FILTER(rendimiento_kg_ha; region="Huila"))`), gráficos de barras desde la dinámica y un "Control de filtro" (Datos > Agregar un control de filtro) por `pais`. Para pasarlo a Looker solo cambias el origen: la hoja ya queda conectada.
