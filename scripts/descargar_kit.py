#!/usr/bin/env python3
"""Baja el kit de sonidos de sonidos/KIT.md y lo deja listo en sonidos/kit/.

Uso:
  python3 descargar_kit.py            # baja los que faltan
  python3 descargar_kit.py --probar   # solo dice qué bajaría y qué hay que agregar a mano
  python3 descargar_kit.py --forzar   # vuelve a bajar también los que ya están

Los sonidos de MyInstants se bajan desde la URL de la tabla de KIT.md. Cada uno se procesa como el kit
original: se le quita el silencio del principio y de la cola y se lleva su pico a −3 dBFS. Al final se mide
dónde quedó el golpe («pico a») para compararlo con la tabla.

Los de la biblioteca de CapCut y los que no tienen origen registrado no se pueden bajar: se listan para
agregarlos a mano con el mismo nombre de archivo. Hace falta ffmpeg.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from array import array
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KIT_MD = AQUI / "sonidos" / "KIT.md"
KIT = AQUI / "sonidos" / "kit"
UMBRAL_INICIO, UMBRAL_COLA = "-70dB", "-60dB"   # los que mejor reproducen las duraciones del kit original
PICO_OBJETIVO = -3.0
AGENTE = "Mozilla/5.0 (compatible; capcut-video-comercial)"


def leer_tabla(texto):
    """[(archivo, origen, url o None, pico_a o None)] de la tabla «Sonidos» de KIT.md."""
    filas = []
    for linea in texto.splitlines():
        m = re.match(r"\| `([^`]+\.mp3)` \|", linea)
        if not m:
            continue
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        url = re.search(r"<(https://[^>]+)>", celdas[2])
        pico = re.match(r"([\d,]+) s", celdas[4])
        filas.append((m.group(1), celdas[2], url.group(1) if url else None,
                      float(pico.group(1).replace(",", ".")) if pico else None))
    return filas


def ffmpeg(*args):
    corrida = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", *args], capture_output=True, text=True)
    if corrida.returncode:
        raise RuntimeError(corrida.stderr.strip().splitlines()[-1] if corrida.stderr.strip() else "ffmpeg falló")
    return corrida.stderr


def procesar(crudo, destino):
    """Sin silencio al principio ni a la cola, y con el pico a PICO_OBJETIVO dBFS."""
    recorte = (f"silenceremove=start_periods=1:start_threshold={UMBRAL_INICIO},areverse,"
               f"silenceremove=start_periods=1:start_threshold={UMBRAL_COLA},areverse")
    with tempfile.TemporaryDirectory() as tmp:
        medio = Path(tmp) / "recortado.wav"
        ffmpeg("-y", "-i", str(crudo), "-af", recorte, str(medio))
        m = re.search(r"max_volume: (-?[\d.]+) dB", ffmpeg("-i", str(medio), "-af", "volumedetect", "-f", "null", "-"))
        ganancia = PICO_OBJETIVO - float(m.group(1)) if m else 0.0
        ffmpeg("-y", "-i", str(medio), "-af", f"volume={ganancia:.2f}dB", "-c:a", "libmp3lame", "-q:a", "2",
               str(destino))


def medir(archivo):
    """(duración en s, segundo del pico)."""
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(archivo), "-ac", "1", "-ar", "48000", "-f", "s16le",
                            "-"], capture_output=True).stdout
    muestras = array("h", crudo[: len(crudo) // 2 * 2])
    if not muestras:
        return 0.0, 0.0
    pico = max(range(len(muestras)), key=lambda i: abs(muestras[i]))
    return len(muestras) / 48000, pico / 48000


def bajar(url, destino):
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(pedido, timeout=30) as respuesta, open(destino, "wb") as salida:
        shutil.copyfileobj(respuesta, salida)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--probar", action="store_true", help="solo muestra qué bajaría; no baja nada")
    ap.add_argument("--forzar", action="store_true", help="vuelve a bajar también los que ya están")
    args = ap.parse_args(argv)
    if not args.probar and not shutil.which("ffmpeg"):
        print("Error: hace falta ffmpeg.", file=sys.stderr)
        return 2
    filas = leer_tabla(KIT_MD.read_text(encoding="utf-8"))
    if not filas:
        print(f"Error: no encontré la tabla de sonidos en {KIT_MD}.", file=sys.stderr)
        return 2
    KIT.mkdir(parents=True, exist_ok=True)
    a_mano, fallas, bajados = [], [], 0
    for archivo, origen, url, pico_tabla in filas:
        destino = KIT / archivo
        if destino.exists() and not args.forzar:
            print(f"Ya está: {archivo}")
            continue
        if not url:
            a_mano.append((archivo, origen))
            continue
        if args.probar:
            print(f"Bajaría: {archivo} ← {url}")
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:
                crudo = Path(tmp) / "crudo.mp3"
                bajar(url, crudo)
                procesar(crudo, destino)
        except Exception as error:  # una falla no frena a los demás
            fallas.append((archivo, str(error)[:160]))
            continue
        dura, pico = medir(destino)
        nota = f" (la tabla dice {pico_tabla:.2f} s)" if pico_tabla is not None else ""
        print(f"Listo: {archivo} · {dura:.2f} s · pico a {pico:.2f} s{nota}")
        bajados += 1
    if a_mano:
        print("\nAgrégalos a mano a sonidos/kit/ con este nombre de archivo:")
        for archivo, origen in a_mano:
            print(f"  {archivo}: {origen}")
    if fallas:
        print("\nNo se pudieron bajar:")
        for archivo, error in fallas:
            print(f"  {archivo}: {error}")
    if not args.probar:
        print(f"\n{bajados} bajado(s), {len(a_mano)} a mano, {len(fallas)} con falla.")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
