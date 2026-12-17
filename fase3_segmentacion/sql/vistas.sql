-- Vista de la segmentación para Looker Studio: cada país con su cluster y las variables que lo describen.
-- {ds} se reemplaza igual que en la fase 2 (`proyecto.dataset`. en BigQuery, vacío en DuckDB).
-- Requiere v_mart_pais_features (fase 2) y segmentacion_paises (esta fase) en el mismo dataset.
CREATE OR REPLACE VIEW {ds}v_segmentacion_paises AS
SELECT
  s.iso3,
  s.pais,
  s.grupo,
  s.segmentado,
  s.cluster,
  s.cluster_nombre,
  s.distancia_centroide,
  s.silueta_pais,
  s.estabilidad_pais,
  s.pc1,
  s.pc2,
  s.motivo_exclusion,
  m.anio_ref,
  m.produccion_media_5a_t,
  m.rendimiento_medio_5a_t_ha,
  m.crecimiento_anual_compuesto_10a,
  m.coef_variacion_produccion_10a,
  m.proporcion_exportada,
  m.proporcion_arabica,
  m.consumo_interno_sobre_produccion
FROM {ds}segmentacion_paises s
LEFT JOIN {ds}v_mart_pais_features m ON m.iso3 = s.iso3;
