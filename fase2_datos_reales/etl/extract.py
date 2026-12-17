"""Extract: descarga las fuentes tal cual y deja un manifiesto auditable.

Cada corrida queda en data/raw/<AAAA-MM-DD>/ con un manifest.json (url, fecha, bytes, sha256).
Los archivos crudos no se editan nunca: si algo cambia, se vuelve a descargar en otra carpeta.
"""
import hashlib
import io
import json
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

from .fuentes import FUENTES

HEADERS = {"User-Agent": "coffe-analytics/0.1 (proyecto de portafolio; ETL de datos abiertos)"}
REINTENTOS = 3


def _validar(contenido: bytes, destino: Path) -> None:
    """Falla si la descarga no parece lo que se espera (p. ej. una página HTML de error con código 200)."""
    if destino.suffix == ".zip":
        if not zipfile.is_zipfile(io.BytesIO(contenido)):
            raise ValueError(f"{destino.name}: no es un ZIP válido")
    elif destino.suffix == ".csv":
        primera = contenido[:200].decode("utf-8", errors="replace").lower()
        if "<html" in primera or "," not in primera:
            raise ValueError(f"{destino.name}: no parece un CSV")
    elif destino.suffix == ".json":
        json.loads(contenido)


def _descargar(url: str, destino: Path) -> dict:
    for intento in range(1, REINTENTOS + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=120)
            r.raise_for_status()
            _validar(r.content, destino)
            break
        except (requests.RequestException, ValueError):
            if intento == REINTENTOS:
                raise
            time.sleep(2 ** intento)
    destino.write_bytes(r.content)
    return {"url": url, "archivo": destino.name, "bytes": len(r.content),
            "sha256": hashlib.sha256(r.content).hexdigest()}


def extraer(carpeta_raw: Path, fuentes: list[str] | None = None) -> Path:
    ahora = datetime.now(timezone.utc)
    salida = carpeta_raw / ahora.strftime("%Y-%m-%d")
    if salida.exists():   # nunca se pisa una descarga anterior
        salida = carpeta_raw / ahora.strftime("%Y-%m-%d_%H%M%S")
    salida.mkdir(parents=True)
    manifiesto = {"descargado_utc": ahora.isoformat(timespec="seconds"), "fuentes": {}}
    for clave in fuentes or FUENTES:
        f = FUENTES[clave]
        print(f"Descargando {clave} ...")
        info = _descargar(f["url"], salida / f["archivo"])
        if f["metadata"]:
            meta = _descargar(f["metadata"], salida / f["archivo"].replace(".csv", ".metadata.json"))
            info["metadata"] = meta["archivo"]
        info["cita"] = f["cita"]
        manifiesto["fuentes"][clave] = info
        print(f"  ok: {info['bytes']:,} bytes, sha256 {info['sha256'][:12]}…")
    (salida / "manifest.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False), encoding="utf-8")
    return salida
