# Fase 3: segmentación de países productores con K-means

Agrupa a los países productores de café según su perfil de mercado, usando los datos oficiales de la fase 2 (FAOSTAT y USDA). Entrada: la vista `v_mart_pais_features` (una fila por país, ventana de 5 años). Salida: un segmento por país, con medidas de qué tan confiable es esa asignación.

```mermaid
flowchart LR
  M[(v_mart_pais_features<br/>DuckDB o BigQuery)] --> P[preparacion.py<br/>filtros · log · z-score]
  P --> K[modelo.py<br/>elegir k · K-means<br/>estabilidad · Ward · sensibilidad]
  K --> S[salidas.py + graficos.py]
  S --> T[(segmentacion_paises<br/>v_segmentacion_paises)]
  S --> G[4 gráficos PNG + CSV]
  T --> L[Looker Studio]
```

## Resultado (datos de dic-2026)

31 países, 3 segmentos:

| Segmento | n | Producción mediana | Exportado / producido | Rasgo |
|---|---|---|---|---|
| Exportadores de mayor escala | 13 | 364.126 t | 93 % | BRA, VNM, IDN, IND, ETH, **COL, HND, GTM, PER**, NIC, LAO, GIN, UGA |
| Exportadores de menor escala | 12 | 45.988 t | 95 % | Producción más baja, crecimiento −1,8 % anual |
| Orientados al consumo interno | 6 | 52.009 t | 12 % | Consumen el 95 % de lo que producen: BOL, CHN, DOM, MDG, PHL, VEN |

Colombia, Honduras, Guatemala y Perú caen **en el mismo segmento**, con estabilidad por país de 0,82 a 0,88.

### Qué tan sólido es
| Medida | Valor | Lectura |
|---|---|---|
| Silueta (k = 3) | 0,18 | Estructura **débil**: por debajo de 0,25 no hay separación sustancial |
| Estabilidad (ARI medio, 200 remuestreos del 80 %) | 0,59 (P10 = 0,21) | Los límites entre segmentos se mueven con la muestra |
| K-means vs. Ward (ARI) | 0,71 | Coinciden en lo grueso |
| Umbral de producción 20.000 t / 5.000 t (ARI) | 0,92 / 0,69 | Estable al subir el umbral, menos al bajarlo |

Lectura honesta: el segmento de **consumo interno** es el que más se distingue en las variables que lo definen (exporta 12 %, el resto 93-95 %), pero **sus miembros individuales son inseguros**: BOL, CHN y DOM tienen silueta negativa y CHN la estabilidad más baja (0,39). La frontera entre exportadores grandes y pequeños también es difusa. Por eso se publica la estabilidad por país (`g4_estabilidad_paises.png`) y no solo la etiqueta.

Otras pruebas (detalle en el [informe técnico-ejecutivo](../docs/informe_segmentacion_paises.md)): con una sola inicialización por semilla solo el 4 % de las corridas repite la solución; GMM y DBSCAN no la confirman (ARI 0,21 y encuentra un solo grupo); y sin los 3 países con exportado/producido > 1 (IND, KEN, THA) el ARI cae a 0,29. Es un mapa de trabajo, no una clasificación definitiva.

> Informe completo (calidad de datos, alternativas, pruebas, regla de asignación, plan de acción y limitaciones): [`docs/informe_segmentacion_paises.md`](../docs/informe_segmentacion_paises.md). Las cifras salen de `analisis_informe.py`.

## Método
- **Filtro:** al menos 3 años de producción FAO, producción media ≥ 10.000 t y las 7 variables completas. Quedan fuera 85 países, cada uno con su motivo (`segmentacion_paises.motivo_exclusion`). CAF, MWI, TLS y YEM tienen producción suficiente pero no datos USDA.
- **Variables (7):** producción (log10), rendimiento (log10), crecimiento anual a 10 años, variabilidad (coef. de variación), proporción exportada (recortada a [0, 1]), proporción arábica, consumo interno sobre producción (log1p). Se estandarizan (z-score) porque K-means mide distancias. Quedan fuera el área (r = 0,81 con la producción), la participación mundial y las existencias.
- **Elección de k (2 a 6):** silueta máxima entre los k sin clusters de menos de 3 países; si hay siluetas a menos de 0,01, desempata Davies-Bouldin. Con k ≥ 4 aparecen clusters de un solo país (Filipinas).
- **Nombres:** por reglas sobre el perfil, no a ojo (`salidas.nombrar`).
- Semilla fija (42) y clusters numerados por tamaño: la corrida es reproducible.

## Correr

```bash
cd fase3_segmentacion
pip install -r requirements.txt
python run_segmentacion.py                                              # lee ../fase2_datos_reales/cafe.duckdb
python run_segmentacion.py --destino duckdb bigquery --proyecto <ID>   # además carga las tablas de resultados
pytest -q                                                               # tests con clusters sintéticos conocidos
```

Salidas en `outputs/`: `segmentacion_paises.csv`, `segmentacion_perfil.csv`, `segmentacion_evaluacion_k.csv`, `resumen.json` y `graficos/` (mapa PCA, perfil de segmentos, selección de k, estabilidad por país).

## Página para Looker Studio
Fuente: la vista `v_segmentacion_paises` del dataset `cafe_global`. Mapa de países (dimensión País por `iso3`, color por `cluster_nombre`); tabla con `produccion_media_5a_t`, `proporcion_exportada` y `estabilidad_pais`; control de filtro por segmento. Marcar los países con `estabilidad_pais < 0,7` como "frontera".

## Limitaciones
- **Muestra pequeña:** 31 países. K-means asume clusters compactos y de tamaño parecido, y con tan pocos puntos un país puede cambiar de segmento al agregar o quitar uno.
- Los segmentos describen **patrones de mercado, no causas**: no explican por qué un país rinde más.
- FAO y USDA miden café **verde**, no pergamino; no se compara con la encuesta de la fase 1, que además es sintética y queda fuera del modelo.
- El promedio de 5 años oculta los años malos (heladas, roya). La ventana es fija en el mart, así que no se probó una de 3 años.
- Los años de FAO (calendario) y de USDA (año de mercado) no coinciden exactamente.
