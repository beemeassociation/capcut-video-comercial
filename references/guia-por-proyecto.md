# Un generador de guías por proyecto

Para un video suelto, la guía se escribe a mano (ver [guia-y-plan.md](guia-y-plan.md)). Cuando un proyecto tiene varios videos (por ejemplo cinco shorts de un mismo lanzamiento, cada uno en su línea de tiempo), conviene un script que escriba la guía de cada uno. Así una corrección de la persona («no repitas los B-roll», «sin textos arriba») se aplica a todos con un cambio, y las guías se vuelven a generar cuando cambia la transcripción.

El script vive en la carpeta del proyecto (no en la skill) y tiene tres órdenes:

```sh
uv run -q --with mlx-whisper python guias.py transcribir   # palabras.json de cada línea, con su recorte y velocidades
python3 guias.py corregir                                  # arregla en palabras.json lo que Whisper escuchó mal
python3 guias.py guias                                     # escribe guia.json de cada línea
```

Y después, por cada línea, los pasos de siempre: `armar_plan.py`, `capas_capcut.py --probar`, la copia real.

## Las piezas

1. **Configuración por línea**: nombre de la línea de tiempo, recorte (`hasta`) y velocidades por tramo, escritas sobre la línea **original** (como la cortó la persona).
2. **Transcribir**: llama a `transcribir_linea.py` con el recorte y la velocidad por clip de cada línea.
3. **Correcciones de transcripción**: un diccionario `(palabra mal, segundo aproximado) → palabra bien` por línea; `""` la quita. Se aplica a `palabras.json` y no hace nada si ya se aplicó.
4. **Reloj**: convierte un segundo de la línea original al segundo de la línea final (después del recorte y las velocidades), clip por clip, usando los cortes de `palabras.json`. Así las notas («dice "bordado" en el 9,6 de su corte») se escriben una vez y siguen valiendo si cambian las velocidades.
5. **Catálogo**: lee el catálogo de B-roll por detalle (ver [broll.md](broll.md)) y arma `{detalle: [plano, …]}`.
6. **Planos por tramo**: para cada `(ventana, [detalles], sonido)`, saca piezas de 1,0–1,5 s de los planos de esos detalles (⭐ primero, sin «Baja», sin pisar los clips del corte) con su `cuando`.
7. **Común**: los valores que valen para todos los videos (las reglas aprobadas).
8. **Guardar**: une común + lo propio de cada video y escribe `guia.json`.

## Ejemplo mínimo

```python
"""Guías de los videos de un lanzamiento. Ver references/guia-por-proyecto.md de la skill."""
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SKILL = Path("<carpeta de la skill>/scripts")          # dónde están transcribir_linea.py y armar_plan.py
BORRADOR = "Lanzamiento"                               # el borrador que cortó la persona
LINEAS = {                                             # tiempos sobre la línea original
    "video-a": {"hasta": None, "velocidades": [(0, 5.0, 1.0), (5.0, 99, 1.1)]},
    "video-b": {"hasta": 41.2, "velocidades": None},
}
CORRECCIONES = {"video-a": {("marka", 3.1): "Marca"}}

# Las reglas aprobadas, en un solo lugar (ver reglas-de-edicion.md).
COMUN = {"objetivo_broll": 0.7, "usos_por_archivo": 2, "subtitulos": "abajo", "clics": "muchos",
         "flashes": "auto", "trazos": "auto", "voz": {"objetivo_lufs": -16, "tope": 8.0}, "claves": []}


def transcribir():
    for linea, cfg in LINEAS.items():
        args = [sys.executable, str(SKILL / "transcribir_linea.py"), "--origen", BORRADOR, "--linea", linea,
                "--salida", str(BASE / "lineas" / linea)]
        if cfg["hasta"]:
            args += ["--hasta", str(cfg["hasta"])]
        # con velocidades: calcula una por clip a partir de los tramos y pásala con --velocidades
        subprocess.run(args, check=True)


class Reloj:
    """Segundo de la línea original → segundo de la línea final, clip por clip."""

    def __init__(self, linea, cortes_originales):
        finales = json.loads((BASE / "lineas" / linea / "palabras.json").read_text())["cortes"]
        self.tramos = [(o0, o1, f["desde"], f["hasta"]) for (o0, o1), f in zip(cortes_originales, finales)]

    def __call__(self, t):
        for o0, o1, f0, f1 in self.tramos:
            if t <= o1:
                return round(f0 if t <= o0 else f0 + (t - o0) * (f1 - f0) / (o1 - o0), 3)
        return round(self.tramos[-1][3], 3)


def catalogo():
    """{detalle: [{ruta, desde, dura, que, estrella}]} desde el índice por detalle del catálogo."""
    salida, detalle = {}, None
    for linea in (BASE / "catalogo-detalles.md").read_text().splitlines():
        if m := re.match(r"#### ([a-z0-9-]+)", linea):
            detalle = salida.setdefault(m.group(1), [])
        elif (m := re.match(r"\| (⭐ )?`([^`]+)` \| ([\d,]+) \| ([\d,]+) \| (.+?) \| (.+?) \|$", linea)) and detalle is not None:
            estrella, ruta, desde, dura, que, calidad = m.groups()
            if "Baja" not in calidad or estrella:
                detalle.append({"ruta": ruta, "desde": float(desde.replace(",", ".")),
                                "dura": float(dura.replace(",", ".")), "que": que, "estrella": bool(estrella)})
    return salida


def planos(cat, detalles, cuando, corte=1.5, sonido=None):
    salida = []
    for d in detalles:
        for p in sorted(cat.get(d, []), key=lambda x: not x["estrella"]):
            t, fin = p["desde"], p["desde"] + p["dura"]
            while fin - t >= 1.0:
                item = {"archivo": p["ruta"], "desde": round(t, 2), "hasta": round(min(t + corte, fin), 2),
                        "cuando": cuando, "tema": d, "nota": p["que"][:90]}
                if sonido:
                    item["sonido"] = sonido
                salida.append(item)
                t += corte
    return salida


def guardar(linea, guia):
    (BASE / "lineas" / linea / "guia.json").write_text(json.dumps({**COMUN, **guia}, ensure_ascii=False, indent=1))


def video_a(cat, r):
    tramos = [((9.0, 10.6), ["bordado-logo"], "producto"), ((12.4, 14.2), ["elastico-cintura"], None)]
    broll = [p for (a, b), dets, son in tramos for p in planos(cat, dets, [r(a), r(b)], sonido=son)]
    broll += [{k: v for k, v in p.items() if k != "cuando"} for p in planos(cat, ["fit", "colores"], None)]
    guardar("video-a", {
        "gancho_hasta": r(4.1),
        "principal": [{"desde": 0, "hasta": r(2.2), "nota": "gancho a cámara"}],
        "cta": {"texto": "HAZ CLIC ACÁ 👇", "desde": r(30.4), "hasta": r(32.7)},
        "zooms_cara": [{"en": r(1.0)}],
        "carpeta_broll": str(BASE),
        "broll": broll,
    })
```

(`cortes_originales` se leen del `draft_info.json` de la línea, en solo lectura: los `target_timerange` de la pista principal pasados a segundos. `--info` de `capas_capcut.py` los muestra.)

## Buenas prácticas

- Los tiempos de cada video se escriben **sobre la línea original** y se pasan por el reloj: si cambian las velocidades, no se reescriben.
- Las reglas comunes van en `COMUN`, con un comentario que cite la corrección de la persona y su fecha. Si una corrección vale para todos los videos, se cambia ahí.
- El script **solo lee** los borradores de CapCut. Escribir siempre pasa por `capas_capcut.py`.
- Datos de la marca (nombres de productos, precios, códigos) solo si la persona los dio o están verificados.
- Corre `guias` cada vez que cambies el catálogo o las correcciones, y vuelve a armar los planes.
