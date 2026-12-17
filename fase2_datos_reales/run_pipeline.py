"""ETL café global: FAOSTAT (vía OWID) + USDA FAS PSD -> base de datos -> Looker Studio.

Ejemplos (desde fase2_datos_reales/):
    python run_pipeline.py                                   # descarga y carga en DuckDB local (cafe.duckdb)
    python run_pipeline.py --destino duckdb bigquery --proyecto mi-proyecto-gcp   # ambos a la vez
    python run_pipeline.py --destino bigquery --proyecto mi-proyecto-gcp --dataset cafe_global
    DATABASE_URL=postgresql://... python run_pipeline.py --destino postgres
    python run_pipeline.py --sin-descarga --raw data/raw/2026-12-15   # reprocesa una descarga existente
"""
import argparse
import os
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
if hasattr(sys.stdout, "reconfigure"):   # tildes legibles en consolas de Windows
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(AQUI))
from etl import extract, load, transform  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--destino", nargs="+", choices=["duckdb", "bigquery", "postgres"], default=["duckdb"],
                    help="uno o varios destinos")
    ap.add_argument("--proyecto", help="ID del proyecto de Google Cloud (bigquery)")
    ap.add_argument("--dataset", default="cafe_global", help="dataset de BigQuery (la práctica sintética va a <dataset>_practica)")
    ap.add_argument("--esquema", default="cafe", help="esquema de Postgres")
    ap.add_argument("--duckdb", type=Path, default=AQUI / "cafe.duckdb")
    ap.add_argument("--permitir-errores", action="store_true", help="cargar aunque el reporte de calidad tenga errores")
    ap.add_argument("--sin-descarga", action="store_true", help="no descargar; usar --raw")
    ap.add_argument("--raw", type=Path, help="carpeta con una descarga previa")
    ap.add_argument("--incluir-encuestas", type=Path, default=AQUI.parent / "outputs/looker_base_limpia.csv",
                    help="CSV de la práctica para tenerlo en la misma base (vacío para omitir)")
    a = ap.parse_args()

    carpeta_raw = a.raw if a.sin_descarga else extract.extraer(AQUI / "data/raw")
    print(f"Transformando {carpeta_raw} ...")
    tablas = transform.transformar(carpeta_raw, AQUI / "data/processed")
    practica = {}    # datos SINTÉTICOS de la fase 1: van aparte para no mezclarlos con datos oficiales
    if a.incluir_encuestas and Path(a.incluir_encuestas).exists():
        practica["encuestas_practica_qc"] = pd.read_csv(a.incluir_encuestas)

    for nombre, t in {**tablas, **practica}.items():
        print(f"  {nombre}: {len(t):,} filas")
    print("\nReporte de calidad:\n", tablas["reporte_calidad"].to_string(index=False))

    try:
        transform.validar(tablas["reporte_calidad"])
    except transform.CalidadError as e:
        if not a.permitir_errores:
            sys.exit(f"\nNo se carga nada: {e}\n(usa --permitir-errores para forzar)")
        print(f"\nAVISO (se carga igual por --permitir-errores): {e}")

    if "bigquery" in a.destino and not a.proyecto:
        sys.exit("Falta --proyecto (ID del proyecto de Google Cloud)")
    if "postgres" in a.destino and not os.environ.get("DATABASE_URL"):
        sys.exit("Define DATABASE_URL=postgresql://usuario:clave@host:puerto/db")
    for destino in a.destino:
        print(f"\nCargando en {destino} ...")
        if destino == "duckdb":
            load.cargar_duckdb(tablas, a.duckdb)
            if practica:
                load.cargar_duckdb(practica, a.duckdb, esquema="practica", vistas=False)
        elif destino == "bigquery":
            load.cargar_bigquery(tablas, a.proyecto, a.dataset)
            if practica:
                load.cargar_bigquery(practica, a.proyecto, f"{a.dataset}_practica", vistas=False)
        else:
            load.cargar_postgres(tablas, os.environ["DATABASE_URL"], a.esquema)
            if practica:
                load.cargar_postgres(practica, os.environ["DATABASE_URL"], f"{a.esquema}_practica", vistas=False)
    print("Listo. Conecta Looker Studio a las vistas v_fao_paises, v_crecimiento_10a, v_fao_vs_usda y v_usda_balance.")


if __name__ == "__main__":
    main()
