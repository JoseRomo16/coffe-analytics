"""Parte B: control de calidad reproducible de la base de encuestas de café.

Uso (desde la raíz del proyecto):
    python src/run_qc.py --datos data/raw --salida outputs
    python src/run_qc.py --datos data/raw --salida outputs --clave data/referencia/clave_errores.csv
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qc import config as C                                     # noqa: E402
from qc.graficos import generar_todos                          # noqa: E402
from qc.indicadores import indicadores_por_region, tabla_reglas  # noqa: E402
from qc.limpieza import estandarizar, leer_datos               # noqa: E402
from qc.reglas import aplicar_reglas                           # noqa: E402

# Columnas que van a Looker Studio (sin nombres ni coordenadas exactas)
COLS_LOOKER = ["survey_id", "enumerator_id", "pais", "region", "municipio", "fecha_encuesta",
               "duracion_min", "sexo_productor", "edad_productor", "area_finca_ha", "area_cafe_ha",
               "produccion_kg", "rendimiento_kg_ha", "precio_local_por_kg", "moneda", "precio_usd_kg",
               "usa_fertilizante", "usa_pesticidas", "arboles_sombra", "sombra_por_ha",
               "riesgo_trabajo_infantil", "decision", "motivo"]


def correr(datos: Path, salida: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    t = leer_datos(datos)
    df = estandarizar(t["encuestas"], t["tasas_cambio"])
    df, enc = aplicar_reglas(df, t["encuestas"], t["muestra"], t["limites_gps"])
    ind = indicadores_por_region(df, t["limites_gps"])
    return df, enc, ind


def guardar(df, enc, ind, salida: Path) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    kw = dict(encoding="utf-8-sig")
    df.drop(columns=["fecha"]).to_csv(salida / "filas_marcadas.csv", index=False, **kw)
    limpia = df[df["decision"] != "Excluida"]
    limpia.drop(columns=["fecha"]).to_csv(salida / "base_limpia.csv", index=False, **kw)
    # versión para Looker Studio: punto decimal, sin BOM, solo columnas útiles
    limpia[COLS_LOOKER].round(4).to_csv(salida / "looker_base_limpia.csv", index=False, encoding="utf-8")
    # todas las filas (incluidas las excluidas) para la página de calidad del tablero
    df.assign(excluida=(df["decision"] == "Excluida").astype(int))[
        ["survey_id", "enumerator_id", "pais", "region", "fecha_encuesta", "duracion_min", "decision",
         "excluida", "motivo"]].round(2).to_csv(salida / "looker_calidad.csv", index=False, encoding="utf-8")
    ind.round(2).to_csv(salida / "indicadores_por_region.csv", **kw)
    enc.round(2).to_csv(salida / "calidad_por_encuestador.csv", **kw)
    reglas = tabla_reglas(df)
    reglas.to_csv(salida / "tabla_reglas.csv", index=False, **kw)
    with pd.ExcelWriter(salida / "resultados_python.xlsx") as xw:
        ind.round(2).to_excel(xw, sheet_name="indicadores_region")
        enc.round(2).to_excel(xw, sheet_name="calidad_encuestador")
        reglas.to_excel(xw, sheet_name="reglas", index=False)
    generar_todos(ind, enc, salida / "graficos")


def comparar_con_clave(df: pd.DataFrame, ruta_clave: Path) -> pd.DataFrame:
    """Autoevaluación: ¿se detectó cada error sembrado de la clave?"""
    mapa = {  # tipo_error de la clave -> columna de marca
        "region_mal_escrita": "region_corregida", "codificacion_si_no": "si_no_recodificado",
        "unidad_carga": "unidad_convertida", "unidad_arroba": "unidad_convertida",
        "id_duplicado_conflicto": "id_conflicto", "fuera_de_muestra": "fuera_muestra",
        "hora_fin_antes_inicio": "fin_antes_inicio",
    }
    clave = pd.read_csv(ruta_clave, encoding="utf-8-sig")
    por_fila = df.set_index("fila_excel")
    clave["detectado"] = [
        bool(por_fila.at[f, "f_" + mapa.get(t, t)]) for f, t in zip(clave["fila_excel"], clave["tipo_error"])
    ]
    return clave


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", type=Path, default=Path("data/raw"))
    ap.add_argument("--salida", type=Path, default=Path("outputs"))
    ap.add_argument("--clave", type=Path, default=None)
    a = ap.parse_args()

    df, enc, ind = correr(a.datos, a.salida)
    guardar(df, enc, ind, a.salida)

    print(f"Filas leídas: {len(df)}")
    print(df["decision"].value_counts().to_string(), "\n")
    print(tabla_reglas(df)[["nivel", "regla", "filas"]].to_string(index=False), "\n")
    print("Encuestadores sospechosos:", list(enc.index[enc["sospechoso"]]), "\n")
    print(ind.round(1).to_string())

    if a.clave:
        clave = comparar_con_clave(df, a.clave)
        clave.to_csv(a.salida / "comparacion_con_clave.csv", index=False, encoding="utf-8-sig")
        res = clave.groupby("tipo_error")["detectado"].agg(["sum", "count"])
        print("\nDetección vs. clave de errores sembrados:\n", res.to_string())
        print(f"Total detectado: {clave['detectado'].sum()}/{len(clave)}")


if __name__ == "__main__":
    main()
