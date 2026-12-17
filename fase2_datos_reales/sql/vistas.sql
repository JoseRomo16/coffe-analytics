-- Vistas para Looker Studio. SQL estándar: corre igual en BigQuery, Postgres y DuckDB.
-- {ds} se reemplaza por el dataset/esquema (`proyecto.dataset`. en BigQuery, cafe. en Postgres, vacío en DuckDB).
-- Looker se conecta a estas vistas, no a las tablas: así la lógica de negocio queda versionada en Git.

-- 1. Producción, rendimiento, área y participación mundial por país y año (FAOSTAT)
CREATE OR REPLACE VIEW {ds}v_fao_paises AS
SELECT
  f.iso3,
  f.pais,
  d.pais_es,
  d.grupo,
  f.anio,
  f.produccion_t,
  f.rendimiento_t_ha,
  f.area_cosechada_ha,
  f.participacion_mundial,
  RANK() OVER (PARTITION BY f.anio ORDER BY f.produccion_t DESC) AS ranking_mundial
FROM {ds}fao_produccion_pais_anio f
JOIN {ds}dim_pais d ON d.iso3 = f.iso3
WHERE f.produccion_t IS NOT NULL;

-- 2. Crecimiento en los últimos 10 años con datos (tasa anual compuesta)
CREATE OR REPLACE VIEW {ds}v_crecimiento_10a AS
WITH ultimo AS (
  SELECT MAX(anio) AS anio_final FROM {ds}fao_produccion_pais_anio WHERE produccion_t IS NOT NULL
)
SELECT
  f1.iso3,
  f1.pais,
  d.pais_es,
  d.grupo,
  f0.anio AS anio_base,
  f1.anio AS anio_final,
  f0.produccion_t AS produccion_base_t,
  f1.produccion_t AS produccion_final_t,
  f1.produccion_t / NULLIF(f0.produccion_t, 0) - 1 AS variacion_total,
  POWER(f1.produccion_t / NULLIF(f0.produccion_t, 0), 1.0 / 10) - 1 AS crecimiento_anual_compuesto,
  f0.rendimiento_t_ha AS rendimiento_base_t_ha,
  f1.rendimiento_t_ha AS rendimiento_final_t_ha,
  f1.area_cosechada_ha - f0.area_cosechada_ha AS cambio_area_ha
FROM {ds}fao_produccion_pais_anio f1
CROSS JOIN ultimo u
JOIN {ds}fao_produccion_pais_anio f0 ON f0.iso3 = f1.iso3 AND f0.anio = u.anio_final - 10
JOIN {ds}dim_pais d ON d.iso3 = f1.iso3
WHERE f1.anio = u.anio_final;

-- 3. Triangulación FAO vs. USDA (control de calidad entre fuentes)
--    FAO usa año calendario; USDA usa año de mercado (p. ej. 2023 = campaña 2023/24). La comparación es aproximada.
CREATE OR REPLACE VIEW {ds}v_fao_vs_usda AS
SELECT
  f.iso3,
  f.pais,
  d.pais_es,
  d.grupo,
  f.anio,
  f.produccion_t AS produccion_fao_t,
  u.produccion_t AS produccion_usda_t,
  (u.produccion_t - f.produccion_t) / NULLIF(f.produccion_t, 0) AS diferencia_usda_vs_fao
FROM {ds}fao_produccion_pais_anio f
JOIN {ds}usda_psd_cafe_pais_anio u ON u.iso3 = f.iso3 AND u.anio_mercado = f.anio
JOIN {ds}dim_pais d ON d.iso3 = f.iso3;

-- 4. Balance USDA: producción, exportación y consumo interno (incluye el pronóstico de la campaña en curso)
CREATE OR REPLACE VIEW {ds}v_usda_balance AS
SELECT
  u.iso3,
  u.pais,
  d.pais_es,
  d.grupo,
  u.anio_mercado,
  u.produccion_t,
  u.produccion_arabica_t,
  u.produccion_robusta_t,
  u.exportaciones_t,
  u.consumo_interno_t,
  u.existencias_finales_t,
  u.exportaciones_t / NULLIF(u.produccion_t, 0) AS proporcion_exportada,
  u.produccion_arabica_t / NULLIF(u.produccion_t, 0) AS proporcion_arabica
FROM {ds}usda_psd_cafe_pais_anio u
JOIN {ds}dim_pais d ON d.iso3 = u.iso3;

-- 5. Mart de features: una fila por país, lista para segmentación (fase 3, K-means) y para Looker.
--    Ventana de 5 años que termina en el último año FAO con datos. Las razones USDA se calculan como
--    razón de sumas (no promedio de razones) para que un año chico no pese igual que uno grande.
--    Países sin datos USDA (o sin FAO) quedan con NULL en esas columnas; el modelo decide cómo tratarlos.
CREATE OR REPLACE VIEW {ds}v_mart_pais_features AS
WITH ref AS (
  SELECT MAX(anio) AS anio_ref FROM {ds}fao_produccion_pais_anio WHERE produccion_t IS NOT NULL
),
fao_w AS (
  SELECT
    f.iso3,
    COUNT(f.produccion_t) AS n_anios_fao,
    AVG(f.produccion_t) AS produccion_media_5a_t,
    AVG(f.rendimiento_t_ha) AS rendimiento_medio_5a_t_ha,
    AVG(f.area_cosechada_ha) AS area_media_5a_ha,
    AVG(f.participacion_mundial) AS participacion_mundial_media_5a
  FROM {ds}fao_produccion_pais_anio f
  CROSS JOIN ref r
  WHERE f.anio BETWEEN r.anio_ref - 4 AND r.anio_ref
  GROUP BY f.iso3
),
base AS (  -- media de 5 años que termina 10 años antes: punto de partida del crecimiento
  SELECT f.iso3, AVG(f.produccion_t) AS produccion_media_base_t
  FROM {ds}fao_produccion_pais_anio f
  CROSS JOIN ref r
  WHERE f.anio BETWEEN r.anio_ref - 14 AND r.anio_ref - 10
  GROUP BY f.iso3
),
vol AS (   -- coeficiente de variación de la producción en 10 años: qué tan inestable es el país
  SELECT
    f.iso3,
    STDDEV_SAMP(f.produccion_t) / NULLIF(AVG(f.produccion_t), 0) AS coef_variacion_produccion_10a
  FROM {ds}fao_produccion_pais_anio f
  CROSS JOIN ref r
  WHERE f.anio BETWEEN r.anio_ref - 9 AND r.anio_ref
  GROUP BY f.iso3
),
usda_w AS (
  SELECT
    u.iso3,
    SUM(u.exportaciones_t) / NULLIF(SUM(u.produccion_t), 0) AS proporcion_exportada,
    SUM(u.produccion_arabica_t) / NULLIF(SUM(u.produccion_t), 0) AS proporcion_arabica,
    SUM(u.consumo_interno_t) / NULLIF(SUM(u.produccion_t), 0) AS consumo_interno_sobre_produccion,
    SUM(u.existencias_finales_t) / NULLIF(SUM(u.produccion_t), 0) AS existencias_sobre_produccion
  FROM {ds}usda_psd_cafe_pais_anio u
  CROSS JOIN ref r
  WHERE u.anio_mercado BETWEEN r.anio_ref - 4 AND r.anio_ref
  GROUP BY u.iso3
)
SELECT
  d.iso3,
  d.pais,
  d.pais_es,
  d.grupo,
  r.anio_ref,
  w.n_anios_fao,
  w.produccion_media_5a_t,
  w.rendimiento_medio_5a_t_ha,
  w.area_media_5a_ha,
  w.participacion_mundial_media_5a,
  -- media 5a actual vs. media 5a de hace 10 años. No exige un año exacto, así que no pierde países cuyo
  -- último dato es anterior al máximo global (p. ej. Nicaragua sin 2024), como hace v_crecimiento_10a.
  POWER(w.produccion_media_5a_t / NULLIF(b.produccion_media_base_t, 0), 1.0 / 10) - 1 AS crecimiento_anual_compuesto_10a,
  v.coef_variacion_produccion_10a,
  s.proporcion_exportada,
  s.proporcion_arabica,
  s.consumo_interno_sobre_produccion,
  s.existencias_sobre_produccion
FROM {ds}dim_pais d
CROSS JOIN ref r
LEFT JOIN fao_w w ON w.iso3 = d.iso3
LEFT JOIN vol v ON v.iso3 = d.iso3
LEFT JOIN base b ON b.iso3 = d.iso3
LEFT JOIN usda_w s ON s.iso3 = d.iso3;
