import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_segmentacion  # noqa: E402
from seg import salidas  # noqa: E402
from test_modelo import mart_sintetico  # noqa: E402


@pytest.fixture(scope="module")
def mart():
    m, _ = mart_sintetico()
    extra = pd.DataFrame([  # un país sin datos USDA y uno pequeño: deben salir como no segmentados, con motivo
        {"iso3": "XXX", "n_anios_fao": 5, "produccion_media_5a_t": 100_000.0, "rendimiento_medio_5a_t_ha": 0.8,
         "crecimiento_anual_compuesto_10a": 0.01, "coef_variacion_produccion_10a": 0.1, "proporcion_exportada": None,
         "proporcion_arabica": None, "consumo_interno_sobre_produccion": None},
        {"iso3": "YYY", "n_anios_fao": 5, "produccion_media_5a_t": 500.0, "rendimiento_medio_5a_t_ha": 0.8,
         "crecimiento_anual_compuesto_10a": 0.01, "coef_variacion_produccion_10a": 0.1, "proporcion_exportada": 0.9,
         "proporcion_arabica": 0.9, "consumo_interno_sobre_produccion": 0.1},
    ])
    m = pd.concat([m, extra], ignore_index=True)
    m["pais"] = m["iso3"]
    m["grupo"] = "resto"
    m["anio_ref"] = 2024
    return m


@pytest.fixture(scope="module")
def resultado(mart):
    return run_segmentacion.ejecutar(mart, remuestreos=20)


def test_nombrar_por_reglas():
    perfil = pd.DataFrame({"proporcion_exportada": [0.9, 0.95, 0.1, 0.9],
                           "produccion_media_5a_t": [300_000, 40_000, 50_000, 100_000]}, index=[0, 1, 2, 3])
    n = salidas.nombrar(perfil)
    assert n[2] == "Orientados al consumo interno"
    assert n[0] == "Exportadores de mayor escala" and n[1] == "Exportadores de menor escala"
    assert n[3].startswith("Exportadores de escala intermedia")


def test_ejecutar_recupera_tres_segmentos_y_registra_excluidos(resultado):
    t = resultado["tabla"].set_index("iso3")
    assert resultado["resumen"]["k"] == 3 and resultado["resumen"]["n_segmentados"] == 30
    assert t["segmentado"].sum() == 30 and len(t) == 32
    assert "sin dato" in t.loc["XXX", "motivo_exclusion"] and "producción media" in t.loc["YYY", "motivo_exclusion"]
    assert pd.isna(t.loc["XXX", "cluster"]) and t.loc["G000", "cluster_nombre"]
    assert set(t.columns) >= {"cluster", "cluster_nombre", "distancia_centroide", "silueta_pais", "estabilidad_pais",
                              "pc1", "pc2", "motivo_exclusion", "k"}


def test_guardar_escribe_tablas_resumen_y_graficos(resultado, tmp_path):
    tablas = run_segmentacion.guardar(resultado, tmp_path)
    assert set(tablas) == {"segmentacion_paises", "segmentacion_perfil", "segmentacion_evaluacion_k"}
    for n in tablas:
        assert (tmp_path / f"{n}.csv").stat().st_size > 0
    assert json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))["k"] == 3
    pngs = sorted(p.name for p in (tmp_path / "graficos").glob("*.png"))
    assert pngs == ["g1_mapa_clusters.png", "g2_perfil_clusters.png", "g3_seleccion_k.png", "g4_estabilidad_paises.png"]
    assert all((tmp_path / "graficos" / p).stat().st_size > 5_000 for p in pngs)


def test_carga_duckdb_y_vista(resultado, mart, tmp_path):
    duckdb = pytest.importorskip("duckdb")
    ruta = tmp_path / "c.duckdb"
    con = duckdb.connect(str(ruta))
    con.register("m", mart)
    con.execute("CREATE TABLE v_mart_pais_features AS SELECT * FROM m")   # lo que crea la fase 2
    con.close()
    tablas = run_segmentacion.guardar(resultado, tmp_path / "out")
    salidas.cargar_duckdb(tablas, ruta)
    con = duckdb.connect(str(ruta), read_only=True)
    assert con.execute("SELECT COUNT(*) FROM v_segmentacion_paises").fetchone()[0] == 32
    fila = con.execute("SELECT cluster_nombre, produccion_media_5a_t FROM v_segmentacion_paises WHERE iso3='G000'").fetchone()
    assert fila[0] and fila[1] > 1_000_000       # une con el mart: trae las variables que describen al cluster
    assert con.execute("SELECT segmentado FROM v_segmentacion_paises WHERE iso3='XXX'").fetchone()[0] is False


def test_bigquery_con_cliente_simulado(resultado, tmp_path):
    pytest.importorskip("google.cloud.bigquery")
    tablas = run_segmentacion.guardar(resultado, tmp_path)
    cargas, consultas = [], []

    class Job:
        def result(self):
            return None

    class Cliente:
        def load_table_from_dataframe(self, df, destino, job_config=None):
            cargas.append(destino)
            return Job()

        def query(self, sql):
            consultas.append(sql)
            return Job()

    salidas.cargar_bigquery(tablas, "mi-proyecto", "cafe_global", cliente=Cliente())
    assert "mi-proyecto.cafe_global.segmentacion_paises" in cargas and len(cargas) == 3
    assert len(consultas) == 1 and "FROM `mi-proyecto.cafe_global`.segmentacion_paises" in consultas[0]
