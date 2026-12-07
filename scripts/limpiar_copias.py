#!/usr/bin/env python3
"""Manda a la papelera de CapCut las copias viejas que hizo capas_capcut.py.

Uso:
  python3 limpiar_copias.py --prefijo "Mi video · capas v" [--excepto "Mi video · capas v4"] --probar
  python3 limpiar_copias.py "Mi video · capas v1" "Mi video · capas v2"

Mueve cada copia elegida a la carpeta `.recycle_bin` de los borradores de CapCut (desde ahí se recupera o se
borra en CapCut, en «Papelera») y la quita de `root_meta_info.json`, después de guardar un respaldo de ese
archivo junto a él (`root_meta_info.respaldo-AAAAMMDD-HHMMSS.json`).

Reglas de seguridad:
- Solo mueve carpetas que creó capas_capcut.py (tienen el archivo `.generado_capas`). Las demás se informan y
  se dejan.
- Nunca mueve un borrador que es el origen de una copia, aunque coincida con el nombre o el prefijo.
- Nunca toca lo que no coincide.
- Con `--probar` solo muestra qué haría. Sin `--probar`, se niega a correr con CapCut abierto.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

DRAFTS = Path.home() / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
MARCA = ".generado_capas"  # la deja capas_capcut.py en cada copia
PAPELERA = ".recycle_bin"
META = "root_meta_info.json"


class ErrorLimpieza(Exception):
    """Un problema que se le explica a la persona; no se movió nada."""


def capcut_abierto():
    return subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode == 0


def origenes_de_copias(carpeta):
    """Rutas de los borradores que alguna copia de capas_capcut.py declara como su origen."""
    origenes = set()
    for marca in carpeta.glob(f"*/{MARCA}"):
        try:
            origen = json.loads(marca.read_text(encoding="utf-8")).get("origen")
        except (OSError, ValueError):
            continue
        if origen:
            origenes.add(Path(origen).resolve())
    return origenes


def elegir(carpeta, nombres, prefijo, excepto):
    """(se mueven, se dejan con su motivo). Nunca incluye algo que no coincida."""
    candidatas = sorted(p for p in carpeta.iterdir() if p.is_dir() and not p.name.startswith("."))
    pedidas = [p for p in candidatas
               if (p.name in nombres or (prefijo and p.name.startswith(prefijo))) and p.name not in excepto]
    faltan = sorted(set(nombres) - {p.name for p in candidatas})
    origenes = origenes_de_copias(carpeta)
    mover, dejar = [], []
    for p in pedidas:
        if p.resolve() in origenes:
            dejar.append((p, "es el origen de una copia"))
        elif not (p / MARCA).is_file():
            dejar.append((p, f"no la creó capas_capcut.py (no tiene {MARCA})"))
        else:
            mover.append(p)
    return mover, dejar, faltan


def destino_libre(papelera, nombre):
    destino, n = papelera / nombre, 2
    while destino.exists():
        destino, n = papelera / f"{nombre} ({n})", n + 1
    return destino


def quitar_de_meta(carpeta, movidas):
    """Quita las copias movidas de root_meta_info.json; deja un respaldo antes. Devuelve (quitadas, respaldo)."""
    archivo = carpeta / META
    if not archivo.is_file():
        return 0, None
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    rutas = {str(p) for p in movidas} | {str(p.resolve()) for p in movidas}
    antes = datos.get("all_draft_store", [])
    quedan = [e for e in antes if e.get("draft_fold_path") not in rutas]
    if len(quedan) == len(antes):
        return 0, None
    respaldo = carpeta / f"root_meta_info.respaldo-{time.strftime('%Y%m%d-%H%M%S')}.json"
    shutil.copyfile(archivo, respaldo)
    datos["all_draft_store"] = quedan
    temporal = archivo.with_name(archivo.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporal.replace(archivo)
    return len(antes) - len(quedan), respaldo


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("nombres", nargs="*", help="nombres exactos de las copias que se mandan a la papelera")
    ap.add_argument("--prefijo", help="manda también todas las copias cuyo nombre empieza así")
    ap.add_argument("--excepto", action="append", default=[], metavar="NOMBRE",
                    help="nombre exacto que se deja aunque coincida (se puede repetir)")
    ap.add_argument("--probar", action="store_true", help="solo muestra qué haría; no mueve nada")
    ap.add_argument("--carpeta", default=str(DRAFTS), help="carpeta de borradores de CapCut (por defecto la de macOS)")
    args = ap.parse_args(argv)
    try:
        if not args.nombres and not args.prefijo:
            raise ErrorLimpieza("Indica nombres de copias o --prefijo.")
        if args.prefijo is not None and not args.prefijo.strip():
            raise ErrorLimpieza("--prefijo no puede estar vacío: elegiría todos los borradores.")
        carpeta = Path(args.carpeta).expanduser()
        if not carpeta.is_dir():
            raise ErrorLimpieza(f"No existe la carpeta de borradores {carpeta}.")
        mover, dejar, faltan = elegir(carpeta, set(args.nombres), args.prefijo, set(args.excepto))
        for nombre in faltan:
            print(f"No existe: «{nombre}»")
        for p, motivo in dejar:
            print(f"Se deja: «{p.name}» ({motivo})")
        if not mover:
            print("No hay copias que mover.")
            return 0
        if args.probar:
            for p in mover:
                print(f"Iría a la papelera: «{p.name}»")
            print(f"Modo de prueba: no se movió nada ({len(mover)} copia(s)).")
            return 0
        if capcut_abierto():
            raise ErrorLimpieza("CapCut está abierto: ciérralo y vuelve a correr (o usa --probar).")
        papelera = carpeta / PAPELERA
        papelera.mkdir(exist_ok=True)
        movidas = []
        try:
            for p in mover:
                destino = destino_libre(papelera, p.name)
                shutil.move(str(p), str(destino))
                movidas.append(p)
                print(f"A la papelera: «{p.name}» → {destino.relative_to(carpeta)}")
        finally:
            # Aunque una falle, las que ya se movieron salen del índice: así no quedan entradas sin carpeta.
            if movidas:
                quitadas, respaldo = quitar_de_meta(carpeta, movidas)
                if respaldo:
                    print(f"{META}: {quitadas} entrada(s) quitada(s). Respaldo: {respaldo.name}")
        print("Abre CapCut: las copias aparecen en «Papelera», de donde se recuperan o se borran.")
    except ErrorLimpieza as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
