"""Tests del ETL con archivos pequeños que imitan el formato de OWID y de USDA PSD.
Los números son inventados: solo prueban la lógica, no describen la realidad.
"""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pytest

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))
from etl import load, transform  # noqa: E402
from etl.fuentes import FUENTES  # noqa: E402

ANIOS = range(2012, 2023)


@pytest.fixture
def carpeta_raw(tmp_path):
    filas_p, filas_r = [], []
    for a in ANIOS:
        k = a - 2012
        for pais, iso, p, r in [("Colombia", "COL", 700_000 + 10_000 * k, 0.9),
                                ("Peru", "PER", 300_000, 0.8),
                                ("Vietnam", "VNM", 1_500_000 + 20_000 * k, 2.8)]:
            filas_p.append((pais, iso, a, p))
            filas_r.append((pais, iso, a, r))
        total = sum(x[3] for x in filas_p if x[2] == a)
        filas_p.append(("World", "OWID_WRL", a, total))
        filas_p.append(("South America (FAO)", None, a, 1_000_000))   # agregado regional: debe descartarse
    cols = ["Entity", "Code", "Year"]
    pd.DataFrame(filas_p, columns=cols + ["Coffee, green | 00000656 || Production | 005510 || tonnes"]).to_csv(
        tmp_path / FUENTES["owid_produccion"]["archivo"], index=False)
    pd.DataFrame(filas_r, columns=cols + ["Coffee, green | 00000656 || Yield | 005412 || tonnes per hectare"]).to_csv(
        tmp_path / FUENTES["owid_rendimiento"]["archivo"], index=False)

    psd = []
    for a in ANIOS:
        for pais, prod in [("Colombia", 12_000), ("Vietnam", 29_000), ("Narnia", 5)]:
            psd.append(("0711100", "Coffee, Green", "XX", pais, a, a, 6, 28, "Production", 2, "(1000 60 KG BAGS)", prod))
            psd.append(("0711100", "Coffee, Green", "XX", pais, a, a, 6, 88, "Exports", 2, "(1000 60 KG BAGS)", prod * 0.8))
    df = pd.DataFrame(psd, columns=["Commodity_Code", "Commodity_Description", "Country_Code", "Country_Name",
                                    "Market_Year", "Calendar_Year", "Month", "Attribute_ID",
                                    "Attribute_Description", "Unit_ID", "Unit_Description", "Value"])
    with zipfile.ZipFile(tmp_path / FUENTES["usda_psd_cafe"]["archivo"], "w") as z:
        z.writestr("psd_coffee.csv", df.to_csv(index=False))
    return tmp_path


def test_fao_descarta_agregados_y_calcula_area(carpeta_raw):
    fao, mundo = transform.transformar_fao(carpeta_raw)
    assert set(fao["iso3"]) == {"COL", "PER", "VNM"}
    col = fao[(fao.iso3 == "COL") & (fao.anio == 2012)].iloc[0]
    assert col.area_cosechada_ha == pytest.approx(700_000 / 0.9)
    assert fao.groupby("anio")["participacion_mundial"].sum().round(6).eq(1).all()


def test_usda_convierte_bolsas_a_toneladas_y_reporta_paises_sin_iso(carpeta_raw):
    fao, _ = transform.transformar_fao(carpeta_raw)
    largo, ancho = transform.transformar_usda(carpeta_raw, dict(zip(fao.pais, fao.iso3)))
    col = ancho[(ancho.iso3 == "COL") & (ancho.anio_mercado == 2015)].iloc[0]
    assert col.produccion_t == 12_000 * 60          # 12 millones de bolsas de 60 kg = 720.000 t
    assert "produccion_robusta_t" in ancho.columns   # columna creada aunque no venga en el archivo
    rep = transform.reporte_calidad(fao, largo)
    fila = rep[rep.regla.str.startswith("país USDA sin código")].iloc[0]
    assert fila.filas == 1 and "Narnia" in fila.detalle


def test_carga_duckdb_y_vistas(carpeta_raw, tmp_path):
    duckdb = pytest.importorskip("duckdb")
    tablas = transform.transformar(carpeta_raw, tmp_path / "processed")
    ruta = tmp_path / "cafe.duckdb"
    load.cargar_duckdb(tablas, ruta)
    con = duckdb.connect(str(ruta))
    crec = con.execute("SELECT iso3, crecimiento_anual_compuesto FROM v_crecimiento_10a ORDER BY iso3").fetchall()
    assert [c[0] for c in crec] == ["COL", "PER", "VNM"]
    assert crec[1][1] == pytest.approx(0.0)                                   # Perú constante
    assert crec[0][1] == pytest.approx((800_000 / 700_000) ** 0.1 - 1)        # Colombia 2012 -> 2022
    rank = con.execute("SELECT iso3 FROM v_fao_paises WHERE anio = 2022 AND ranking_mundial = 1").fetchone()
    assert rank[0] == "VNM"
    dif = con.execute("SELECT diferencia_usda_vs_fao FROM v_fao_vs_usda WHERE iso3='COL' AND anio=2012").fetchone()[0]
    assert dif == pytest.approx((720_000 - 700_000) / 700_000)
    assert con.execute("SELECT COUNT(*) FROM v_usda_balance").fetchone()[0] == 2 * len(ANIOS)
