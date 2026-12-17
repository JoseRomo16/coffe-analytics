# coffe-analytics

**Analítica de datos para el sector cafetero, de punta a punta:** control de calidad de encuestas a productores, un pipeline reproducible con datos oficiales de FAOSTAT y USDA, y una segmentación de países productores con K-means, con su evidencia de solidez y sus límites.

[![CI](https://github.com/JoseRomo16/coffe-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/JoseRomo16/coffe-analytics/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-local-FFF000?logo=duckdb&logoColor=black)
![BigQuery](https://img.shields.io/badge/BigQuery-nube-4285F4?logo=googlebigquery&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-K--means-F7931E?logo=scikitlearn&logoColor=white)

<table>
  <tr>
    <td width="50%"><img src="fase3_segmentacion/outputs/graficos/g1_mapa_clusters.png" alt="Segmentación de 31 países productores en tres segmentos"></td>
    <td width="50%"><img src="outputs/graficos/g5_calidad_encuestador.png" alt="Calidad de las encuestas por encuestador"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Fase 3.</b> 31 países productores en 3 segmentos</sub></td>
    <td align="center"><sub><b>Fase 1.</b> Calidad del trabajo de campo por encuestador</sub></td>
  </tr>
</table>

> **Sobre los datos.** La fase 1 usa **datos sintéticos** (408 encuestas inventadas con 185 errores sembrados) para poder medir si el control de calidad los detecta. Las fases 2 y 3 usan **datos oficiales abiertos** (FAOSTAT y USDA). Ambos mundos están separados en el código y en las bases de datos.

---

## Resultados

| Fase | Qué resuelve | Resultado |
|---|---|---|
| **1. Control de calidad de encuestas** | ¿Qué encuestas se pueden usar y cuáles hay que revisar? | 408 filas → **286 válidas, 42 con observaciones, 80 excluidas**. Detecta los **185 de 185** errores sembrados. Excel y Python coinciden fila por fila (21 reglas). Un encuestador (ENU07) concentra 30 encuestas con el mismo GPS y duración casi fija. |
| **2. Pipeline de datos oficiales** | ¿Cómo obtener datos globales de café limpios, auditables y listos para un tablero? | 3 fuentes → **116 países**, 5.095 filas FAO y 4.591 filas país-año de USDA, cargados en **DuckDB y BigQuery** con 5 vistas SQL. Un control de calidad con severidad detiene la carga ante errores. En la primera corrida real encontró y corrigió un error que triplicaba los totales mundiales. |
| **3. Segmentación con K-means** | ¿Qué tipos de país productor existen y con quién comparar a los de interés? | **31 países en 3 segmentos** (exportadores de mayor escala, de menor escala y orientados al consumo interno). Estructura **débil** (silueta 0,18; estabilidad ARI 0,59), reportada como tal, con 12 pruebas de robustez. |

**Informe técnico-ejecutivo de la fase 3:** [PDF](docs/informe_segmentacion_paises.pdf) · [Word](docs/informe_segmentacion_paises.docx) · [Markdown](docs/informe_segmentacion_paises.md)

---

## Arquitectura

### Vista general

```mermaid
flowchart LR
  subgraph F1["Fase 1 · Control de calidad"]
    S1[("Encuestas sintéticas<br/>408 filas")] --> Q1["src/qc<br/>21 reglas en 4 niveles"]
    Q1 --> X1["Excel con fórmulas"]
    Q1 --> O1["CSV limpio e indicadores"]
    O1 --> LK1["Looker Studio<br/>tablero de calidad"]
  end

  subgraph F2["Fase 2 · Pipeline de datos oficiales"]
    A["FAOSTAT<br/>vía Our World in Data"] --> E
    B["USDA FAS PSD"] --> E
    E["extract<br/>crudo inmutable + manifiesto sha256"] --> T["transform<br/>ISO3 · toneladas · reporte de calidad"]
    T --> V{"validar<br/>los errores detienen la carga"}
    V --> D[("DuckDB<br/>desarrollo")]
    V --> G[("BigQuery<br/>tablero")]
    D --> M["Vistas SQL<br/>mart de features por país"]
    G --> M
  end

  subgraph F3["Fase 3 · Segmentación"]
    M --> P["preparación<br/>filtros · log · z-score"]
    P --> K["K-means<br/>elección de k · estabilidad · Ward"]
    K --> R[("segmentacion_paises<br/>+ vista para Looker")]
  end

  R --> LK2["Looker Studio"]
  R --> IN["Informe Word y PDF"]
```

### Capas

| Capa | Responsabilidad | Dónde vive |
|---|---|---|
| **Ingesta** | Descarga las fuentes tal cual, con reintentos y validación del archivo. Guarda un manifiesto (URL, fecha, bytes, sha256) y nunca sobrescribe una descarga anterior. | `fase2_datos_reales/etl/extract.py` |
| **Transformación y calidad** | Formato ordenado, unidades homogéneas (toneladas), códigos ISO3, descarte de agregados regionales y reporte de calidad con severidad. | `fase2_datos_reales/etl/transform.py` |
| **Almacenamiento** | Mismas tablas en DuckDB (local) y BigQuery (nube), más Postgres opcional. Los datos sintéticos van a un esquema o dataset aparte. | `fase2_datos_reales/etl/load.py` |
| **Capa semántica** | La lógica de negocio vive en vistas SQL estándar versionadas, no en el tablero. Corren igual en los tres motores. | `fase2_datos_reales/sql/`, `fase3_segmentacion/sql/` |
| **Modelado** | Preparación, K-means, validación de estabilidad, contraste con otros algoritmos y análisis de sensibilidad. | `fase3_segmentacion/seg/` |
| **Consumo** | Tableros en Looker Studio sobre las vistas, informe técnico-ejecutivo y gráficos. | `looker/`, `docs/`, `*/outputs/` |

### Modelo de datos

| Objeto | Tipo | Contenido |
|---|---|---|
| `fao_produccion_pais_anio` | tabla | Producción, rendimiento, área y participación mundial por país y año (1961-2024) |
| `usda_psd_cafe_pais_anio` | tabla | Producción, exportaciones, consumo interno y existencias por país y año de mercado |
| `dim_pais` | tabla | Una fila por país (FAO más los que solo aparecen en USDA) con su grupo |
| `reporte_calidad` | tabla | Resultado de cada regla de calidad, con su severidad |
| `v_fao_paises`, `v_crecimiento_10a`, `v_fao_vs_usda`, `v_usda_balance` | vistas | Insumos del tablero global de café |
| `v_mart_pais_features` | vista | **Una fila por país** con 7 variables de mercado. Es la entrada del modelo |
| `segmentacion_paises`, `v_segmentacion_paises` | tabla y vista | Segmento de cada país, su estabilidad y las variables que lo describen |

### Flujo de cambios

Todo cambio entra por una rama y un pull request. La rama `main` está protegida y exige que el CI pase.

```mermaid
flowchart LR
  R["Rama nueva"] --> PR["Pull request"] --> CI{"CI<br/>ruff + pytest"}
  CI -->|"verde"| MG["Merge a main"]
  CI -->|"rojo"| R
```

---

## Cómo se compone el repositorio

```text
coffe-analytics/
├── src/                          # Fase 1: control de calidad de encuestas
│   ├── qc/                       #   config (21 reglas) · limpieza · reglas · indicadores · gráficos
│   ├── run_qc.py                 #   ejecución reproducible
│   └── construir_excel.py        #   genera el Excel con fórmulas desde las mismas reglas
├── parte_a_excel/                # Excel con fórmulas, formato condicional y cuadre contra Python
├── looker/                       # guía del tablero de calidad en Looker Studio
├── fase2_datos_reales/           # Fase 2: pipeline FAOSTAT + USDA
│   ├── etl/                      #   extract · transform · load · fuentes
│   ├── sql/vistas.sql            #   vistas y mart de features
│   └── run_pipeline.py           #   ejecución: DuckDB, BigQuery o ambos
├── fase3_segmentacion/           # Fase 3: segmentación de países
│   ├── seg/                      #   config · datos · preparacion · modelo · salidas · graficos
│   ├── run_segmentacion.py       #   ejecución y carga de resultados
│   ├── analisis_informe.py       #   análisis complementarios del informe
│   └── outputs/                  #   tablas, gráficos y cifras del informe
├── docs/                         # informe técnico-ejecutivo (md, docx, pdf) y su generador
├── tests/ · */tests/             # pruebas automáticas de las tres fases
├── data/                         # datos sintéticos de la fase 1
└── .github/workflows/ci.yml      # lint y pruebas en cada pull request
```

### Decisiones de diseño

- **Una sola fuente de reglas.** Las 21 reglas de calidad se definen una vez (`src/qc/config.py`) y alimentan tanto a Python como al Excel; una hoja compara ambos resultados fila por fila.
- **Crudo inmutable y auditable.** Cada descarga queda con su manifiesto y su huella sha256. Si algo cambia en la fuente, se descarga de nuevo en otra carpeta.
- **La lógica vive en SQL versionado.** Los tableros leen vistas; cambiar una definición es un pull request, no un clic en un tablero.
- **Los errores detienen la carga.** Las reglas de calidad tienen severidad: un error corta el pipeline antes de que un dato malo llegue al tablero; un aviso se muestra y continúa.
- **Datos sintéticos aparte.** Nunca comparten tabla ni dataset con los oficiales.
- **Honestidad estadística.** La segmentación se publica con su estabilidad por país, sus alternativas descartadas y sus puntos frágiles, no solo con las etiquetas.
- **Verificable sin credenciales.** Los clientes de nube se inyectan, así que la carga a BigQuery se prueba en CI con un cliente simulado.
- **Reproducible.** Semilla fija, clusters numerados por tamaño y generación de informes desde el código.

### Pila tecnológica

| Área | Herramientas |
|---|---|
| Lenguaje y datos | Python 3.12, pandas, NumPy |
| Almacenamiento | DuckDB, BigQuery (Postgres opcional) |
| Modelado | scikit-learn (K-means, GMM, DBSCAN, Ward), SciPy |
| Visualización | Matplotlib, Looker Studio, Excel |
| Calidad e ingeniería | pytest, ruff, GitHub Actions, protección de rama |

---

## Cómo ejecutarlo

```bash
pip install -r requirements-dev.txt

# Fase 1: control de calidad de encuestas
python src/run_qc.py --datos data/raw --salida outputs --clave data/referencia/clave_errores.csv

# Fase 2: descarga los datos oficiales y los carga (DuckDB local; agrega bigquery con --proyecto)
cd fase2_datos_reales && python run_pipeline.py

# Fase 3: segmentación de países
cd ../fase3_segmentacion && python run_segmentacion.py

# Pruebas de todo el repositorio
cd .. && pytest -q
```

La carga a BigQuery necesita un proyecto de Google Cloud y credenciales (`gcloud auth application-default login`). Los pasos están en [`fase2_datos_reales/README.md`](fase2_datos_reales/README.md).

---

## Documentación

| Documento | Contenido |
|---|---|
| [Fase 2: datos reales](fase2_datos_reales/README.md) | Fuentes, validaciones, lecciones de la primera corrida, mart de features y BigQuery |
| [Fase 3: segmentación](fase3_segmentacion/README.md) | Método, resultados, solidez del modelo y limitaciones |
| [Informe técnico-ejecutivo](docs/informe_segmentacion_paises.pdf) | Versión completa de la fase 3: calidad de datos, alternativas, pruebas, regla de asignación y plan de acción (también en [Word](docs/informe_segmentacion_paises.docx)) |
| [Conclusiones de la fase 1](docs/conclusiones.md) | Hallazgos, limitaciones, recomendación y nota de uso de IA |
| [Guía de Looker Studio](looker/guia_looker_studio.md) | Tablero de calidad de las encuestas, paso a paso |

---

## Alcance y límites

- La **fase 1 es un ejercicio sobre datos inventados**: sirve para demostrar el método de control de calidad, no para sacar conclusiones sobre productores reales.
- La **segmentación describe patrones de mercado, no causas**. Con 31 países la estructura es débil y algunos países cambian de segmento según la muestra; el informe lo cuantifica.
- FAO y USDA miden **café verde** y con calendarios distintos; no son comparables directamente con una encuesta de café pergamino.
- Faltan variables económicas (precios, ingresos, número de productores) y una variable externa para validar los segmentos. Están como trabajo pendiente en el informe.
- Las tablas del sandbox de BigQuery vencen a los 60 días; el pipeline se vuelve a ejecutar con un solo comando.
