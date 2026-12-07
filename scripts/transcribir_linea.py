"""Transcribe una línea de tiempo de CapCut con los tiempos de cada palabra.

Lee los cortes de la pista principal de video y los elementos de las pistas de audio, arma el audio tal
como suena en la línea de tiempo (cada elemento con su volumen; 0 lo silencia) y lo transcribe. No escribe
nada en la carpeta de CapCut.

Uso:
    uv run -q --with mlx-whisper python transcribir_linea.py --origen "<borrador>" \
        [--linea "<línea de tiempo>"] --salida <carpeta> [--desde S] [--hasta S] \
        [--velocidad V | --velocidades V1,V2,...]

Deja en <carpeta>: audio.wav, palabras.json (cortes, audios, frases y palabras con sus tiempos) y guion.md.

--velocidades lleva una velocidad por clip de la pista principal, ya recortada, separadas por comas y con
punto decimal (por ejemplo «1,1.05,1.1»). No se puede usar junto con --velocidad. Si la línea tiene pistas
de audio propias, ninguna velocidad puede ser distinta de 1: esas pistas no se pueden reacomodar.
"""
import argparse
import json
import subprocess
import sys
import wave
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capas_capcut import ErrorCapas, carpeta_del_borrador, elegir_linea, leer_json, lineas_del_borrador

FRECUENCIA = 16000
MODELO = "mlx-community/whisper-large-v3-turbo"
VELOCIDAD_MINIMA, VELOCIDAD_MAXIMA = 0.5, 3.0     # las mismas que acepta capas_capcut.py
TOLERANCIA = 0.04                                 # segundos para reconocer un límite de clip
AUDIBLE = 0.01                                    # bajo este volumen, un elemento de audio no se cuenta como voz


def cortes_de_la_linea(d):
    """Segmentos de la primera pista de video: inicio y fin en la línea, fuente y velocidad."""
    materiales = {m["id"]: m for m in d["materials"].get("videos", [])}
    pista = next((p for p in d["tracks"] if p["type"] == "video"), None)
    if pista is None:
        raise ErrorCapas("La línea de tiempo no tiene pista de video.")
    cortes = []
    for s in pista["segments"]:
        destino, fuente = s["target_timerange"], s.get("source_timerange") or {}
        material = materiales.get(s["material_id"], {})
        cortes.append({
            "desde": destino["start"] / 1e6, "hasta": (destino["start"] + destino["duration"]) / 1e6,
            "archivo": material.get("path", ""), "fuente_desde": fuente.get("start", 0) / 1e6,
            "fuente_dura": fuente.get("duration", destino["duration"]) / 1e6,
            "velocidad": float(s.get("speed") or 1.0), "volumen": float(s.get("volume", 1.0)),
        })
    return cortes


def audios_de_la_linea(d):
    """Elementos de las pistas de audio: inicio y fin en la línea, archivo, fuente, velocidad y volumen."""
    materiales = {m["id"]: m for m in d["materials"].get("audios", [])}
    audios = []
    for numero, pista in enumerate(d["tracks"]):
        if pista["type"] != "audio":
            continue
        for s in pista["segments"]:
            material = materiales.get(s.get("material_id"))
            destino, fuente = s["target_timerange"], s.get("source_timerange")
            if material is None or not fuente:
                continue
            audios.append({
                "desde": destino["start"] / 1e6, "hasta": (destino["start"] + destino["duration"]) / 1e6,
                "archivo": material.get("path", ""), "fuente_desde": fuente.get("start", 0) / 1e6,
                "fuente_dura": fuente.get("duration", destino["duration"]) / 1e6,
                "velocidad": float(s.get("speed") or 1.0), "volumen": float(s.get("volume", 1.0)),
                "pista": numero,
            })
    return sorted(audios, key=lambda a: (a["desde"], a["pista"]))


def elegir_cortes(cortes, desde, hasta):
    """Los cortes que quedan entre --desde y --hasta (tiempos de la línea original, en límites de clip)."""
    limites = [c["desde"] for c in cortes] + [cortes[-1]["hasta"]]
    for nombre, valor in (("--desde", desde), ("--hasta", hasta)):
        if valor is not None and min(abs(valor - x) for x in limites) > TOLERANCIA:
            cerca = ", ".join(f"{x:.3f}" for x in sorted(limites, key=lambda x: abs(x - valor))[:3])
            raise ErrorCapas(f"{nombre} {valor} no cae en un límite de clip. Los más cercanos: {cerca}.")
    d0 = 0.0 if desde is None else desde
    h0 = limites[-1] if hasta is None else hasta
    elegidos = [c for c in cortes if c["desde"] >= d0 - TOLERANCIA and c["hasta"] <= h0 + TOLERANCIA]
    if not elegidos:
        raise ErrorCapas("El recorte no deja ningún clip.")
    return elegidos


def leer_velocidades(texto):
    """«1,1.05,1.1» -> [1.0, 1.05, 1.1]. Coma entre valores y punto decimal."""
    try:
        valores = [float(x) for x in texto.split(",") if x.strip()]
    except ValueError:
        raise ErrorCapas(f"--velocidades «{texto}»: van números separados por comas, con punto decimal "
                         f"(por ejemplo «1,1.05,1.1»).")
    if not valores:
        raise ErrorCapas("--velocidades está vacío.")
    return valores


def recortar_y_acelerar(cortes, desde, hasta, velocidad=1.0, velocidades=None):
    """Deja los cortes en la línea de tiempo final: primero el recorte por límites de clip, después la velocidad.

    `velocidad` cambia todos los clips por igual; `velocidades` lleva una por clip ya recortado. La duración
    de cada clip en la línea final es `fuente_dura / (velocidad que ya tenía × velocidad nueva)` y los clips
    quedan seguidos. Devuelve los cortes nuevos y el bloque «principal» que capas_capcut.py necesita.
    """
    if velocidad is None:
        velocidad = 1.0
    elegidos = elegir_cortes(cortes, desde, hasta)
    if velocidades is not None:
        if len(velocidades) != len(elegidos):
            raise ErrorCapas(f"--velocidades trae {len(velocidades)} valores y la pista principal tiene "
                             f"{len(elegidos)} clips después del recorte: va uno por clip.")
        por_clip = [float(v) for v in velocidades]
    else:
        por_clip = [float(velocidad)] * len(elegidos)
    for v in por_clip:
        if not VELOCIDAD_MINIMA <= v <= VELOCIDAD_MAXIMA:
            raise ErrorCapas(f"La velocidad {v} está fuera de lo que acepta capas_capcut.py "
                             f"({VELOCIDAD_MINIMA} a {VELOCIDAD_MAXIMA}).")
    nuevos, cursor = [], 0.0
    for c, nueva in zip(elegidos, por_clip):
        v = c["velocidad"] * nueva
        dura = c["fuente_dura"] / v
        nuevos.append({**c, "desde": cursor, "hasta": cursor + dura, "velocidad": v})
        cursor += dura
    principal = {}
    if desde is not None:
        principal["desde"] = desde
    if hasta is not None:
        principal["hasta"] = hasta
    base = desde if desde is not None else 0.0      # a crop alone already moves the clips (capas does that too)
    compactado = any(abs((c["desde"] - base) - n["desde"]) > 1e-6 for c, n in zip(elegidos, nuevos))
    if velocidades is not None:
        if compactado or any(abs(v - 1.0) > 1e-6 for v in por_clip):
            principal["velocidades"] = por_clip
    elif abs(velocidad - 1.0) > 1e-6 or compactado:
        # Also at speed 1 when the clips moved (first clip at 0, gaps closed): capas_capcut.py then compacts
        # the main track the same way, so the words keep landing on their frames.
        principal["velocidad"] = velocidad
    return nuevos, principal


def recortar_audios(audios, desde, hasta, cambia_velocidad):
    """Corre los elementos de audio al tiempo final: quedan los que caen entre `desde` y `hasta` (segundos de
    la línea original, en límites de clip), movidos al segundo 0. Uno que cruza el recorte es un error, como en
    capas_capcut.py. Con cualquier velocidad distinta de 1 no se pueden reacomodar: también es un error."""
    if not audios:
        return []
    if cambia_velocidad:
        raise ErrorCapas(
            "La línea tiene pistas de audio propias (por ejemplo una voz en off) y se pidió cambiar la velocidad: "
            "esas pistas no se pueden reacomodar al nuevo tiempo de cada clip. Transcribe sin --velocidad ni "
            "--velocidades, o quita esas pistas del borrador.")
    quedan = []
    for a in audios:
        if a["hasta"] <= desde + 1e-3 or a["desde"] >= hasta - 1e-3:
            continue
        if a["desde"] < desde - TOLERANCIA or a["hasta"] > hasta + TOLERANCIA:
            raise ErrorCapas(f"El elemento de audio de {a['desde']:.3f} a {a['hasta']:.3f} s cruza el recorte "
                             f"({desde:.3f}–{hasta:.3f} s) y la herramienta no parte elementos. Ajústalo en CapCut "
                             f"o cambia el recorte.")
        quedan.append({**a, "desde": max(0.0, a["desde"] - desde), "hasta": a["hasta"] - desde})
    return quedan


def audio_del_corte(corte):
    """PCM mono de 16 kHz del tramo de la fuente, a la velocidad del clip."""
    filtros = []
    if abs(corte["velocidad"] - 1.0) > 1e-3:
        filtros = ["-af", f"atempo={corte['velocidad']:.5f}"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{corte['fuente_desde']:.6f}",
           "-t", f"{corte['fuente_dura']:.6f}", "-i", corte["archivo"], "-vn", *filtros,
           "-ac", "1", "-ar", str(FRECUENCIA), "-f", "s16le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout if r.returncode == 0 else b""


def armar_audio(cortes, duracion, destino, audios=()):
    """Mezcla los cortes de la pista principal y los elementos de audio, cada uno con su volumen (0 lo
    silencia), y escribe un WAV mono de 16 kHz. Si la mezcla se pasa del máximo, se baja entera (no se
    recorta). Devuelve los archivos que no se encontraron."""
    muestras = int(duracion * FRECUENCIA)
    mezcla = [0.0] * muestras
    faltan = []
    for c in list(cortes) + list(audios):
        if not Path(c["archivo"]).is_file():
            faltan.append(c["archivo"])
            continue
        if c["volumen"] <= 0:
            continue
        pcm = audio_del_corte(c)
        datos = array("h")
        datos.frombytes(pcm[:len(pcm) // 2 * 2])
        if sys.byteorder == "big":
            datos.byteswap()
        inicio = int(c["desde"] * FRECUENCIA)
        largo = min(len(datos), int((c["hasta"] - c["desde"]) * FRECUENCIA), muestras - inicio)
        volumen = c["volumen"]
        for k in range(max(0, largo)):
            mezcla[inicio + k] += datos[k] * volumen
    pico = max((abs(x) for x in mezcla), default=0.0)
    escala = 32767 / pico if pico > 32767 else 1.0
    salida = array("h", (int(round(x * escala)) for x in mezcla))
    if sys.byteorder == "big":
        salida.byteswap()
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FRECUENCIA)
        w.writeframes(salida.tobytes())
    return sorted(set(faltan))


def medir_nivel(elemento):
    """Sonoridad (LUFS) del tramo de la fuente, tal como está grabado (sin el volumen del clip). None si no se
    pudo medir (sin archivo, sin audio o en silencio)."""
    if not Path(elemento["archivo"]).is_file():
        return None
    from armar_plan import medir_lufs
    nivel = medir_lufs(elemento["archivo"], [(elemento["fuente_desde"], elemento["fuente_dura"])])
    return None if nivel is None else round(nivel, 1)


def redondear(elemento):
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in elemento.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origen", required=True)
    ap.add_argument("--linea")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--idioma", default="es")
    ap.add_argument("--desde", type=float, help="segundo de la línea original donde empieza (límite de clip)")
    ap.add_argument("--hasta", type=float, help="segundo de la línea original donde termina (límite de clip)")
    rapidez = ap.add_mutually_exclusive_group()
    rapidez.add_argument("--velocidad", type=float, help="velocidad que se le dará a toda la pista principal")
    rapidez.add_argument("--velocidades", help="una velocidad por clip de la pista principal ya recortada, "
                                               "separadas por comas y con punto decimal: «1,1.05,1.1»")
    args = ap.parse_args(argv)

    carpeta = carpeta_del_borrador(args.origen)
    _, lineas = lineas_del_borrador(carpeta)
    linea = elegir_linea(lineas, args.linea)
    d = leer_json(linea["json"])
    cortes = cortes_de_la_linea(d)
    velocidades = leer_velocidades(args.velocidades) if args.velocidades is not None else None
    elegidos = elegir_cortes(cortes, args.desde, args.hasta)
    cambia = any(abs(v - 1.0) > 1e-6 for v in (velocidades or [args.velocidad or 1.0]))
    if args.desde is None and args.hasta is None:      # sin recorte, la voz en off puede seguir después del clip
        audios = recortar_audios(audios_de_la_linea(d), 0.0, float("inf"), cambia)
    else:                                               # con recorte, como capas_capcut.py: entre clips que quedan
        audios = recortar_audios(audios_de_la_linea(d), elegidos[0]["desde"], elegidos[-1]["hasta"], cambia)
    cortes, principal = recortar_y_acelerar(cortes, args.desde, args.hasta, args.velocidad, velocidades)
    duracion = max([cortes[-1]["hasta"]] + [a["hasta"] for a in audios])
    voz_en_audio = any(a["volumen"] > AUDIBLE and Path(a["archivo"]).is_file() for a in audios)

    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    faltan = armar_audio(cortes, duracion, salida / "audio.wav", audios)
    for elemento in cortes + audios:
        elemento["nivel_lufs"] = medir_nivel(elemento)

    import mlx_whisper
    r = mlx_whisper.transcribe(str(salida / "audio.wav"), path_or_hf_repo=MODELO, language=args.idioma,
                               word_timestamps=True, condition_on_previous_text=False)
    frases, palabras = [], []
    for s in r.get("segments", []):
        frases.append({"desde": round(s["start"], 2), "hasta": round(s["end"], 2), "texto": s["text"].strip(),
                       "sin_voz": round(s.get("no_speech_prob", 0), 2)})
        for w in s.get("words", []):
            palabras.append({"desde": round(float(w["start"]), 3), "hasta": round(float(w["end"]), 3),
                             "palabra": w["word"].strip()})

    datos = {"borrador": carpeta.name, "linea": linea["name"], "duracion": round(duracion, 3),
             "cortes": [redondear(c) for c in cortes]}
    if audios:
        datos["audios"] = [redondear(a) for a in audios]
    if voz_en_audio:
        datos["voz_en_audio"] = True
    datos.update(frases=frases, palabras=palabras, fuentes_que_faltan=faltan)
    if principal:
        datos["principal"] = principal   # los tiempos de este archivo ya están en la línea final
    (salida / "palabras.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")

    def nivel(x):
        return "sin medir" if x.get("nivel_lufs") is None else f"{x['nivel_lufs']:.1f} LUFS".replace(".", ",")

    lineas_md = [f"# {carpeta.name} · {linea['name']}", "",
                 f"{duracion:.1f} s · {len(cortes)} cortes · {len(palabras)} palabras "
                 f"({len(palabras) / duracion:.2f} por segundo)", "", "## Cortes", ""]
    lineas_md += [f"- `{c['desde']:.2f}–{c['hasta']:.2f}` {Path(c['archivo']).name} "
                  f"(fuente {c['fuente_desde']:.2f} s, volumen {c['volumen']:g}, {nivel(c)})" for c in cortes]
    if audios:
        lineas_md += ["", "## Pistas de audio" + (" (la voz va acá)" if voz_en_audio else ""), ""]
        lineas_md += [f"- `{a['desde']:.2f}–{a['hasta']:.2f}` {Path(a['archivo']).name} "
                      f"(fuente {a['fuente_desde']:.2f} s, volumen {a['volumen']:g}, {nivel(a)})" for a in audios]
    lineas_md += ["", "## Lo que se dice", ""]
    lineas_md += [f"- `{f['desde']:.2f}–{f['hasta']:.2f}` {f['texto']}"
                  + (" (dudoso: puede no ser voz)" if f["sin_voz"] > 0.5 else "") for f in frases]
    if faltan:
        lineas_md += ["", "## Fuentes que no se encontraron", ""] + [f"- {x}" for x in faltan]
    (salida / "guion.md").write_text("\n".join(lineas_md) + "\n", encoding="utf-8")
    print(f"{carpeta.name} · {linea['name']}: {duracion:.1f} s, {len(cortes)} cortes, {len(audios)} elementos de "
          f"audio, {len(palabras)} palabras → {salida}")


if __name__ == "__main__":
    try:
        main()
    except ErrorCapas as error:
        sys.exit(f"Error: {error}")
