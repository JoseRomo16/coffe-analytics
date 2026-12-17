"""Gráficos PNG estáticos: barras horizontales, una sola serie, ordenadas."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

AZUL, NARANJA, GRIS, TXT, TXT2 = "#257de0", "#f47230", "#d9d9d9", "#191919", "#666666"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11,
    "axes.edgecolor": GRIS, "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT,
    "axes.spines.top": False, "axes.spines.right": False,
})
NOTA = "Datos sintéticos de práctica. Solo encuestas no excluidas."


def barras(serie: pd.Series, titulo: str, eje_x: str, archivo: Path,
           fmt: str = "{:.0f}", colores: pd.Series | None = None, nota: str = NOTA) -> None:
    s = serie.dropna().sort_values()
    fig, ax = plt.subplots(figsize=(8, 4.4))
    color = colores.reindex(s.index).tolist() if colores is not None else AZUL
    barras_ = ax.barh(s.index, s.values, color=color, height=0.6)
    for b, v in zip(barras_, s.values):
        etiqueta = fmt.format(v).replace(",", "X").replace(".", ",").replace("X", ".")  # formato es-CO
        ax.text(v + s.max() * 0.01, b.get_y() + b.get_height() / 2, etiqueta,
                va="center", color=TXT, fontsize=10)
    ax.set_title(titulo, loc="left", color=TXT, fontsize=13, pad=12)
    ax.set_xlabel(eje_x)
    ax.xaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ax.set_xlim(0, s.max() * 1.15)
    fig.text(0.01, 0.01, nota, color=TXT2, fontsize=9)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(archivo, dpi=150)
    plt.close(fig)


def generar_todos(ind: pd.DataFrame, enc: pd.DataFrame, carpeta: Path) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    specs = [
        (ind["pct_usa_fertilizante"], "% de fincas que usan fertilizante, por región",
         "% de encuestas no excluidas", "g1_fertilizante.png", "{:.0f}%"),
        (ind["rendimiento_mediano_kg_ha"], "Rendimiento mediano por región",
         "kg de café pergamino seco por hectárea", "g2_rendimiento.png", "{:,.0f}"),
        (ind["precio_prom_usd_kg"], "Precio promedio recibido por región",
         "USD por kg de pergamino (tasas de cambio del ejercicio)", "g3_precio_usd.png", "{:.2f}"),
        (ind["pct_riesgo_trabajo_infantil"], "% de hogares con alerta de riesgo de trabajo infantil",
         "% de encuestas no excluidas", "g4_trabajo_infantil.png", "{:.0f}%"),
    ]
    rutas = []
    for serie, titulo, eje, nombre, fmt in specs:
        barras(serie, titulo, eje, carpeta / nombre, fmt)
        rutas.append(carpeta / nombre)

    colores = pd.Series(AZUL, index=enc.index).mask(enc["sospechoso"], NARANJA)
    barras(enc["pct_excluidas"], "% de encuestas excluidas por encuestador",
           "% de sus encuestas", carpeta / "g5_calidad_encuestador.png", "{:.0f}%", colores,
           nota="Naranja: patrón sospechoso (mismo punto GPS, duración casi fija, sombra repetida) → backcheck.")
    rutas.append(carpeta / "g5_calidad_encuestador.png")
    return rutas
