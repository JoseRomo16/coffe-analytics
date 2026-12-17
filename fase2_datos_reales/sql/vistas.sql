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
