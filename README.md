# Coffee Survey QC & Global Coffee Analytics

[![CI](https://github.com/JoseRomo16/coffe-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/JoseRomo16/coffe-analytics/actions/workflows/ci.yml)

Proyecto de práctica para el rol **Junior Data Analyst – Latin America** (análisis de datos agrícolas y control de calidad de encuestas): control de calidad de encuestas a productores de café en Excel y Python, tablero en Looker Studio y, en una segunda fase, un pipeline con datos oficiales de FAOSTAT y USDA cargados en una base de datos.

> Fase 1 usa **datos sintéticos** (408 encuestas inventadas con 185 errores sembrados). La prueba es una inferencia a partir de la vacante, no la prueba real de ninguna organización.

## Resultado en una línea

408 filas → **80 excluidas, 42 válidas con observaciones, 286 válidas**. Se detectan los 185 errores sembrados; Excel y Python dan exactamente lo mismo (21 reglas × 408 filas). El hallazgo principal: el encuestador **ENU07** tiene 30 encuestas con el mismo punto GPS, duración casi fija y respuestas repetidas → backcheck.

## Estructura

```
├── data/raw/                       # base de encuestas, muestra, límites GPS, tasas de cambio (sintéticos)
├── parte_a_excel/
│   └── control_calidad_encuestas.xlsx   # Parte A: hoja qc con fórmulas, formato condicional,
│                                        # resumen por encuestador, indicadores, reglas y cuadre con Python
├── src/
│   ├── qc/config.py                # parámetros del protocolo y catálogo de 21 reglas (una sola fuente de verdad)
│   ├── qc/limpieza.py              # estandarización: región, Sí/No, coma decimal, unidades, precio por carga
│   ├── qc/reglas.py                # marcas EXCLUIR / INVALIDO / REVISAR / CORREGIDO + detector de encuestador
│   ├── qc/indicadores.py           # indicadores por región con denominadores explícitos
│   ├── qc/graficos.py              # 5 gráficos PNG
│   ├── run_qc.py                   # Parte B: python src/run_qc.py
│   └── construir_excel.py          # genera el Excel con fórmulas a partir de las mismas reglas
├── tests/test_qc.py                # pytest: totales, 185/185 errores, ENU07, rangos plausibles
├── outputs/                        # base_limpia.csv, filas_marcadas.csv, indicadores, gráficos, CSV para Looker
├── looker/guia_looker_studio.md    # Parte C paso a paso
├── docs/conclusiones.md            # Parte D: conclusiones, limitaciones, recomendación y nota de uso de IA
├── docs/informe_segmentacion_paises.md  # informe técnico-ejecutivo de la fase 3 (K-means de países)
├── fase2_datos_reales/             # ETL FAOSTAT (vía OWID) + USDA PSD → DuckDB/BigQuery/Postgres → Looker
└── fase3_segmentacion/             # K-means de países productores sobre el mart de la fase 2
```

## Correr

```bash
pip install -r requirements.txt
python src/run_qc.py --datos data/raw --salida outputs --clave data/referencia/clave_errores.csv
python src/construir_excel.py        # vuelve a generar el Excel (abrirlo en Excel recalcula las fórmulas)
pytest -q                            # fases 1, 2 y 3 (el CI corre lo mismo en cada PR)

# Fase 2: datos reales de FAOSTAT y USDA
cd fase2_datos_reales && python run_pipeline.py

# Fase 3: segmentación de países (lee el mart de la fase 2)
cd ../fase3_segmentacion && python run_segmentacion.py
```

Más detalle: [`fase2_datos_reales/README.md`](fase2_datos_reales/README.md) (fuentes, validaciones, mart de features, BigQuery) y [`fase3_segmentacion/README.md`](fase3_segmentacion/README.md) (K-means, resultados y limitaciones).

## Flujo de trabajo

`main` está protegida: todo cambio entra por una rama, un pull request y el CI (`ruff` + `pytest`) en verde.

## Decisiones de diseño

- **Cuatro niveles de marca.** EXCLUIR (la encuesta no entra), INVALIDO (se anula solo el valor imposible y la encuesta sigue), REVISAR (se mantiene y se pide verificación), CORREGIDO (estandarización automática). Así no se pierde una encuesta entera por un área mal digitada.
- **Denominadores explícitos.** "Recibidas" excluye copias exactas (403, no 408); los porcentajes usan solo quienes respondieron.
- **Una sola fuente de reglas.** `src/qc/config.py` alimenta Python y el constructor del Excel; la hoja `reglas` compara filas Excel vs. Python y la hoja `indicadores_region` cuadra cada indicador.
- **Encuestador sospechoso con datos, no a ojo.** Desviación de GPS < 1 km, de duración < 3 min y de árboles de sombra < 5 al mismo tiempo. Solo ENU07 cumple las tres.
- **Privacidad.** Los CSV para Looker no llevan coordenadas GPS.

## Cómo contarlo en 2 minutos

1. Recibí 408 encuestas; antes de calcular nada revisé calidad con 21 reglas en cuatro niveles.
2. Excluí 80 (20 %). La causa más grande no fue un error de digitación sino un patrón: ENU07 en Huila, 30 encuestas con el mismo GPS y 32-35 minutos cada una. Recomiendo backcheck de 10 al azar.
3. Con las 328 usables: el uso de fertilizante va de 42 % (Cajamarca) a 77 % (Nariño); el rendimiento mediano de 791 a 1.369 kg/ha; la alerta de trabajo infantil está entre 16 % y 21 % en todas las regiones, pero con ~50 encuestas por región el margen es ±11 puntos, así que no se puede ordenar regiones por ese indicador.
4. Lo hice reproducible: las mismas reglas en Excel y en Python dan el mismo resultado fila por fila, y los tests lo verifican.
