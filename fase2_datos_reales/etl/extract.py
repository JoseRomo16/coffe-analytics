"""Extract: descarga las fuentes tal cual y deja un manifiesto auditable.

Cada corrida queda en data/raw/<AAAA-MM-DD>/ con un manifest.json (url, fecha, bytes, sha256).
Los archivos crudos no se editan nunca: si algo cambia, se vuelve a descargar en otra carpeta.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

from .fuentes import FUENTES

HEADERS = {"User-Agent": "Our World In Data data fetch/1.0 (portfolio project)"}


def _descargar(url: str, destino: Path) -> dict:
    r = requests.get(url, headers=HEADERS, timeout=120)
    r.raise_for_status()
    destino.write_bytes(r.content)
    return {"url": url, "archivo": destino.name, "bytes": len(r.content),
            "sha256": hashlib.sha256(r.content).hexdigest()}


def extraer(carpeta_raw: Path, fuentes: list[str] | None = None) -> Path:
    fecha = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    salida = carpeta_raw / fecha
    salida.mkdir(parents=True, exist_ok=True)
    manifiesto = {"descargado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fuentes": {}}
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
