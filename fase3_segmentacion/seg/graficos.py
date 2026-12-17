"""Cuatro gráficos PNG. Estilo editorial: sin marco, sin ejes superior/derecho, cuadrícula tenue y etiquetas directas.
Colores categóricos (azul, naranja, teal), con marcador distinto por cluster, porque naranja y teal quedan bajo 3:1
de contraste sobre fondo blanco. Los títulos-conclusión van en el documento, encima de cada figura."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from . import config as C  # noqa: E402

COLORES = ["#1A73E8", "#F26E22", "#00A88F"]     # azul, naranja, teal (la paleta suma ámbar #F4B400 para un 4.º grupo)
MARCADORES = ["o", "s", "^"]
TEXTO, TEXTO_2, REJILLA = "#1F2937", "#6B7280", "#E5E7EB"
ETIQUETAS_VAR = {
    "produccion_media_5a_t": "Producción (t)", "rendimiento_medio_5a_t_ha": "Rendimiento (t/ha)",
    "crecimiento_anual_compuesto_10a": "Crecimiento anual\n(10 años)", "coef_variacion_produccion_10a": "Variabilidad\n(coef. variación)",
    "proporcion_exportada": "Exportado /\nproducido", "proporcion_arabica": "Proporción arábica",
    "consumo_interno_sobre_produccion": "Consumo interno /\nproducido",
}


def _estilo(ax):
    ax.set_facecolor("white")
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(REJILLA)
    ax.tick_params(colors=TEXTO_2, labelsize=9)
    ax.grid(color=REJILLA, linewidth=0.6)
    ax.set_axisbelow(True)


def _guardar(fig, ruta: Path):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def mapa_clusters(tabla, varianza, ruta: Path):
    d = tabla[tabla["segmentado"]]
    fig, ax = plt.subplots(figsize=(9, 6.2))
    _estilo(ax)
    nombres = d.drop_duplicates("cluster").sort_values("cluster")
    for _, fila in nombres.iterrows():
        c = int(fila["cluster"])
        s = d[d["cluster"] == c]
        ax.scatter(s["pc1"], s["pc2"], s=90, color=COLORES[c % 3], marker=MARCADORES[c % 3], edgecolor="white",
                   linewidth=1.5, label=f"{fila['cluster_nombre']} (n = {len(s)})", zorder=3)
    lejanos = d.assign(r=np.hypot(d["pc1"], d["pc2"])).nlargest(3, "r")["iso3"]
    # los países foco suelen quedar muy juntos: cada uno recibe un desplazamiento distinto y una línea guía
    desplazamientos = [(-46, 22), (30, 26), (-46, -30), (30, -30)]
    foco = d[d["iso3"].isin(C.PAISES_FOCO)].sort_values("pc2", ascending=False)
    for (_, f), (dx, dy) in zip(foco.iterrows(), desplazamientos, strict=False):
        ax.annotate(f["iso3"], (f["pc1"], f["pc2"]), xytext=(dx, dy), textcoords="offset points", fontsize=9.5,
                    color=TEXTO, fontweight="bold",
                    arrowprops=dict(arrowstyle="-", color=TEXTO_2, linewidth=0.8, shrinkA=0, shrinkB=4))
    for _, f in d[d["iso3"].isin(set(lejanos) - set(C.PAISES_FOCO))].iterrows():
        ax.annotate(f["iso3"], (f["pc1"], f["pc2"]), xytext=(6, 6), textcoords="offset points", fontsize=9, color=TEXTO)
    ax.set_xlabel(f"Componente 1 ({varianza[0]:.0%} de la varianza)", color=TEXTO)
    ax.set_ylabel(f"Componente 2 ({varianza[1]:.0%} de la varianza)", color=TEXTO)
    ax.legend(frameon=False, fontsize=9, loc="best", labelcolor=TEXTO)
    fig.text(0.01, -0.02, "Proyección PCA de 7 variables estandarizadas. En negrita: países foco. "
             "Datos: FAOSTAT y USDA, ventana de 5 años.", fontsize=8, color=TEXTO_2)
    _guardar(fig, ruta)


def perfil_clusters(perfil, centros_z, nombres, ruta: Path):
    cols = list(C.VARIABLES)
    cmap = LinearSegmentedColormap.from_list("div", ["#1A73E8", "#FFFFFF", "#8B1A1A"])    # azul - blanco - rojo oscuro
    fig, ax = plt.subplots(figsize=(10, 2.2 + 0.9 * len(perfil)))
    m = centros_z[cols].values
    lim = max(1.0, float(np.abs(m).max()))
    ax.imshow(m, cmap=cmap, vmin=-lim, vmax=lim, aspect="auto")
    fmt = {"produccion_media_5a_t": "{:,.0f}", "rendimiento_medio_5a_t_ha": "{:.2f}",
           "crecimiento_anual_compuesto_10a": "{:+.1%}", "coef_variacion_produccion_10a": "{:.2f}",
           "proporcion_exportada": "{:.0%}", "proporcion_arabica": "{:.0%}", "consumo_interno_sobre_produccion": "{:.0%}"}
    for i, c in enumerate(perfil.index):
        for j, v in enumerate(cols):
            fuerte = abs(m[i, j]) > 0.65 * lim
            ax.text(j, i, fmt[v].format(perfil.loc[c, v]), ha="center", va="center", fontsize=9.5,
                    color="white" if fuerte else TEXTO, fontweight="bold" if fuerte else "normal")
    ax.set_xticks(range(len(cols)), [ETIQUETAS_VAR[v] for v in cols], fontsize=8.5, color=TEXTO)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(perfil)), [f"{nombres[int(c)]}\n(n = {int(perfil.loc[c, 'n_paises'])})" for c in perfil.index],
                  fontsize=9, color=TEXTO)
    for lado in ax.spines.values():
        lado.set_visible(False)
    ax.tick_params(length=0)
    fig.text(0.01, -0.04, "Valores: mediana en unidades originales. Color: distancia del centroide a la media de todos los "
             "países (azul = menos, rojo oscuro = más; en desviaciones estándar).", fontsize=8, color=TEXTO_2)
    _guardar(fig, ruta)


def seleccion_k(evaluacion, k_elegido, ruta: Path):
    fig, ejes = plt.subplots(1, 3, figsize=(10.5, 3.4))
    paneles = (("inercia", "Inercia (codo)"), ("silueta", "Silueta promedio (mayor = mejor)"),
               ("davies_bouldin", "Davies-Bouldin (menor = mejor)"))
    for ax, (col, titulo) in zip(ejes, paneles, strict=True):
        _estilo(ax)
        ax.plot(evaluacion["k"], evaluacion[col], color=COLORES[0], linewidth=2, marker="o", markersize=7,
                markeredgecolor="white", markeredgewidth=1.5)
        e = evaluacion[evaluacion["k"] == k_elegido].iloc[0]
        ax.scatter([k_elegido], [e[col]], s=120, color=COLORES[1], zorder=4, edgecolor="white", linewidth=1.5)
        ax.annotate(f"k = {k_elegido}", (k_elegido, e[col]), xytext=(8, 8), textcoords="offset points", fontsize=9, color=TEXTO)
        ax.set_title(titulo, loc="left", color=TEXTO, fontsize=11, fontweight="bold")
        ax.set_xlabel("Número de clusters (k)", color=TEXTO_2, fontsize=9)
        ax.set_xticks(list(evaluacion["k"]))
    ejes[1].axhline(0.25, color=TEXTO_2, linewidth=1, linestyle="--")
    ejes[1].text(evaluacion["k"].min(), 0.255, "0,25: bajo este valor no hay\nestructura sustancial", fontsize=8, color=TEXTO_2)
    ejes[1].set_ylim(0, max(0.3, float(evaluacion["silueta"].max()) + 0.05))
    fig.tight_layout()
    _guardar(fig, ruta)


def estabilidad_paises(tabla, ari_medio, ruta: Path):
    d = tabla[tabla["segmentado"]].sort_values("estabilidad_pais")
    fig, ax = plt.subplots(figsize=(8, 0.28 * len(d) + 1.8))
    _estilo(ax)
    ax.grid(axis="y", visible=False)
    y = np.arange(len(d))
    cols = [COLORES[int(c) % 3] for c in d["cluster"]]
    ax.barh(y, d["estabilidad_pais"], color=cols, height=0.62)
    ax.set_yticks(y, [("► " if i in C.PAISES_FOCO else "") + i for i in d["iso3"]], fontsize=8.5, color=TEXTO)
    for yi, v in zip(y, d["estabilidad_pais"], strict=True):
        ax.text(v + 0.01, yi, f"{v:.2f}", va="center", fontsize=8, color=TEXTO_2)
    ax.set_xlim(0, 1.08)
    ax.set_xlabel("Fracción de remuestreos en que el país queda con sus compañeros de segmento", color=TEXTO)
    ax.axvline(0.70, color=TEXTO_2, linewidth=1, linestyle="--")
    ax.text(0.71, len(d) - 0.6, "0,70", fontsize=8, color=TEXTO_2)
    nombres = d.drop_duplicates("cluster").sort_values("cluster")
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORES[int(r.cluster) % 3]) for r in nombres.itertuples()]
    ax.legend(handles, list(nombres["cluster_nombre"]), frameon=False, fontsize=8.5, loc="lower right", labelcolor=TEXTO)
    fig.text(0.01, 0.005, "► = país foco.", fontsize=8, color=TEXTO_2)
    _guardar(fig, ruta)
