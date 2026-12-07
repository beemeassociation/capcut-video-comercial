"""Arma el plan de capas de un video a partir de sus palabras con tiempos y de una guía corta.

Uso:
    python3 plan_desde_palabras.py <palabras.json> <guia.json> <plan.json>

`palabras.json` sale de transcribir_linea.py. La guía dice qué va en el gancho, qué palabras se
agrandan, qué tarjetas de B-roll entran y cuál es el llamado a la acción. El resultado es el plan que
lee capas_capcut.py. Todo queda en pistas con nombre para corregirlo a mano en CapCut.
"""
import json
import re
import sys
from pathlib import Path

SONIDOS = Path(__file__).resolve().parent / "sonidos"
ROJO, VERDE, BLANCO, NEGRO = "#D7263D", "#1E7F4F", "#FFFFFF", "#000000"

# Formas que se van turnando en las palabras grandes: tamaños, colores, cajas y entradas distintas.
FORMAS = [
    {"tamano": 22, "color": BLANCO, "negrita": True, "rotacion": -3, "y": -0.16,
     "contorno": {"color": NEGRO, "ancho": 0.08}, "entrada": "Acercamiento"},
    {"tamano": 17, "color": BLANCO, "negrita": True, "rotacion": 2, "y": -0.22,
     "caja": {"color": ROJO, "alfa": 1.0, "radio": 0.25}, "entrada": "Deslizamiento hacia arriba"},
    {"tamano": 25, "color": ROJO, "negrita": True, "rotacion": 0, "y": -0.14,
     "contorno": {"color": BLANCO, "ancho": 0.08}, "entrada": "Acercamiento"},
    {"tamano": 16, "color": BLANCO, "negrita": True, "rotacion": -2, "y": -0.24,
     "caja": {"color": VERDE, "alfa": 1.0, "radio": 0.25}, "entrada": "Aparición hacia abajo"},
    {"tamano": 20, "color": NEGRO, "negrita": True, "rotacion": 3, "y": -0.18,
     "caja": {"color": BLANCO, "alfa": 1.0, "radio": 0.25}, "entrada": "Deslizar hacia la derecha"},
]


def limpia(palabra):
    return re.sub(r"[^\wáéíóúñü]", "", palabra.lower())


def buscar(palabras, texto, en):
    """Índice de la palabra `texto` más cercana al segundo `en`."""
    candidatas = [i for i, p in enumerate(palabras) if limpia(p["palabra"]) == limpia(texto)]
    if not candidatas:
        raise SystemExit(f"La guía pide la palabra «{texto}» y no está en la transcripción.")
    return min(candidatas, key=lambda i: abs(palabras[i]["desde"] - en))


def main():
    datos = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    guia = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    palabras, cortes, total = datos["palabras"], datos["cortes"], datos["duracion"]
    textos, sonidos, capas, flashes = [], [], [], []

    # --- palabras grandes
    grandes = {}  # índice de palabra -> cuántas palabras ocupa
    for n, clave in enumerate(guia.get("claves", [])):
        i = buscar(palabras, clave["palabra"], clave["en"])
        largo = clave.get("palabras", 1)
        grandes[i] = largo
        desde = palabras[i]["desde"]
        hasta = min(total, max(palabras[i + largo - 1]["hasta"] + 0.45, desde + 0.9))
        forma = dict(FORMAS[n % len(FORMAS)])
        texto = clave.get("texto") or " ".join(limpia(p["palabra"]) for p in palabras[i:i + largo]).upper()
        textos.append({"desde": round(desde, 3), "hasta": round(hasta, 3), "texto": texto, "pista": "palabras",
                       "x": 0, **forma})
        if clave.get("sonido", True):
            sonidos.append({"archivo": str(SONIDOS / "pop.wav"), "en": round(desde, 3), "volumen": 0.35, "pista": "sfx"})
    tapadas = {j for i, largo in grandes.items() for j in range(i, i + largo)}

    # --- subtítulos chicos, de una a tres palabras, sin las que ya van en grande
    grupo = []

    def cerrar(siguiente_desde):
        if not grupo:
            return
        desde = grupo[0]["desde"]
        hasta = min(siguiente_desde, grupo[-1]["hasta"] + 0.3)
        if hasta - desde >= 0.1:
            textos.append({"desde": round(desde, 3), "hasta": round(hasta, 3), "pista": "subtitulos",
                           "texto": " ".join(p["palabra"] for p in grupo).strip(" ,"),
                           "tamano": 10, "x": 0, "y": -0.42, "color": BLANCO,
                           "sombra": {"color": NEGRO, "alfa": 0.7, "distancia": 3, "angulo": -45, "difuminado": 0.4}})
        grupo.clear()

    for i, p in enumerate(palabras):
        if i in tapadas:
            cerrar(p["desde"])
            continue
        grupo.append(p)
        siguiente = palabras[i + 1]["desde"] if i + 1 < len(palabras) else total
        if (len(grupo) == 3 or p["palabra"][-1:] in ".,?!" or siguiente - p["hasta"] > 0.35
                or (i + 1) in tapadas):
            cerrar(siguiente)
    cerrar(total)

    # --- gancho arriba
    g = guia.get("gancho")
    if g:
        texto = {"desde": 0, "hasta": g["hasta"], "texto": g["texto"], "pista": "gancho", "tamano": 13.9,
                 "x": 0, "y": 0.8, "color": BLANCO, "negrita": True,
                 "caja": {"color": NEGRO, "alfa": 1.0, "radio": 0.3}, "entrada": "Acercamiento"}
        if g.get("resaltar"):
            texto["resaltar"] = [{"palabra": g["resaltar"], "color": ROJO}]
        textos.append(texto)
        sonidos.append({"archivo": str(SONIDOS / "clic.wav"), "en": 0, "volumen": 0.6, "pista": "sfx"})

    # --- llamado a la acción
    c = guia.get("cta")
    if c:
        textos.append({"desde": c["desde"], "hasta": c["hasta"], "texto": c["texto"], "pista": "cta", "tamano": 15,
                       "x": 0, "y": 0.78, "color": NEGRO, "negrita": True,
                       "caja": {"color": BLANCO, "alfa": 1.0, "radio": 0.3}, "entrada": "Acercamiento"})
        sonidos.append({"archivo": str(SONIDOS / "clic.wav"), "en": c["desde"], "volumen": 0.7, "pista": "sfx"})

    # --- tarjetas de B-roll, en las esquinas de arriba
    for t in guia.get("tarjetas", []):
        lado = -0.62 if t.get("lado", "der") == "izq" else 0.62
        capas.append({"archivo": t["archivo"], "desde": t["desde"], "hasta": t["hasta"],
                      "inicio_fuente": t.get("inicio_fuente", 0), "x": lado, "y": t.get("y", 0.7),
                      "escala": t.get("escala", 0.26), "pista": "tarjetas", "volumen": 0,
                      "entrada_pop": {"duracion": 0.2, "desde_escala": 0.6, "rebote": 1.08}})
        sonidos.append({"archivo": str(SONIDOS / "pop.wav"), "en": t["desde"], "volumen": 0.4, "pista": "sfx"})

    # --- flash y soplido donde cambia la toma de origen
    for antes, despues in zip(cortes, cortes[1:]):
        if antes["archivo"] != despues["archivo"]:
            flashes.append({"en": despues["desde"], "modo": "auto"})
            sonidos.append({"archivo": str(SONIDOS / "soplido.wav"), "en": max(0, despues["desde"] - 0.12),
                            "volumen": 0.45, "pista": "sfx"})

    plan = {"nota": f"Plan generado para {datos['borrador']} · {datos['linea']}.",
            "textos": sorted(textos, key=lambda x: (x["pista"], x["desde"])),
            "capas": capas, "sonidos": sorted(sonidos, key=lambda x: x["en"]), "flashes": flashes,
            "zooms": guia.get("zooms", [])}
    Path(sys.argv[3]).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(textos)} textos · {len(capas)} tarjetas · {len(sonidos)} sonidos · {len(flashes)} flashes "
          f"· {len(plan['zooms'])} zooms → {sys.argv[3]}")


if __name__ == "__main__":
    main()
