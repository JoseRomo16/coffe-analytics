import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seg import config as C  # noqa: E402
from seg import datos, preparacion  # noqa: E402


def mart_ejemplo() -> pd.DataFrame:
    base = dict(n_anios_fao=5, crecimiento_anual_compuesto_10a=0.02, coef_variacion_produccion_10a=0.1,
                proporcion_exportada=0.8, proporcion_arabica=0.7, consumo_interno_sobre_produccion=0.2,
                rendimiento_medio_5a_t_ha=0.9, produccion_media_5a_t=50_000.0)
    filas = [
        {"iso3": "AAA", **base},
        {"iso3": "BBB", **{**base, "produccion_media_5a_t": 3_000_000.0, "proporcion_exportada": 1.4}},
        {"iso3": "CCC", **{**base, "produccion_media_5a_t": 5_000.0}},                    # bajo el umbral
        {"iso3": "DDD", **{**base, "n_anios_fao": 2}},                                   # pocos años
        {"iso3": "EEE", **{**base, "proporcion_arabica": np.nan}},                       # sin USDA
        {"iso3": "FFF", **{**base, "produccion_media_5a_t": np.nan, "n_anios_fao": np.nan}},   # sin FAO
        {"iso3": "GGG", **{**base, "produccion_media_5a_t": 20_000.0}},
    ]
    return pd.DataFrame(filas)


def test_filtrar_asigna_un_motivo_por_pais():
    seg, exc = preparacion.filtrar(mart_ejemplo())
    assert list(seg.iso3) == ["AAA", "BBB", "GGG"]
    motivos = dict(zip(exc.iso3, exc.motivo_exclusion, strict=True))
    assert "producción media" in motivos["CCC"]
    assert "años" in motivos["DDD"]
    assert motivos["EEE"] == "sin dato: proporcion_arabica"
    assert "años" in motivos["FFF"]          # el primer motivo gana, no se acumulan
    assert len(seg) + len(exc) == 7


def test_transformaciones():
    p = preparacion.preparar(mart_ejemplo())
    t = p["transformada"]
    assert t.loc["AAA", "produccion_media_5a_t"] == pytest.approx(np.log10(50_000))
    assert t.loc["AAA", "consumo_interno_sobre_produccion"] == pytest.approx(np.log1p(0.2))
    assert t.loc["BBB", "proporcion_exportada"] == 1.0          # 1,4 recortado
    assert p["n_recortados_exportada"] == 1
    assert list(t.columns) == list(C.VARIABLES)


def test_escalado_media_cero_y_desviacion_uno():
    z = preparacion.preparar(mart_ejemplo())["z"]
    assert z.mean().abs().max() < 1e-9
    variables = z.loc[:, z.std(ddof=0) > 0]            # una columna constante queda en 0, no en NaN
    assert np.allclose(variables.std(ddof=0), 1)
    assert not z.isna().any().any()


def test_leer_mart_duckdb(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    ruta = tmp_path / "t.duckdb"
    con = duckdb.connect(str(ruta))
    con.register("m", mart_ejemplo())
    con.execute(f"CREATE TABLE {datos.VISTA} AS SELECT * FROM m")
    con.close()
    assert len(datos.leer_mart_duckdb(ruta)) == 7


def test_leer_mart_bigquery_con_cliente_simulado():
    consultas = []

    class Q:
        def to_dataframe(self):
            return mart_ejemplo()

    class Cliente:
        def query(self, sql):
            consultas.append(sql)
            return Q()

    df = datos.leer_mart_bigquery("mi-proyecto", "cafe_global", cliente=Cliente())
    assert len(df) == 7 and consultas == ["SELECT * FROM `mi-proyecto.cafe_global.v_mart_pais_features`"]
