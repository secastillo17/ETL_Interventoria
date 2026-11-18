"""
Inventario LOCAL (se corre en el computador, no en Actions).

Antes de la migración, cada persona corre esto sobre sus discos, USB o
carpetas del computador. Genera un CSV con ruta, tamaño, fechas y md5 de
cada archivo, y marca los duplicados. El md5 es el mismo que calcula
Google Drive, así que después se puede saber qué ya está en la nube.

    python -m etl inventario "D:/Proyectos" --salida inventario_disco_D.csv
"""

from __future__ import annotations

import csv
import hashlib
from collections import defaultdict
from datetime import datetime
from pathlib import Path

IGNORAR = {"thumbs.db", "desktop.ini", ".ds_store"}


def md5_de(ruta: Path) -> str:
    # md5 se usa solo como huella para comparar con la que calcula Google Drive,
    # no como protección criptográfica.
    h = hashlib.md5(usedforsecurity=False)
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def _validar_rutas(carpeta: Path, salida: Path) -> tuple[Path, Path]:
    """Valida los argumentos de la línea de comandos antes de leer o escribir.

    La carpeta a inventariar debe existir y ser un directorio. El CSV de salida
    debe quedar dentro de la carpeta desde la que se corre el comando y no
    dentro de la carpeta inventariada, para no escribir fuera de lo previsto.
    """
    base = Path.cwd().resolve()
    carpeta = Path(carpeta).expanduser().resolve()
    if not carpeta.is_dir():
        raise ValueError(f"La carpeta a inventariar no existe o no es una carpeta: {carpeta}")
    salida = (base / Path(salida)).resolve()
    if salida.suffix.lower() != ".csv":
        raise ValueError("El archivo de salida debe tener extensión .csv")
    if not salida.is_relative_to(base):
        raise ValueError(f"El archivo de salida debe quedar dentro de {base}")
    if salida.is_relative_to(carpeta):
        raise ValueError("El archivo de salida no puede quedar dentro de la carpeta inventariada")
    return carpeta, salida


def ejecutar(carpeta: Path, salida: Path) -> Path:
    carpeta, salida = _validar_rutas(carpeta, salida)
    filas = []
    for ruta in sorted(carpeta.rglob("*")):
        if (ruta.is_symlink() or not ruta.is_file()
                or ruta.name.lower() in IGNORAR or ruta.name.startswith("~$")):
            continue
        st = ruta.stat()
        try:
            huella = md5_de(ruta)
        except OSError as exc:
            huella = f"ERROR: {exc}"
        filas.append({"ruta": str(ruta.parent.relative_to(carpeta)), "nombre": ruta.name,
                      "extension": ruta.suffix.lower(), "tamano_mb": round(st.st_size / 1048576, 3),
                      "modificado": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                      "md5": huella})
    grupos = defaultdict(list)
    for f in filas:
        grupos[f["md5"]].append(f)
    for f in filas:
        g = grupos[f["md5"]]
        f["duplicados"] = len(g) - 1
        f["primera_copia"] = "" if g[0] is f else f"{g[0]['ruta']}/{g[0]['nombre']}"
    salida.parent.mkdir(parents=True, exist_ok=True)
    with open(salida, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]) if filas else ["ruta"], delimiter=";")
        w.writeheader()
        w.writerows(filas)
    unicos = len(grupos)
    print(f"{len(filas)} archivos, {unicos} contenidos distintos, "
          f"{len(filas) - unicos} copias repetidas. Inventario en {salida}")
    return salida
