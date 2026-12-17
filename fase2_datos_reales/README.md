# Fase 2 — Café global con datos oficiales (FAOSTAT + USDA) → base de datos → Looker Studio

Pipeline ETL reproducible que descarga datos oficiales de acceso abierto, los limpia con las mismas ideas de control de calidad de la práctica, los carga en una base de datos y deja vistas SQL listas para Looker Studio.

```mermaid
flowchart LR
  A[FAOSTAT vía OWID<br/>producción y rendimiento<br/>1961–último año] --> E
  B[USDA FAS PSD<br/>producción, exportación,<br/>consumo, existencias] --> E
  E[extract.py<br/>data/raw/AAAA-MM-DD<br/>+ manifest.json sha256] --> T[transform.py<br/>toneladas, ISO3,<br/>reporte de calidad]
  T --> L[load.py]
  L --> DB[(BigQuery<br/>o Postgres / DuckDB)]
  DB --> V[vistas SQL<br/>sql/vistas.sql]
  V --> LS[Looker Studio]
```

## Fuentes

| Fuente | Qué trae | Unidad original | Acceso |
|---|---|---|---|
| FAOSTAT (QCL, ítem 656 *Coffee, green*) vía Our World in Data | Producción y rendimiento por país y año | toneladas; t/ha | CSV directo, sin clave |
| USDA FAS — PSD Online, café | Producción (arábica/robusta), exportaciones, consumo interno, existencias finales; incluye el pronóstico de la campaña en curso | miles de bolsas de 60 kg, por año de mercado | ZIP con CSV, sin clave |

Notas de interpretación (importantes en una entrevista):

- **Unidades.** FAO y USDA reportan **café verde** (oro). La encuesta de la práctica pide **pergamino seco**. No son comparables sin un factor de conversión; para Colombia se usa el factor de rendimiento de la FNC. Por eso la fase 2 no mezcla las dos bases en un mismo indicador.
- **Área.** PSD de café no publica hectáreas (reporta árboles en algunos países). El área sale de FAOSTAT: área cosechada = producción ÷ rendimiento.
- **Años.** FAO usa año calendario; USDA usa año de mercado (2023 = campaña 2023/24, que cambia por país). La vista `v_fao_vs_usda` es una triangulación aproximada, útil para detectar diferencias grandes, no para cuadrar al 100 %.
- **Agregados.** OWID incluye filas como "World" o "South America (FAO)". El ETL usa "World" solo para la participación mundial y descarta los demás agregados para no contar doble.

## Correr

```bash
cd fase2_datos_reales
pip install -r requirements.txt
python run_pipeline.py                              # descarga + DuckDB local (cafe.duckdb)
python run_pipeline.py --destino duckdb bigquery --proyecto <ID>   # ambos a la vez
pytest -q                                           # pruebas con archivos de muestra (sin internet)
```

Salidas en `data/processed/`: `dim_pais`, `fao_produccion_pais_anio`, `fao_produccion_mundial`, `usda_psd_cafe_largo`, `usda_psd_cafe_pais_anio` y `reporte_calidad`.

### Qué produce con datos reales (descarga de dic-2026)

| Tabla | Filas | Notas |
|---|---|---|
| `dim_pais` | 116 | 84 países FAO + países que solo aparecen en USDA (consumidores/importadores) |
| `fao_produccion_pais_anio` | 5.095 | 1961–2024, solo códigos ISO3 de tres letras |
| `usda_psd_cafe_pais_anio` | 4.591 | año de mercado 1960–2026 (los últimos son pronóstico) |

### Control de calidad con severidad

`reporte_calidad` tiene una columna `severidad`. Si una regla `error` tiene filas, **el pipeline no carga nada** (`--permitir-errores` lo fuerza). Los `aviso` se muestran y siguen.

| Severidad | Reglas |
|---|---|
| error | llave (iso3, año) duplicada · producción negativa · país USDA sin ISO3 · unidad distinta de 1000 bolsas de 60 kg · valor negativo |
| aviso | producción sin rendimiento · rendimiento > 4 t/ha · países + entidades históricas vs. total mundial (±0,5 %) |

Además el ETL falla (no carga columnas vacías) si USDA renombra un atributo o trae llaves repetidas, y la descarga rechaza archivos que no sean ZIP/CSV válidos.

### Lecciones de la primera corrida real

- OWID incluye agregados con códigos `FAO_*` (Américas, Asia…) además de `OWID_*`. Filtrar solo `OWID_*` los contaba como países y la suma daba 3 veces el total mundial. Ahora solo pasan códigos ISO3 de tres letras.
- La diferencia con el total mundial en los años 60–90 es exactamente "Ethiopia (former)", entidad que ya no existe. Se suma aparte.
- 31 países de USDA no existen en FAO (no producen café) y se mapean a mano en `fuentes.py`. "European Union" se excluye a propósito por ser un agregado.

### Mart para modelado (`v_mart_pais_features`)

Una fila por país con una ventana de 5 años que termina en el último año FAO: producción, rendimiento, área, participación mundial, crecimiento a 10 años, coeficiente de variación y, de USDA, proporción exportada, arábica, consumo interno y existencias (razones de sumas). 78 países tienen al menos 3 años de producción FAO y 40 tienen USDA; el resto queda con NULL, y los países minúsculos producen cocientes extremos. Es la entrada de la fase 3 (K-means) y ahí se decide el filtro y la transformación.

Si una URL cambia (OWID y USDA a veces renombran archivos), edita `etl/fuentes.py`. Si una descarga falla, descarga el archivo a mano desde la página de la fuente, déjalo en `data/raw/AAAA-MM-DD/` con el nombre de `fuentes.py` y corre `python run_pipeline.py --sin-descarga --raw data/raw/AAAA-MM-DD`.

## Base de datos recomendada: BigQuery sandbox (gratis, sin tarjeta)

Looker Studio se conecta a BigQuery de forma nativa y el sandbox no pide tarjeta de crédito. Límites del sandbox: 10 GB de almacenamiento, 1 TB de consultas al mes y **las tablas y vistas vencen a los 60 días** (vuelve a correr el pipeline o activa facturación para quitar el vencimiento). No permite DML (`INSERT`/`UPDATE`); el pipeline no lo usa: carga con *load jobs* que reemplazan la tabla.

1. Entra a console.cloud.google.com/bigquery con tu cuenta de Google y crea un proyecto (p. ej. `cafe-analytics-jose`). Se activa el sandbox.
2. Instala la CLI de Google Cloud y autentícate: `gcloud auth application-default login`.
3. `pip install google-cloud-bigquery pyarrow db-dtypes`
4. `python run_pipeline.py --destino duckdb bigquery --proyecto cafe-analytics-jose --dataset cafe_global`
5. En BigQuery verás las tablas y las vistas `v_fao_paises`, `v_crecimiento_10a`, `v_fao_vs_usda`, `v_usda_balance` y `v_mart_pais_features`. La base limpia de la práctica (**datos sintéticos**) va aparte, en el dataset `cafe_global_practica`, para que no se mezcle con los datos oficiales.

> La carga a BigQuery está probada con un cliente simulado y las vistas se validaron como SQL de BigQuery, pero la primera carga en vivo depende de tus credenciales.

**Alternativa Postgres (Supabase, Neon, etc.):** `DATABASE_URL=postgresql://usuario:clave@host:5432/postgres python run_pipeline.py --destino postgres`. Looker Studio necesita llegar al servidor por internet; en Supabase usa la cadena de conexión del *connection pooler* si la conexión directa no funciona desde Looker.

## Tablero en Looker Studio

Crear > Informe > conector **BigQuery** > Mis proyectos > `cafe_global` > `v_fao_paises`. Agrega las otras vistas como fuentes adicionales (Recurso > Administrar fuentes de datos). Looker Studio no lee DuckDB: DuckDB sirve para desarrollar y modelar, BigQuery para el tablero.

| Página | Elementos | Fuente |
|---|---|---|
| 1. Panorama mundial | Mapa geográfico (dimensión `pais`, tipo País; métrica `produccion_t`) · serie de tiempo de producción mundial · tabla top 10 con `ranking_mundial` · control de año | `v_fao_paises` |
| 2. Países foco | Serie de tiempo de producción y de rendimiento (dos gráficos, no doble eje) para COL, HND, GTM, PER con filtro `grupo = foco (práctica)` · barras de `crecimiento_anual_compuesto` | `v_fao_paises`, `v_crecimiento_10a` |
| 3. Mercado (USDA) | Barras apiladas arábica/robusta · `proporcion_exportada` por país · último año de mercado marcado como pronóstico | `v_usda_balance` |
| 4. Calidad de datos | Tabla `reporte_calidad` · dispersión FAO vs. USDA con `diferencia_usda_vs_fao` | `reporte_calidad`, `v_fao_vs_usda` |

Campos calculados útiles: `Producción (millones de t) = SUM(produccion_t) / 1000000`; `Participación mundial = SUM(produccion_t) / SUM(produccion_mundial_t)` si usas la tabla con el total.

Cita en el pie del tablero: *FAO (2025) – with major processing by Our World in Data; USDA Foreign Agricultural Service, PSD Online. Fecha de descarga: ver manifest.json.*
