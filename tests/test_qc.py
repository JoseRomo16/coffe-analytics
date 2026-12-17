"""Tests de las reglas de calidad. Correr con:  pytest -q"""
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from qc.limpieza import a_binario, a_numero  # noqa: E402
from run_qc import comparar_con_clave, correr  # noqa: E402


@pytest.fixture(scope="module")
def resultado():
    return correr(RAIZ / "data/raw", RAIZ / "outputs")


def test_a_numero_convierte_coma_decimal():
    assert a_numero(pd.Series(["1,8", "2.5", None])).tolist()[:2] == [1.8, 2.5]


def test_a_binario_acepta_variantes():
    s = pd.Series(["Sí", "si", "SI", "Yes", "1", "No", "NO", "0"])
    assert a_binario(s).tolist() == [1, 1, 1, 1, 1, 0, 0, 0]


def test_totales_de_decision(resultado):
    df, _, _ = resultado
    assert len(df) == 408
    assert df["decision"].value_counts().to_dict() == {
        "Válida": 286, "Excluida": 80, "Válida con observaciones": 42}


def test_detecta_todos_los_errores_sembrados(resultado):
    df, _, _ = resultado
    clave = comparar_con_clave(df, RAIZ / "data/referencia/clave_errores.csv")
    assert clave["detectado"].all(), clave[~clave["detectado"]]


def test_encuestador_sospechoso_es_enu07(resultado):
    _, enc, _ = resultado
    assert list(enc.index[enc["sospechoso"]]) == ["ENU07"]


def test_ninguna_excluida_entra_en_indicadores(resultado):
    df, _, ind = resultado
    assert ind["encuestas_validas"].sum() == (df["decision"] != "Excluida").sum()


def test_rendimientos_y_areas_plausibles(resultado):
    df, _, _ = resultado
    usables = df[df["decision"] != "Excluida"]
    assert usables["rendimiento_kg_ha"].max() <= 4000
    ambas = usables.dropna(subset=["area_cafe_ha", "area_finca_ha"])
    assert (ambas["area_cafe_ha"] <= ambas["area_finca_ha"]).all()
    assert usables["produccion_kg"].min() >= 0
