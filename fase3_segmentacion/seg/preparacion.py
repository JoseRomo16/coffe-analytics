"""Filtros, transformaciones y escalado previos a K-means."""
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from . import config as C


def _aplicar(serie: pd.Series, how: str) -> pd.Series:
    if how == "log10":
        return np.log10(serie)
    if how == "log1p":
        return np.log1p(serie)
    if how == "recorte_0_1":
        return serie.clip(0, 1)
    return serie


def filtrar(mart: pd.DataFrame, umbral_t: float = C.UMBRAL_PRODUCCION_T,
            min_anios: int = C.MIN_ANIOS_FAO) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve (segmentables, excluidos). Cada país excluido trae un único motivo, el primero que incumple."""
    mart = mart.copy()
    motivo = pd.Series("", index=mart.index, dtype=object)

    def marcar(cond, texto):
        nonlocal motivo
        motivo = motivo.mask((motivo == "") & cond, texto)

    marcar(mart["n_anios_fao"].fillna(0) < min_anios, f"menos de {min_anios} años de producción FAO")
    marcar(mart["produccion_media_5a_t"].fillna(0) < umbral_t, f"producción media < {umbral_t:,.0f} t")
    for v in C.VARIABLES:
        marcar(mart[v].isna(), f"sin dato: {v}")
    mart["motivo_exclusion"] = motivo
    return mart[motivo == ""].reset_index(drop=True), mart[motivo != ""].reset_index(drop=True)


def transformar(seg: pd.DataFrame) -> pd.DataFrame:
    """Aplica la transformación de cada variable (sin escalar). El índice es iso3."""
    out = pd.DataFrame({v: _aplicar(seg[v].astype(float), how) for v, how in C.VARIABLES.items()})
    out.index = seg["iso3"].values
    return out


def escalar(transformada: pd.DataFrame) -> tuple[pd.DataFrame, StandardScaler]:
    """Z-score por variable: K-means mide distancias, así que sin esto manda la variable de mayor escala."""
    esc = StandardScaler()
    z = pd.DataFrame(esc.fit_transform(transformada), index=transformada.index, columns=transformada.columns)
    return z, esc


def preparar(mart: pd.DataFrame, umbral_t: float = C.UMBRAL_PRODUCCION_T,
             min_anios: int = C.MIN_ANIOS_FAO) -> dict:
    seg, excluidos = filtrar(mart, umbral_t, min_anios)
    trans = transformar(seg)
    z, esc = escalar(trans)
    recortados = int((seg["proporcion_exportada"] > 1).sum())
    return {"segmentables": seg, "excluidos": excluidos, "transformada": trans,
            "z": z, "escalador": esc, "n_recortados_exportada": recortados}
