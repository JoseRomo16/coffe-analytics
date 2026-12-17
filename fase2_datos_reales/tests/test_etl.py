"""Tests del ETL con archivos pequeños que imitan el formato de OWID y de USDA PSD.
Los números son inventados: solo prueban la lógica, no describen la realidad.
"""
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
        filas_p.append(("Americas (FAO)", "FAO_AME", a, 2_000_000))   # agregado con código FAO_: también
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
        for atr in ("Arabica Production", "Robusta Production", "Domestic Consumption", "Ending Stocks"):
            psd.append(("0711100", "Coffee, Green", "XX", "Colombia", a, a, 6, 1, atr, 2, "(1000 60 KG BAGS)", 100))
        psd.append(("0711100", "Coffee, Green", "XX", "Japan", a, a, 6, 1, "Production", 2, "(1000 60 KG BAGS)", 0))
        psd.append(("0711100", "Coffee, Green", "XX", "European Union", a, a, 6, 1, "Production", 2,
                    "(1000 60 KG BAGS)", 0))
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
    largo, ancho = transform.transformar_usda(carpeta_raw, dict(zip(fao.pais, fao.iso3, strict=False)))
    col = ancho[(ancho.iso3 == "COL") & (ancho.anio_mercado == 2015)].iloc[0]
    assert col.produccion_t == 12_000 * 60          # 12 millones de bolsas de 60 kg = 720.000 t
    rep = transform.reporte_calidad(fao, largo)
    fila = rep[rep.regla.str.startswith("país USDA sin código")].iloc[0]
    assert fila.filas == 1 and "Narnia" in fila.detalle      # EU es agregado a propósito, Japón sí tiene ISO3
    assert "JPN" in set(ancho.iso3) and "European Union" not in set(ancho.pais)


def test_usda_falla_si_cambia_un_atributo(carpeta_raw, tmp_path):
    fao, _ = transform.transformar_fao(carpeta_raw)
    ruta = carpeta_raw / FUENTES["usda_psd_cafe"]["archivo"]
    with zipfile.ZipFile(ruta) as z:
        csv = z.read("psd_coffee.csv").decode().replace("Ending Stocks", "Stocks Final")
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("psd_coffee.csv", csv)
    with pytest.raises(ValueError, match="Ending Stocks"):
        transform.transformar_usda(carpeta_raw, dict(zip(fao.pais, fao.iso3, strict=False)))


def test_dim_pais_incluye_paises_solo_usda(carpeta_raw):
    fao, _ = transform.transformar_fao(carpeta_raw)
    _, ancho = transform.transformar_usda(carpeta_raw, dict(zip(fao.pais, fao.iso3, strict=False)))
    dim = transform.dim_pais(fao, ancho)
    assert {"COL", "PER", "VNM", "JPN"} == set(dim.iso3)
    assert dim.loc[dim.iso3 == "COL", "grupo"].iloc[0] == "foco (práctica)"


def test_suma_de_paises_cuadra_con_el_mundo(carpeta_raw):
    fao, _ = transform.transformar_fao(carpeta_raw)
    largo = pd.DataFrame({"iso3": ["COL"], "pais": ["Colombia"], "valor": [1.0], "valor_t": [60.0], "es_agregado": [False]})
    rep = transform.reporte_calidad(fao, largo)
    assert rep[rep.regla.str.startswith("países + entidades")].iloc[0].filas == 0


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
    assert con.execute("SELECT COUNT(*) FROM v_usda_balance").fetchone()[0] == 3 * len(ANIOS)   # COL, VNM y Japón (solo USDA)
    m = con.execute("SELECT * FROM v_mart_pais_features WHERE iso3 = 'COL'").df().iloc[0]
    assert m.anio_ref == 2022 and m.n_anios_fao == 5
    assert m.produccion_media_5a_t == pytest.approx(sum(700_000 + 10_000 * k for k in range(6, 11)) / 5)
    assert m.proporcion_exportada == pytest.approx(0.8)
    base = 700_000   # ventana 2008-2012: en el fixture solo existe 2012
    assert m.crecimiento_anual_compuesto_10a == pytest.approx((m.produccion_media_5a_t / base) ** 0.1 - 1)
    assert m.proporcion_arabica == pytest.approx(100 / 12_000)
    assert con.execute("SELECT COUNT(*) FROM v_mart_pais_features").fetchone()[0] == 4      # 1 fila por país
    jpn = con.execute("SELECT produccion_media_5a_t, proporcion_exportada FROM v_mart_pais_features WHERE iso3='JPN'").fetchone()
    assert jpn[0] is None                                                                    # sin FAO: NULL, no 0


def test_extract_rechaza_html_y_zip_falso(tmp_path):
    from etl import extract
    with pytest.raises(ValueError):
        extract._validar(b"<html><body>error</body></html>", tmp_path / "x.csv")
    with pytest.raises(ValueError):
        extract._validar(b"no soy un zip", tmp_path / "x.zip")
    extract._validar(b"Entity,Code,Year,v\nA,AAA,2000,1\n", tmp_path / "x.csv")


def test_extract_reintenta_y_no_pisa_descargas(tmp_path, monkeypatch):
    from etl import extract
    llamadas = []

    class R:
        content = b"Entity,Code,Year,v\nA,AAA,2000,1\n"
        def raise_for_status(self): pass

    def falso_get(url, **kw):
        llamadas.append(url)
        if len(llamadas) == 1:
            raise extract.requests.ConnectionError("caída")
        return R()

    monkeypatch.setattr(extract.requests, "get", falso_get)
    monkeypatch.setattr(extract.time, "sleep", lambda s: None)
    monkeypatch.setitem(extract.FUENTES, "owid_produccion", {**FUENTES["owid_produccion"], "metadata": None})
    c1 = extract.extraer(tmp_path, ["owid_produccion"])
    c2 = extract.extraer(tmp_path, ["owid_produccion"])
    assert c1 != c2 and (c1 / "manifest.json").exists() and len(llamadas) == 3   # 1 reintento + 1 + 1


def test_validar_detiene_con_errores_y_deja_pasar_avisos():
    ok = pd.DataFrame([{"tabla": "fao", "regla": "r1", "severidad": "aviso", "filas": 5, "detalle": ""},
                       {"tabla": "fao", "regla": "r2", "severidad": "error", "filas": 0, "detalle": ""}])
    transform.validar(ok)   # no lanza
    mal = pd.concat([ok, pd.DataFrame([{"tabla": "usda", "regla": "valor negativo", "severidad": "error",
                                        "filas": 2, "detalle": ""}])])
    with pytest.raises(transform.CalidadError, match="valor negativo"):
        transform.validar(mal)


def test_reporte_detecta_llave_duplicada(carpeta_raw):
    fao, _ = transform.transformar_fao(carpeta_raw)
    largo = pd.DataFrame({"iso3": ["COL"], "pais": ["Colombia"], "valor": [1.0], "valor_t": [60.0], "es_agregado": [False]})
    rep = transform.reporte_calidad(pd.concat([fao, fao.iloc[[0]]]), largo)
    with pytest.raises(transform.CalidadError, match="llave"):
        transform.validar(rep)


def test_bigquery_con_cliente_simulado(carpeta_raw, tmp_path, monkeypatch):
    """Sin credenciales: se verifica qué se envía a BigQuery (carga por tabla y vistas con el prefijo correcto)."""
    pytest.importorskip("google.cloud.bigquery")
    tablas = transform.transformar(carpeta_raw, tmp_path / "processed")
    consultas, cargas = [], []

    class Job:
        def result(self):
            return None

    class Cliente:
        def create_dataset(self, ds, exists_ok=False):
            cargas.append(("dataset", ds.dataset_id))

        def load_table_from_dataframe(self, df, destino, job_config=None):
            cargas.append(("tabla", destino))
            return Job()

        def query(self, sql):
            consultas.append(sql)
            return Job()

    load.cargar_bigquery(tablas, "mi-proyecto", "cafe_global", cliente=Cliente())
    assert ("dataset", "cafe_global") in cargas
    assert ("tabla", "mi-proyecto.cafe_global.dim_pais") in cargas
    assert len(consultas) == 5 and all("{ds}" not in q for q in consultas)
    assert "FROM `mi-proyecto.cafe_global`.fao_produccion_pais_anio" in consultas[0]
    load.cargar_bigquery({}, "mi-proyecto", "cafe_global_practica", cliente=Cliente(), vistas=False)
    assert len(consultas) == 5   # sin vistas: no se envía SQL


def test_duckdb_separa_la_practica_sintetica(carpeta_raw, tmp_path):
    duckdb = pytest.importorskip("duckdb")
    tablas = transform.transformar(carpeta_raw, tmp_path / "processed")
    ruta = tmp_path / "cafe.duckdb"
    load.cargar_duckdb(tablas, ruta)
    load.cargar_duckdb({"encuestas_practica_qc": pd.DataFrame({"x": [1, 2]})}, ruta, esquema="practica", vistas=False)
    con = duckdb.connect(str(ruta))
    assert con.execute("SELECT COUNT(*) FROM practica.encuestas_practica_qc").fetchone()[0] == 2
    assert con.execute("SELECT COUNT(*) FROM v_mart_pais_features").fetchone()[0] == 4
