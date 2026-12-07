#!/usr/bin/env python3
"""Arma el plan completo de capas de un video a partir de sus palabras con tiempos y de una guía corta.

Uso:
    python3 armar_plan.py <palabras.json> <guia.json> <plan.json> [--informe informe.md]

`palabras.json` sale de transcribir_linea.py (cortes de la pista principal y palabras con sus tiempos).
La guía la escribe una persona en pocas líneas: título, fin del gancho, palabras clave, ventanas donde
el video principal tiene que verse, banco de planos de B-roll, llamado a la acción, música, voz y zooms.
Su formato está en references/guia-y-plan.md y hay un ejemplo en ejemplo-guia.json.

El resultado es el plan que aplica capas_capcut.py sobre una copia del borrador:

- B-roll a pantalla completa en planos de 1,0 a 1,5 s, hasta el reparto pedido (70 % por defecto).
- Subtítulos abajo y quietos, en grupos de 1 a 3 palabras (o dispersos, palabra por palabra, si la guía lo pide).
- Palabras clave en grande con un solo resaltador (caja blanca, texto negro; o las tres voces de antes con
  «claves_estilo»: «voces»); título con brillo; llamado a la acción en caja roja, abajo. Cada texto lleva su
  fuente (carpeta «fuentes») y se mide con las medidas de esa fuente.
- Efectos de sonido del kit (sonidos/kit, medidas de KIT.md), con un clic en cada cambio de plano; música
  (opcional) y volumen de la voz. Si palabras.json trae recorte o velocidad (única o por clip) de la pista
  principal, los copia.
- Flashes al entrar y al salir del B-roll y en los cambios de toma que quedan a la vista.
- Opcionales: trazos rojos dibujados a mano («trazos»), color («color»), textos del borrador que se quitan
  («quitar_textos») y «movimiento»: «mucho» (zoom con clic en cada clip a la vista y planos que se mueven).
- «estilo»: «calmo»: planos de 2 a 3,5 s fundidos entre sí que cubren todo lo que no es quien habla,
  subtítulos en serif, a lo sumo dos palabras grandes, solo sonidos suaves y música 14 dB bajo la voz.

No toca los cortes de la pista principal. Solo usa la biblioteca estándar, más ffmpeg y ffprobe.
"""
import argparse
import json
import math
import random
import re
import struct
import subprocess
import sys
import unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KIT = AQUI / "sonidos" / "kit"
FUENTES = AQUI / "fuentes"

# =====================================================================================================
# Constantes. Todo lo que se puede querer afinar está acá.
# =====================================================================================================
ANCHO, ALTO = 1080, 1920          # lienzo
FPS = 30

# --- Zona segura para los textos (fracciones del lienzo). Arriba y abajo tapa la interfaz de la app;
#     a la derecha van sus botones.
MARGEN_ARRIBA, MARGEN_ABAJO, MARGEN_IZQ, MARGEN_DER = 0.12, 0.18, 0.06, 0.13
# --- Dónde está la cara de quien habla en el video principal (fracciones desde arriba a la izquierda).
#     Se puede cambiar por video con la clave «cara» de la guía.
ZONA_CARA = {"x0": 0.31, "x1": 0.71, "y0": 0.245, "y1": 0.41}

# --- Medida de los textos. No se puede preguntar a CapCut: se estima.
#     El cuadratín mide PX_POR_TAMANO píxeles por cada punto de «tamano» (medido en una copia abierta en
#     CapCut 10: «Hola» a tamaño 10 ocupa 126 px de ancho y 43 px de alto de mayúscula en 1080×1920).
#     El ancho de cada letra se lee del archivo de la fuente (tablas hmtx y cmap, TTF u OTF). La tabla de
#     abajo es la de la fuente del sistema de CapCut (Metropolis Medium), para los textos sin fuente propia.
PX_POR_TAMANO = 6.1
ALTO_LINEA = 1.25                 # alto de una línea, en cuadratines
HOLGURA = 1.06                    # margen sobre el ancho estimado
ANCHO_NEGRITA = 1.05
ANCHO_EMOJI = 1.3
ANCHO_DEFECTO = 0.62
CAJA_ANCHO, CAJA_ALTO = 0.55, 0.35  # lo que agrega la caja de fondo, en cuadratines
_GRUPOS_DE_ANCHO = {
    0.25: "ijlíIÍ'", 0.27: ".,;:", 0.29: " !¡", 0.37: "ft1-()", 0.40: "r", 0.45: '"', 0.51: "s?¿z",
    0.55: "ckxJL", 0.58: "aáv", 0.60: "eéhnñuúüy2357+", 0.63: "oó469EÉFTS8$", 0.65: "bdgpqPZR",
    0.69: "BCKYX0", 0.75: "AÁDGHUÚV", 0.78: "NÑ", 0.81: "OÓQ%", 0.86: "wM", 0.91: "m", 1.08: "W",
}
ANCHOS = {letra: ancho for ancho, letras in _GRUPOS_DE_ANCHO.items() for letra in letras}

# --- Paleta navideña
ROJO, VERDE, BLANCO, NEGRO, ORO = "#D7263D", "#1E7F4F", "#FFFFFF", "#111111", "#F2B632"

# --- Fuentes por defecto (carpeta «fuentes», todas con licencia OFL). La guía las cambia con «fuentes».
FUENTE_SUBTITULOS = FUENTES / "ApfelGrotezk-Fett.otf"
FUENTE_TITULO = FUENTES / "Mattone-Black.ttf"
FUENTE_CTA = FUENTES / "ApfelGrotezk-Satt.otf"
FUENTES_CLAVES = (FUENTES / "Mattone-Black.ttf", FUENTES / "Anton-Regular.ttf",
                  FUENTES / "MaziusDisplay-ExtraItalicBold.otf")     # voces A, B y C

# --- Subtítulos abajo y quietos (modo por defecto, «subtitulos»: «abajo»)
SUB_MODOS = ("abajo", "dispersos")
SUB_ABAJO_PALABRAS = 3            # palabras por grupo, como máximo
SUB_ABAJO_TAMANO = 12.0           # parte de acá y baja solo si el grupo más ancho no entra
SUB_ABAJO_ANCHO = 0.80            # lo más que ocupa el grupo más ancho, como parte del ancho seguro
SUB_ABAJO_AIRE = 16               # px entre los subtítulos y el borde de abajo de la zona segura
SUB_ABAJO_ESTILO = {"color": BLANCO,
                    "contorno": {"color": "#000000", "ancho": 0.06},
                    "sombra": {"color": "#000000", "alfa": 0.8, "distancia": 4, "angulo": -45, "difuminado": 0.35}}

# --- Subtítulos dispersos, palabra por palabra («subtitulos»: «dispersos»)
SUB_TAMANO = 10.0
SUB_TAMANO_AVISO = 9.0            # bajo este tamaño, el informe avisa que un bloque se achicó
SUB_TAMANO_MINIMO = 6.0
SUB_ESTILO = {"color": BLANCO,
              "contorno": {"color": "#000000", "ancho": 0.06},
              "sombra": {"color": "#000000", "alfa": 0.7, "distancia": 3, "angulo": -45, "difuminado": 0.4}}
SUB_MAX_PALABRAS = 7              # palabras por bloque
SUB_MAX_LINEAS = 3
SUB_PAUSA = 0.35                  # una pausa más larga corta el bloque
SUB_COLA = 0.6                    # lo que queda un bloque en pantalla si después hay silencio
SUB_MINIMO_EN_PANTALLA = 0.4      # lo que se ve como mínimo la última palabra, aunque ya haya empezado otro bloque
SUB_ANCHOS_DE_LINEA = (500, 680)  # px; se prueba el angosto y después el ancho (y al final, toda la zona segura)
SUB_HUECO = 0.5                   # separación entre palabras, en cuadratines
SUB_HUECO_EXTRA = 0.25            # separación extra al azar
SUB_INTERLINEA = 1.55             # distancia entre líneas, en cuadratines
SUB_SANGRIA = 0.9                 # corrimiento al azar del inicio de cada línea
SUB_BAILE = 0.12                  # corrimiento vertical al azar de cada palabra
SUB_ENTRADAS = ("Aparición progresiva", "Deslizamiento hacia arriba", "Acercamiento", "Aparición hacia abajo",
                "Deslizar hacia la derecha")
SUB_ENTRADA_DURACION = 0.12
# Centros donde puede caer un bloque (fracción del ancho, fracción del alto desde arriba). Se recorren en
# orden; se saltan los que pisan la cara (si se ve el video principal) u otro texto.
SUB_ANCLAS = ((0.36, 0.60), (0.55, 0.30), (0.40, 0.74), (0.56, 0.52), (0.34, 0.20), (0.52, 0.68), (0.38, 0.45),
              (0.54, 0.77), (0.42, 0.36))

# --- Palabras clave en grande: tres voces tipográficas que se turnan. Siempre derechas, sin brillo y,
#     salvo que la guía pida otra cosa con «entrada_claves», sin animación de entrada.
CLAVE_MINIMO = 1.1                # segundos mínimos en pantalla
CLAVE_AVISO_CORTA = 0.6           # si la siguiente la corta antes de esto, se avisa
CLAVE_COLA = 0.45                 # lo que queda después de dicha
CLAVE_AIRE = 24                   # px libres alrededor, para que no la pise un subtítulo
CLAVE_ANCHO = (0.70, 0.78, 0.85)  # mínimo, buscado y máximo, como parte del ancho seguro
CLAVE_ALTO_MAXIMO = 0.20          # del alto del lienzo; una palabra corta no crece más que esto
CLAVE_FRANJA = (0.50, 0.45, 0.55)  # alturas (fracción desde arriba) donde cae durante el B-roll; se turnan
CLAVE_FUERA_DE_FRANJA = (0.62, 0.38, 0.68, 0.32)   # solo si la franja central está ocupada
CLAVE_BAJO_LA_CARA = 0.025        # aire entre la cara y la palabra, cuando se ve el video principal
CLAVE_ORDEN = ("A", "B", "C")     # la voz elegante (C) sale una de cada tres
CLAVE_CAJAS = ((ROJO, BLANCO), (VERDE, BLANCO), (ORO, NEGRO))   # voz B: color de la caja y del texto
CLAVE_VOCES = {
    "A": {"nombre": "sans pesada", "mayusculas": True,
          "estilo": {"color": BLANCO, "contorno": {"color": "#000000", "ancho": 0.12},
                     "sombra": {"color": "#000000", "alfa": 0.8, "distancia": 6, "angulo": -45, "difuminado": 0.3}}},
    "B": {"nombre": "condensada en caja", "mayusculas": True,
          "estilo": {"caja": {"color": ROJO, "alfa": 1.0, "radio": 0.18}}},
    "C": {"nombre": "serif cursiva", "mayusculas": False,
          "estilo": {"color": BLANCO,
                     "sombra": {"color": "#000000", "alfa": 0.9, "distancia": 8, "angulo": -45, "difuminado": 0.25}}},
    # Resaltador: el estilo único de las palabras grandes por defecto desde el 2026-12-04 («en los textos grandes
    # puedes ocupar solo ese resaltador»). Texto negro en mayúsculas sobre caja blanca llena; la guía cambia la
    # fuente y los dos colores con «resaltador».
    "R": {"nombre": "resaltador", "mayusculas": True,
          "estilo": {"color": "#000000", "caja": {"color": BLANCO, "alfa": 1.0, "radio": 0.08}}},
    # Modo calmo: serif cursiva blanca con sombra suave, sin caja.
    "M": {"nombre": "serif calma", "mayusculas": False,
          "estilo": {"color": BLANCO,
                     "sombra": {"color": "#000000", "alfa": 0.55, "distancia": 4, "angulo": -45, "difuminado": 0.6}}},
}
CLAVES_ESTILOS = ("resaltador", "voces")   # «claves_estilo» de la guía; el primero es el valor por defecto
FUENTE_RESALTADOR = FUENTES / "Anton-Regular.ttf"
ENTRADAS = ("Aparición progresiva", "Acercamiento", "Aparición hacia abajo", "Deslizamiento hacia arriba",
            "Deslizar hacia la derecha", "fundido", "fade", "zoom")
SIN_ENTRADA = ("ninguna", "no", "", None, False)

# --- Título y llamado a la acción
TITULO_TAMANO, TITULO_TAMANO_MINIMO, TITULO_TAMANO_AVISO = 16.0, 7.0, 9.0
TITULO_ALTO_MAXIMO = 0.24         # del alto del lienzo, cuando no hay cara que cuidar
# Sin animación de entrada: así el título ya está entero en el primer cuadro.
TITULO_ESTILO = {"color": BLANCO, "contorno": {"color": "#141414", "ancho": 0.08}}
TITULO_RESALTE = ORO
CTA_TAMANO, CTA_TAMANO_MINIMO = 14.0, 9.0
CTA_AIRE = 12                     # px entre la caja del llamado a la acción y la franja de los subtítulos
CTA_ESTILO = {"color": BLANCO, "caja": {"color": ROJO, "alfa": 1.0, "radio": 0.3}, "entrada": "Acercamiento"}

# --- B-roll
OBJETIVO_BROLL = 0.70
PLANO_MIN, PLANO_IDEAL, PLANO_MAX = 1.0, 1.3, 43 / FPS   # segundos; PLANO_MAX (1,43) queda bajo los 1,5 s del brief
AJUSTE_A_PALABRA = 0.2            # un corte se mueve al inicio de una palabra si cae a esta distancia
RESPIRO_MIN, RESPIRO_MAX = 1.0, 1.5  # vueltas al video principal cuando sobra B-roll para el objetivo
USOS_POR_PLANO = 2
# 2026-12-04, user: «en los brolls … repites los mismos un montón. no pones variedad». With the guide key
# «usos_por_archivo», a source file appears at most that many times per video while other files remain, and each
# earlier use lowers its score. Without the key, nothing changes.
CASTIGO_ARCHIVO_USADO = 6
EMPUJE = (1.0, 1.07)              # escala al empezar y al terminar cada plano
FUENTE_MINIMA = 0.5               # un plano del banco con menos material que esto no sirve

# --- Sonido (medidas de sonidos/KIT.md, columna «voz a −16 LUFS»): pico en segundos, volumen, duración
SONIDOS = {
    "gancho-clic": (0.02, 0.43, 0.19), "gancho-riser": (4.76, 0.35, 4.88), "gancho-whoosh": (0.42, 0.25, 0.98),
    "entrada-broll-1": (0.08, 0.25, 0.45), "entrada-broll-2": (0.03, 0.31, 0.18),
    "entrada-broll-3": (0.13, 0.27, 0.40), "transicion-1": (0.12, 0.29, 0.94),
    "producto-obturador-1": (0.06, 0.55, 0.15), "producto-obturador-2": (0.08, 0.14, 0.70),
    "palabra-grande-1": (0.04, 0.17, 0.25), "palabra-grande-2": (0.02, 0.27, 0.13),
    "cta-clic": (0.21, 0.42, 0.30), "navidad-campana": (0.85, 0.36, 1.38), "campana-ding": (0.08, 0.22, 1.50),
    "texto-tic": (0.04, 0.21, 0.11), "trazo-clic-multiple": (0.31, 0.49, 0.40),
    "navidad-campana-golpe": (0.11, 0.29, 1.60),
}
SOPLIDOS_DE_ENTRADA = ("transicion-1", "entrada-broll-1", "entrada-broll-3")   # empieza un tramo de B-roll
SOPLIDOS_DE_CAMBIO = ("entrada-broll-2", "entrada-broll-3", "entrada-broll-1")  # cambio de plano dentro del tramo
OBTURADORES = ("producto-obturador-1", "producto-obturador-2")
POPS = ("palabra-grande-1", "palabra-grande-2")
SFX_SEPARACION = 0.34             # entre dos golpes pedidos; ya ajustados al cuadro quedan a más de 0,30 s
SFX_MAX_POR_10S = 6               # tope de soplidos, obturadores, pops y campanas
CLICS_MODOS = ("muchos", "normal", "no")
CLICS = ("texto-tic", "gancho-clic", "cta-clic")    # los clics cortos de «clics»: «muchos», turnándose
SFX_MAX_CON_CLICS = 12            # tope cada 10 s contando los clics de «muchos»
POP_LIBRE = 0.30                  # nada suena encima de los primeros 0,3 s de un pop
POP_LEJOS_DE_SOPLIDO = 0.40
CAMPANA_DEL_TITULO = 0.10         # segundo donde empieza el cascabel del título
DING_DEL_CTA = 0.40               # segundos después del clic

# --- Música y voz
MUSICA_VOLUMEN, MUSICA_FUNDIDO_ENTRADA, MUSICA_FUNDIDO_SALIDA = 0.15, 0.4, 1.5
VOZ_OBJETIVO_LUFS, VOZ_TOPE = -16.0, 8.0
VOZ_CLIP_CORTO = 3.0              # bajo esto, la medida de un clip suelto no es fiable

# --- Zooms a la cara
ZOOM_ESCALA = 1.12

# --- Flashes
FLASH_SEPARACION = 3.0            # en «auto», a lo sumo un flash cada tantos segundos
FLASH_CERCA_DE_CORTE = 2 / FPS    # a esta distancia de un corte a la vista, el flash va como transición
FLASH_DURACION, FLASH_OPACIDAD = 0.2, 0.9   # de la tarjeta blanca
FLASH_ADVERTENCIA = ("el flash como tarjeta blanca no salió de un proyecto hecho en CapCut: es lo primero que hay "
                     "que mirar")

# --- Movimiento («movimiento»: «mucho», pedido del 2026-12-04: «muchos click zooms y movimientos»)
MOVIMIENTOS = ("normal", "mucho")
ZOOM_MUCHO_ESCALAS = (1.12, 1.15, 1.18)   # zooms hacia adentro, turnándose
ZOOM_MUCHO_AFUERA = 1.15                  # el zoom hacia afuera va de esto a 1,00
ZOOM_MUCHO_MINIMO = 1.0                   # segundos mínimos de un clip para llevar zoom
BROLL_MOVIMIENTOS = (("acercar", 1.0, 1.08), ("alejar", 1.08, 1.0))   # se turnan; nunca el mismo dos veces seguidas

# --- Trazos rojos dibujados a mano, como en los reels de referencia (capas de video con transparencia de «overlays»)
OVERLAYS = AQUI / "overlays"
TRAZOS = {"circulo": "circulo-rojo.mov", "subrayado": "subrayado-rojo.mov"}
TRAZO_MAXIMO, TRAZO_SEPARACION, TRAZO_DURACION = 3, 5.0, 1.6
TRAZO_SONIDO = "trazo-clic-multiple"
TRAZO_AUTO = re.compile(r"logo|detalle", re.IGNORECASE)   # planos del banco que piden un círculo en «auto»

# --- Color (bloque «color» del plan). «normal» es el ajuste medido del usuario a media intensidad
#     (estilo medido de los proyectos de la marca, «Color»); «calido» es más suave y más cálido.
COLOR_LOOKS = {
    "normal": {"contrast": 0.175, "saturation": 0.13, "highlight": -0.08, "shadow": 0.04, "white": 0.03,
               "black": -0.04, "sharpen": 0.025, "light_sensation": 0.085},
    "calido": {"contrast": 0.08, "saturation": 0.06, "temperature": 0.12, "fade": 0.06, "highlight": -0.1,
               "shadow": 0.06, "light_sensation": 0.06},
    # 2026-12-04, user: «mejorar un poquito más los colores y hacerlos más vivos o más fríos según el contexto».
    # «vivo»: product on a white studio wall, more colour and punch. «frio»: dark rooms, factory, night, film.
    "vivo": {"contrast": 0.22, "saturation": 0.24, "highlight": -0.1, "shadow": 0.06, "white": 0.05,
             "black": -0.06, "sharpen": 0.04, "light_sensation": 0.1},
    "frio": {"contrast": 0.2, "saturation": 0.12, "temperature": -0.12, "highlight": -0.08, "shadow": 0.03,
             "black": -0.06, "sharpen": 0.03, "light_sensation": 0.06},
}
COLOR_PISTAS = ["principal", "broll"]

# --- Modo calmo («estilo»: «calmo»): video personal y armonioso, con un tema de piano u órgano debajo.
ESTILOS = ("normal", "calmo")
CALMO_PLANO_MIN, CALMO_PLANO_IDEAL, CALMO_PLANO_MAX = 2.0, 2.8, 3.5   # largo de cada plano, con su fundido
CALMO_FUNDIDO = 0.4               # cada plano se monta 0,4 s sobre el anterior, con fundido
CALMO_EMPUJE = (1.0, 1.06)        # acercamiento lento sobre «cubrir»
CALMO_CORTE_CERCA = 0.6           # el medio del fundido se corre a una palabra si cae a esta distancia
CALMO_SUB_PALABRAS, CALMO_SUB_TAMANO = 4, 9.0
CALMO_SUB_ESTILO = {"color": BLANCO,
                    "sombra": {"color": "#000000", "alfa": 0.5, "distancia": 3, "angulo": -45, "difuminado": 0.6}}
CALMO_SUB_ENTRADA = {"nombre": "Aparición progresiva", "duracion": 0.3}
FUENTE_CALMO_SUB = FUENTES / "InstrumentSerif-Italic.ttf"
FUENTE_CALMO_CLAVES = FUENTES / "MaziusDisplay-ExtraItalicBold.otf"
CALMO_CLAVES_MAXIMO = 2
CALMO_SOPLIDO = "entrada-broll-1"         # es «Whoosh Wind» de MyInstants (ver sonidos/KIT.md)
CALMO_SOPLIDO_SEPARACION = 8.0
CALMO_CAMPANAS = ("navidad-campana-golpe", "campana-ding")
CALMO_CAMPANA_VOLUMEN = 0.5               # parte del volumen del kit: la campana del final va bajita
CALMO_MUSICA_BAJO_LA_VOZ = 14.0           # dB
CALMO_MUSICA_FUNDIDOS = (2.0, 3.0)
CALMO_MUSICA_TOPE = 1.0
CALMO_NO_APLICA = {1, 2, 3, 4, 6, 7, 9}   # puntos de la lista de control (desde 0) que no van en modo calmo

CLAVES_GUIA = {
    "guia": {"nota", "titulo", "gancho_hasta", "claves", "principal", "broll", "carpeta_broll", "temas",
             "objetivo_broll", "cta", "musica", "voz", "zooms_cara", "flashes", "cara", "semilla",
             "fuentes", "entrada_claves", "subtitulos", "clics", "estilo", "claves_estilo", "resaltador",
             "trazos", "color", "quitar_textos", "campana_final", "movimiento", "usos_por_archivo"},
    "fuentes": {"subtitulos", "titulo", "cta", "claves", "nota"},
    "titulo": {"texto", "hasta", "efecto", "resaltar", "nota"},
    "clave": {"palabra", "en", "palabras", "texto", "nota"},
    "ventana": {"desde", "hasta", "nota"},
    "plano": {"archivo", "desde", "hasta", "tema", "cuando", "sonido", "etiquetas", "nota"},
    "resaltador": {"fuente", "color_texto", "color_caja", "nota"},
    "trazo": {"en", "tipo", "x", "y", "escala", "nota"},
    "tema": {"desde", "hasta", "tema", "nota"},
    "cta": {"texto", "desde", "hasta", "campana", "nota"},
    "musica": {"archivo", "desde_fuente", "volumen", "fundido_entrada", "fundido_salida", "nota"},
    "voz": {"objetivo_lufs", "tope", "nota"},
    "zoom": {"en", "escala", "nota"},
    "cara": {"x0", "x1", "y0", "y1", "nota"},
}
SONIDOS_DE_PLANO = ("producto", "entrada", "ninguno")
CHECKLIST = (
    "Dura un minuto o menos",
    "Empieza con un título grande y llamativo, con color y brillo, y un emoji navideño si corresponde",
    "Sonido del inicio: clic en el segundo 0, subida durante el gancho, soplido al terminar el gancho",
    "Se entiende que es Navidad desde el primer segundo, sin recargar",
    "Ningún plano de B-roll dura más de 1,5 s y la imagen cambia todo el tiempo",
    "Hay B-roll de la ropa en uso",
    "Hay un sonido en cada B-roll, producto, texto o cambio de imagen, sin tapar la voz",
    "Hay acercamientos a las caras en las reacciones, las miradas a cámara y los momentos graciosos",
    "Todos los subtítulos están sincronizados y las palabras clave se destacan",
    "El llamado a la acción está y lleva un clic",
    "La voz se entiende, con volumen parejo y sin ruido molesto",
    "El producto de la marca sigue siendo el protagonista",
)


class ErrorGuia(Exception):
    """Un problema de la guía o de las palabras que se le explica a la persona; no se escribe nada."""


# =====================================================================================================
# Utilidades
# =====================================================================================================
def cuadro(segundos):
    """El segundo ajustado al cuadro, como lo va a dejar capas_capcut.py."""
    return round(round(segundos * FPS) / FPS, 4)


def es(numero, decimales=2):
    """Número con coma decimal, para el informe."""
    return f"{numero:.{decimales}f}".replace(".", ",")


def limpia(palabra):
    return re.sub(r"[^\w]", "", str(palabra).lower())


def revisar(objeto, tipo, donde, requeridas=()):
    if not isinstance(objeto, dict):
        raise ErrorGuia(f"{donde}: tiene que ser un objeto con claves.")
    sobran = sorted(set(objeto) - CLAVES_GUIA[tipo])
    if sobran:
        raise ErrorGuia(f"{donde}: no se conoce la clave «{sobran[0]}». Valen: {', '.join(sorted(CLAVES_GUIA[tipo]))}.")
    for clave in requeridas:
        if clave not in objeto:
            raise ErrorGuia(f"{donde}: falta «{clave}».")
    return objeto


def unir(intervalos):
    salida = []
    for a, b in sorted(intervalos):
        if b <= a:
            continue
        if salida and a <= salida[-1][1] + 1e-6:
            salida[-1][1] = max(salida[-1][1], b)
        else:
            salida.append([a, b])
    return [tuple(par) for par in salida]


def complemento(intervalos, total):
    libres, cursor = [], 0.0
    for a, b in unir(intervalos):
        if a > cursor + 1e-6:
            libres.append((cursor, a))
        cursor = max(cursor, b)
    if total > cursor + 1e-6:
        libres.append((cursor, total))
    return libres


def se_cruzan(intervalos, a, b):
    return any(x < b - 1e-6 and a < y - 1e-6 for x, y in intervalos)


def sondear(ruta):
    """Duración, tamaño y orientación de un medio, con ffprobe."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,width,height:stream_side_data=rotation",
                        "-of", "json", str(ruta)], capture_output=True, text=True)
    try:
        datos = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        datos = {}
    video = next((s for s in datos.get("streams", []) if s.get("codec_type") == "video"), {})
    giro = next((abs(int(float(l["rotation"]))) for l in video.get("side_data_list", []) if "rotation" in l), 0)
    ancho, alto = video.get("width") or 0, video.get("height") or 0
    if giro in (90, 270):
        ancho, alto = alto, ancho
    return {"duracion": float(datos.get("format", {}).get("duration") or 0), "ancho": ancho, "alto": alto}


# =====================================================================================================
# Medida y lugar de los textos
# =====================================================================================================
_FUENTES_LEIDAS = {}


def _leer_sfnt(datos):
    """Avance de cada carácter, en cuadratines, de una fuente TTF u OTF (las dos traen head, hhea, hmtx y cmap)."""
    if datos[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        raise ValueError("no es una fuente TTF ni OTF")
    tablas = {}
    for i in range(struct.unpack(">H", datos[4:6])[0]):
        etiqueta, _, inicio, largo = struct.unpack(">4sIII", datos[12 + 16 * i:28 + 16 * i])
        tablas[etiqueta.decode("latin1")] = (inicio, largo)
    cuadratin = struct.unpack(">H", datos[tablas["head"][0] + 18:tablas["head"][0] + 20])[0]
    hhea = tablas["hhea"][0]
    sube, baja, interlinea = struct.unpack(">hhh", datos[hhea + 4:hhea + 10])
    cantidad = struct.unpack(">H", datos[hhea + 34:hhea + 36])[0]
    hmtx = tablas["hmtx"][0]
    avances = [struct.unpack(">H", datos[hmtx + 4 * i:hmtx + 4 * i + 2])[0] for i in range(cantidad)]
    cmap, glifos = tablas["cmap"][0], {}
    subtablas = []
    for i in range(struct.unpack(">H", datos[cmap + 2:cmap + 4])[0]):
        _, _, desplazamiento = struct.unpack(">HHI", datos[cmap + 4 + 8 * i:cmap + 12 + 8 * i])
        subtablas.append((struct.unpack(">H", datos[cmap + desplazamiento:cmap + desplazamiento + 2])[0],
                          cmap + desplazamiento))
    for formato, o in sorted(set(subtablas)):       # el formato 12, si está, pisa al 4
        if formato == 4:
            doble = struct.unpack(">H", datos[o + 6:o + 8])[0]
            tramos = doble // 2
            finales = struct.unpack(f">{tramos}H", datos[o + 14:o + 14 + doble])
            inicios = struct.unpack(f">{tramos}H", datos[o + 16 + doble:o + 16 + 2 * doble])
            deltas = struct.unpack(f">{tramos}h", datos[o + 16 + 2 * doble:o + 16 + 3 * doble])
            base = o + 16 + 3 * doble
            rangos = struct.unpack(f">{tramos}H", datos[base:base + doble])
            for k in range(tramos):
                for codigo in range(inicios[k], finales[k] + 1):
                    if codigo == 0xFFFF:
                        continue
                    if rangos[k] == 0:
                        glifo = (codigo + deltas[k]) & 0xFFFF
                    else:
                        lugar = base + 2 * k + rangos[k] + 2 * (codigo - inicios[k])
                        glifo = struct.unpack(">H", datos[lugar:lugar + 2])[0]
                        glifo = (glifo + deltas[k]) & 0xFFFF if glifo else 0
                    if glifo:
                        glifos[codigo] = glifo
        elif formato == 12:
            for g in range(struct.unpack(">I", datos[o + 12:o + 16])[0]):
                primero, ultimo, glifo = struct.unpack(">III", datos[o + 16 + 12 * g:o + 28 + 12 * g])
                for codigo in range(primero, min(ultimo, primero + 70000) + 1):
                    glifos[codigo] = glifo + codigo - primero
    if not glifos or not avances:
        raise ValueError("la fuente no trae anchos legibles")
    anchos = {chr(codigo): avances[min(glifo, cantidad - 1)] / cuadratin for codigo, glifo in glifos.items()}
    return {"anchos": anchos, "linea": (sube - baja + interlinea) / cuadratin}


def leer_fuente(ruta):
    """Las medidas de un archivo de fuente, o None si no se puede leer (entonces vale la tabla de CapCut)."""
    if not ruta:
        return None
    ruta = str(ruta)
    if ruta not in _FUENTES_LEIDAS:
        try:
            _FUENTES_LEIDAS[ruta] = _leer_sfnt(Path(ruta).read_bytes())
        except (OSError, struct.error, KeyError, IndexError, ValueError):
            _FUENTES_LEIDAS[ruta] = None
    return _FUENTES_LEIDAS[ruta]


def ancho_en_cuadratines(texto, fuente=None):
    medidas = leer_fuente(fuente)
    anchos = medidas["anchos"] if medidas else ANCHOS
    total = 0.0
    for letra in texto:
        if letra in anchos:
            total += anchos[letra]
            continue
        codigo = ord(letra)
        if codigo in (0xFE0F, 0x200D) or unicodedata.category(letra) in ("Mn", "Cf"):
            continue
        if 0x1F1E6 <= codigo <= 0x1F1FF:      # las banderas son dos de estos
            total += ANCHO_EMOJI / 2
        elif codigo >= 0x2190:                # emojis y símbolos: los dibuja la fuente de emojis del sistema
            total += ANCHO_EMOJI
        else:
            total += anchos.get(unicodedata.normalize("NFD", letra)[0], ANCHO_DEFECTO)
    return total


def alto_de_linea(fuente=None):
    medidas = leer_fuente(fuente)
    return min(1.6, max(1.0, medidas["linea"])) if medidas else ALTO_LINEA


def medida(texto, tamano, negrita=False, caja=False, rotacion=0.0, fuente=None):
    """Ancho y alto estimados, en píxeles, de un texto ya girado, con las medidas de su fuente."""
    cuadratin = tamano * PX_POR_TAMANO
    lineas = texto.split("\n")
    ancho = (max(ancho_en_cuadratines(l, fuente) for l in lineas) * cuadratin * HOLGURA
             * (ANCHO_NEGRITA if negrita else 1))
    alto = len(lineas) * alto_de_linea(fuente) * cuadratin
    if caja:
        ancho, alto = ancho + CAJA_ANCHO * cuadratin, alto + CAJA_ALTO * cuadratin
    if rotacion:
        angulo = math.radians(abs(rotacion))
        ancho, alto = (ancho * math.cos(angulo) + alto * math.sin(angulo),
                       ancho * math.sin(angulo) + alto * math.cos(angulo))
    return ancho, alto


def zona_segura():
    return (ANCHO * MARGEN_IZQ, ALTO * MARGEN_ARRIBA, ANCHO * (1 - MARGEN_DER), ALTO * (1 - MARGEN_ABAJO))


def rect_centrado(cx, cy, ancho, alto):
    return (cx - ancho / 2, cy - alto / 2, cx + ancho / 2, cy + alto / 2)


def se_pisan(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def meter_en(rect, zona):
    """Corre el rectángulo lo justo para que quede dentro de la zona. None si es más grande que ella."""
    if rect[2] - rect[0] > zona[2] - zona[0] or rect[3] - rect[1] > zona[3] - zona[1]:
        return None
    dx = max(zona[0] - rect[0], 0) + min(zona[2] - rect[2], 0)
    dy = max(zona[1] - rect[1], 0) + min(zona[3] - rect[3], 0)
    return (rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy)


def a_capcut(cx, cy):
    """Píxeles (origen arriba a la izquierda) -> coordenadas de CapCut (−1 a 1, «y» hacia arriba)."""
    return round((cx - ANCHO / 2) / (ANCHO / 2), 4), round((ALTO / 2 - cy) / (ALTO / 2), 4)


def rect_de_texto(texto):
    """El rectángulo estimado, en píxeles, de un elemento de `textos` del plan."""
    ancho, alto = medida(texto["texto"], texto.get("tamano", 15) * texto.get("escala", 1.0),
                         bool(texto.get("negrita")), bool(texto.get("caja")), texto.get("rotacion", 0),
                         texto.get("fuente"))
    return rect_centrado(ANCHO / 2 + texto.get("x", 0) * ANCHO / 2, ALTO / 2 - texto.get("y", 0) * ALTO / 2,
                         ancho, alto)


class Lienzo:
    """Lleva la cuenta de qué zona de la pantalla está ocupada y cuándo."""

    def __init__(self, cara, principal_visible):
        self.segura = zona_segura()
        self.cara = (ANCHO * cara["x0"], ALTO * cara["y0"], ANCHO * cara["x1"], ALTO * cara["y1"])
        self.principal_visible = principal_visible   # intervalos donde se ve el video principal
        self.ocupado = []                            # (desde, hasta, rect)

    def se_ve_la_cara(self, desde, hasta):
        return se_cruzan(self.principal_visible, desde, hasta)

    def libre(self, rect, desde, hasta, aire=0):
        if self.se_ve_la_cara(desde, hasta) and se_pisan(rect, self.cara):
            return False
        inflado = (rect[0] - aire, rect[1] - aire, rect[2] + aire, rect[3] + aire)
        return not any(a < hasta - 1e-6 and desde < b - 1e-6 and se_pisan(inflado, otro)
                       for a, b, otro in self.ocupado)

    def ocupar(self, rect, desde, hasta):
        self.ocupado.append((desde, hasta, rect))

    def buscar(self, anclas, primera, ancho, alto, desde, hasta, aire=0, evitar=None):
        """El primer ancla, empezando por `primera`, donde cabe un rectángulo de ese tamaño."""
        for paso in range(len(anclas)):
            indice = (primera + paso) % len(anclas)
            if indice == evitar and len(anclas) > 1:
                continue
            fx, fy = anclas[indice]
            rect = meter_en(rect_centrado(ANCHO * fx, ALTO * fy, ancho, alto), self.segura)
            if rect and self.libre(rect, desde, hasta, aire):
                return indice, rect
        return None, None


# =====================================================================================================
# B-roll
# =====================================================================================================
def ventanas_principales(guia, total):
    ventanas = []
    for i, v in enumerate(guia.get("principal") or []):
        revisar(v, "ventana", f"principal[{i}]", ("desde", "hasta"))
        ventanas.append((cuadro(max(0.0, v["desde"])), cuadro(min(total, v["hasta"]))))
    return unir(ventanas)


def inicio_de_palabra_cerca(inicios, momento, margen=AJUSTE_A_PALABRA):
    cerca = [t for t in inicios if abs(t - momento) <= margen]
    return min(cerca, key=lambda t: abs(t - momento)) if cerca else None


def cantidad_de_planos(largo):
    """Cuántos planos de PLANO_MIN a PLANO_MAX llenan justo ese largo; 0 si no hay forma (p. ej. 1,8 s)."""
    cuadros, corto, largo_maximo = round(largo * FPS), round(PLANO_MIN * FPS), round(PLANO_MAX * FPS)
    minimo, maximo = -(-cuadros // largo_maximo), cuadros // corto      # en cuadros enteros, sin redondeos
    if maximo < 1 or minimo > maximo:
        return 0
    return min(maximo, max(minimo, round(largo / PLANO_IDEAL)))


def largo_util(largo):
    """Lo más que se puede llenar de un tramo con planos de medida: todo, o un poco menos si cae en un hueco."""
    if cantidad_de_planos(largo):
        return largo
    if round(largo * FPS) < round(PLANO_MIN * FPS):
        return 0.0
    # Cae entre n planos largos y n + 1 planos cortos: se llenan n planos largos.
    return (round(largo * FPS) // round(PLANO_MAX * FPS)) * round(PLANO_MAX * FPS) / FPS


def partir_con_respiro(tramo, respiro, inicios):
    """Abre en el tramo una vuelta al video principal de ~`respiro` s, dejando dos tramos que se llenan justo."""
    a, b = tramo
    cuadros, mitad_de_palabra = round((b - a) * FPS), {round(t * FPS) for t in inicios}
    for extra in range(5):                                       # si no calza, el respiro crece de a un cuadro
        de_respiro = round(respiro * FPS) + extra
        libres = cuadros - de_respiro
        opciones = [k for k in range(round(PLANO_MIN * FPS), libres - round(PLANO_MIN * FPS) + 1)
                    if cantidad_de_planos(k / FPS) and cantidad_de_planos((libres - k) / FPS)]
        if opciones:        # cerca del medio; mejor si el respiro empieza con una palabra
            k = min(opciones, key=lambda k: abs(k - libres / 2)
                    - (AJUSTE_A_PALABRA * FPS + 0.5 if round(a * FPS) + k in mitad_de_palabra else 0))
            return [[a, cuadro(a + k / FPS)], [cuadro(a + (k + de_respiro) / FPS), b]]
    return None


def repartir_territorio(ventanas, total, objetivo, inicios):
    """Los tramos que van a llevar B-roll, todos de un largo que se llena con planos de 1,0 a 1,43 s.

    Si sobran para el objetivo, devuelve respiros al video principal en el medio de los tramos más largos.
    """
    def a_medida(tramos):       # recorta el final de los que caen en un hueco y saca los de menos de un plano
        salida = []
        for a, b in tramos:
            util = largo_util(b - a)
            if util >= PLANO_MIN - 1e-6:
                salida.append([cuadro(a), cuadro(a + util)])
        return salida

    tramos = a_medida(complemento(ventanas, total))
    for _ in range(200):
        exceso = sum(b - a for a, b in tramos) - objetivo * total
        if exceso < RESPIRO_MIN or not tramos:
            break
        tramo = max(tramos, key=lambda t: t[1] - t[0])
        largo = tramo[1] - tramo[0]
        partido = partir_con_respiro(tramo, min(RESPIRO_MAX, exceso), inicios)
        if partido:
            tramos.remove(tramo)
            tramos += partido
        else:                   # ningún tramo da para partirlo: se acorta el más largo
            nuevo = largo_util(largo - min(exceso, largo - PLANO_MIN))
            if largo - nuevo < 0.2:
                break
            tramo[1] = cuadro(tramo[0] + nuevo)
        tramos = a_medida(tramos)
    return sorted((a, b) for a, b in tramos)


def cortar_en_planos(tramo, inicios):
    """Parte un tramo en planos seguidos de PLANO_MIN a PLANO_MAX, con los cortes sobre inicios de palabra."""
    a, b = tramo
    largo = b - a
    cantidad = cantidad_de_planos(largo) or max(1, math.ceil(largo / PLANO_MAX - 1e-6))
    parejos = [a] + [cuadro(a + largo * k / cantidad) for k in range(1, cantidad)] + [b]
    cortes = [a]
    for k in range(1, cantidad):
        cerca = inicio_de_palabra_cerca(inicios, parejos[k])
        elegido = parejos[k]
        # El corte se corre a la palabra solo si el plano que cierra y el que abre siguen de medida.
        if cerca is not None and all(PLANO_MIN - 1e-6 <= x <= PLANO_MAX + 1e-6
                                     for x in (cuadro(cerca) - cortes[-1], parejos[k + 1] - cuadro(cerca))):
            elegido = cuadro(cerca)
        cortes.append(elegido)
    cortes.append(b)
    return list(zip(cortes, cortes[1:]))


def preparar_banco(guia, carpeta_guia, avisos, sonda=sondear):
    base = Path(guia["carpeta_broll"]).expanduser() if guia.get("carpeta_broll") else carpeta_guia
    if not base.is_absolute():
        base = carpeta_guia / base
    banco, medidos = [], {}
    for i, p in enumerate(guia.get("broll") or []):
        donde = f"broll[{i}]"
        revisar(p, "plano", donde, ("archivo",))
        sonido = p.get("sonido")
        if sonido is not None and sonido not in SONIDOS_DE_PLANO:
            raise ErrorGuia(f"{donde}: «sonido» puede ser {', '.join(SONIDOS_DE_PLANO)}.")
        cuando = p.get("cuando")
        if cuando is not None and not (isinstance(cuando, list) and len(cuando) == 2 and cuando[0] < cuando[1]):
            raise ErrorGuia(f"{donde}: «cuando» es un par [desde, hasta] de la línea de tiempo.")
        ruta = Path(p["archivo"]).expanduser()
        ruta = ruta if ruta.is_absolute() else base / ruta
        if not ruta.is_file():
            avisos.append(f"B-roll: no se encontró el archivo de {donde} ({ruta}). Ese plano no se usa.")
            continue
        if ruta not in medidos:
            medidos[ruta] = sonda(ruta)
            if medidos[ruta]["ancho"] > medidos[ruta]["alto"] > 0:
                avisos.append(f"B-roll: «{ruta.name}» es horizontal; a pantalla completa se ve solo su franja central.")
        duracion = medidos[ruta]["duracion"]
        desde = float(p.get("desde", 0.0))
        hasta = min(float(p.get("hasta", duracion)), duracion)
        if hasta - desde < FUENTE_MINIMA:
            avisos.append(f"B-roll: {donde} («{ruta.name}») tiene {es(max(hasta - desde, 0))} s de material desde "
                          f"{es(desde)} s; hace falta al menos {es(FUENTE_MINIMA, 1)} s. No se usa.")
            continue
        etiquetas = p.get("etiquetas") or []
        if not (isinstance(etiquetas, list) and all(isinstance(e, str) for e in etiquetas)):
            raise ErrorGuia(f"{donde}: «etiquetas» es una lista de palabras.")
        banco.append({"indice": i, "archivo": str(ruta), "desde": desde, "disponible": hasta - desde,
                      "tema": limpia(p["tema"]) if p.get("tema") else None, "cuando": cuando,
                      "sonido": sonido, "usos": 0,
                      "busqueda": " ".join([str(p.get("nota", "")), str(p.get("tema", ""))] + etiquetas)})
    return banco


def temas_del_momento(guia, palabras, desde, hasta):
    temas = {limpia(p["palabra"]) for p in palabras if p["desde"] < hasta + 0.3 and p["hasta"] > desde - 0.3}
    medio = (desde + hasta) / 2
    for i, t in enumerate(guia.get("temas") or []):
        revisar(t, "tema", f"temas[{i}]", ("desde", "hasta", "tema"))
        if t["desde"] <= medio < t["hasta"]:
            temas.add(limpia(t["tema"]))
    return temas


def planificar_broll(guia, palabras, total, carpeta_guia, avisos, sonda=sondear):
    """Los planos de B-roll (listos para `capas`) y las cifras para el informe."""
    objetivo = float(guia.get("objetivo_broll", OBJETIVO_BROLL))
    if not 0 <= objetivo <= 1:
        raise ErrorGuia("«objetivo_broll» va de 0 a 1 (0.70 es 70 %).")
    inicios = [cuadro(p["desde"]) for p in palabras]
    ventanas = ventanas_principales(guia, total)
    banco = preparar_banco(guia, carpeta_guia, avisos, sonda)
    territorio = sum(b - a for a, b in complemento(ventanas, total))
    tramos = repartir_territorio(ventanas, total, objetivo, inicios) if banco else []
    por_archivo = guia.get("usos_por_archivo")
    if por_archivo is not None and not (isinstance(por_archivo, int) and not isinstance(por_archivo, bool)
                                        and por_archivo >= 1):
        raise ErrorGuia("«usos_por_archivo» es un número entero desde 1.")
    usos_archivo = {}
    planos, falta, anterior = [], 0.0, None
    for tramo in tramos:
        for desde, hasta in cortar_en_planos(tramo, inicios):
            largo = hasta - desde
            candidatos = [p for p in banco if p["usos"] < USOS_POR_PLANO and p["disponible"] >= largo - 0.02]
            if por_archivo is not None:     # files under their cap first; over it only to avoid a gap
                variados = [p for p in candidatos if usos_archivo.get(p["archivo"], 0) < por_archivo]
                candidatos = variados or candidatos
            if not candidatos:
                falta += largo
                continue
            menos_usado = min(p["usos"] for p in candidatos)
            temas, medio = temas_del_momento(guia, palabras, desde, hasta), (desde + hasta) / 2

            def puntaje(p):
                puntos = 0
                if p["cuando"]:
                    puntos += 10 if p["cuando"][0] <= medio < p["cuando"][1] else -2
                if p["tema"] and p["tema"] in temas:
                    puntos += 5
                if anterior and p["archivo"] == anterior:
                    puntos -= 3
                if por_archivo is not None:
                    puntos -= CASTIGO_ARCHIVO_USADO * usos_archivo.get(p["archivo"], 0)
                return puntos

            elegido = max((p for p in candidatos if p["usos"] == menos_usado), key=lambda p: (puntaje(p), -p["indice"]))
            inicio_fuente = elegido["desde"]
            if elegido["usos"] and elegido["disponible"] >= largo + 0.4:   # la segunda vez, otro pedazo
                inicio_fuente = elegido["desde"] + elegido["disponible"] - largo
            elegido["usos"] += 1
            usos_archivo[elegido["archivo"]] = usos_archivo.get(elegido["archivo"], 0) + 1
            anterior = elegido["archivo"]
            planos.append({"desde": desde, "hasta": hasta, "archivo": elegido["archivo"],
                           "inicio_fuente": round(inicio_fuente, 3), "sonido": elegido["sonido"],
                           "plano_del_banco": elegido["indice"], "repetido": elegido["usos"] > 1,
                           "busqueda": elegido["busqueda"]})
    for plano, previo in zip(planos, [None] + planos[:-1]):
        plano["abre_tramo"] = previo is None or abs(previo["hasta"] - plano["desde"]) > 1e-6
    logrado = sum(p["hasta"] - p["desde"] for p in planos)
    if falta > 0.05:
        avisos.append(f"B-roll: el banco no alcanza. Faltan {es(falta, 1)} s de planos para llenar lo pedido "
                      f"(cada plano se usa a lo sumo {USOS_POR_PLANO} veces). En esos huecos queda el video principal.")
    if territorio < objetivo * total - 0.05 * total:
        avisos.append(f"B-roll: las ventanas de «principal» dejan libre solo el {es(100 * territorio / total, 0)} % "
                      f"del video; el objetivo de {es(100 * objetivo, 0)} % no se puede alcanzar sin achicarlas.")
    if (guia.get("broll") or []) and not banco:
        avisos.append("B-roll: ningún plano del banco se pudo usar; el video queda sin B-roll.")
    if por_archivo is not None:
        demas = {a: n for a, n in usos_archivo.items() if n > por_archivo}
        if demas:
            avisos.append(f"B-roll: faltan archivos distintos; {len(demas)} archivo(s) se usan más de {por_archivo} "
                          f"veces para no dejar huecos ({', '.join(sorted(Path(a).name for a in demas))}).")
    cifras = {"objetivo": objetivo, "logrado": logrado, "territorio": territorio, "falta": falta,
              "planos_del_banco": len(banco), "repetidos": sum(1 for p in planos if p["repetido"]),
              "ventanas": ventanas}
    return planos, cifras


def capas_de(planos, movimiento="normal"):
    """Los planos como elementos de `capas`. Con «movimiento»: «mucho», cada plano se mueve distinto que el
    anterior (acercar y alejar, turnándose); si no, todos llevan el empuje leve de siempre. Los planos del modo
    calmo traen su propia pista, escala y fundidos."""
    capas = []
    for n, p in enumerate(planos):
        if "pista" in p:                          # modo calmo
            escala, hasta, pista = CALMO_EMPUJE[0], CALMO_EMPUJE[1], p["pista"]
        elif movimiento == "mucho":
            p["movimiento"], escala, hasta = BROLL_MOVIMIENTOS[n % len(BROLL_MOVIMIENTOS)]
            pista = "broll"
        else:
            escala, hasta, pista = EMPUJE[0], EMPUJE[1], "broll"
        capa = {"archivo": p["archivo"], "desde": p["desde"], "hasta": p["hasta"], "inicio_fuente": p["inicio_fuente"],
                "ajuste": "cubrir", "escala": escala, "escala_hasta": hasta, "pista": pista, "volumen": 0}
        for clave in ("fundido_entrada", "fundido_salida"):
            if p.get(clave):
                capa[clave] = p[clave]
        capas.append(capa)
    return capas


# =====================================================================================================
# Modo calmo: planos largos que se funden
# =====================================================================================================
def ventanas_calmas(guia, cortes, total, voz_en_audio, avisos):
    """Las ventanas donde se ve a quien habla. Con la voz en una pista de audio y sin «principal» en la guía,
    son los clips de la pista principal. Nunca se cuenta como ventana un momento sin clip principal (ahí no
    hay imagen): ese tiempo va con B-roll."""
    con_imagen = unir([(c["desde"], c["hasta"]) for c in cortes])
    if guia.get("principal"):
        pedidas = ventanas_principales(guia, total)
    elif voz_en_audio:
        pedidas = [(cuadro(a), cuadro(min(b, total))) for a, b in con_imagen]
    else:
        pedidas = []
    ventanas = []
    for a, b in pedidas:
        for x, y in con_imagen:
            if min(b, y) - max(a, x) > 1e-6:
                ventanas.append((cuadro(max(a, x)), cuadro(min(b, y))))
    if sum(b - a for a, b in ventanas) < sum(b - a for a, b in pedidas) - 1 / FPS:
        avisos.append("B-roll: una ventana de «principal» cae donde la pista principal no tiene clip (no hay imagen); "
                      "ese tiempo va con B-roll.")
    return unir(ventanas)


def momentos_de_corte(palabras):
    """Inicios de palabra y finales de frase, en cuadros: donde conviene que caiga el medio de un fundido."""
    momentos = {}
    for i, p in enumerate(palabras):
        momentos.setdefault(round(p["desde"] * FPS), False)
        siguiente = palabras[i + 1]["desde"] if i + 1 < len(palabras) else None
        if (siguiente is None or p["palabra"].rstrip()[-1:] in ".,;:?!…" or siguiente - p["hasta"] > SUB_PAUSA):
            momentos[round(p["hasta"] * FPS)] = True
    return momentos


def partir_calmo(a, b, momentos):
    """Parte el tramo [a, b] en planos de 2,0 a 3,5 s que se montan 0,4 s. Devuelve [(desde, hasta)] en
    segundos, o [(a, b)] si no se puede (el tramo es muy corto o cae justo en un hueco)."""
    fa, fb = round(a * FPS), round(b * FPS)
    largo, solape = fb - fa, round(CALMO_FUNDIDO * FPS)
    minimo, maximo, ideal = (round(x * FPS) for x in (CALMO_PLANO_MIN, CALMO_PLANO_MAX, CALMO_PLANO_IDEAL))

    def posible(span, cuantos):          # `cuantos` planos que llenan `span` cuadros, cada uno de medida
        total = span + solape * (cuantos - 1)
        return cuantos >= 1 and minimo * cuantos <= total <= maximo * cuantos

    opciones = [n for n in range(1, largo // (minimo - solape) + 2) if posible(largo, n)]
    if not opciones:
        return [(a, b)]
    n = min(opciones, key=lambda k: abs((largo + solape * (k - 1)) / k - ideal))
    inicios = [fa]
    for k in range(1, n):
        quedan, desde_previo = n - k + 1, inicios[-1]
        parejo = (fb - desde_previo + solape * (quedan - 1)) / quedan
        inicio_ideal = round(desde_previo + parejo - solape)
        medio_ideal = inicio_ideal + solape // 2
        mejor, puntaje_mejor = inicio_ideal, None
        for medio, fin_de_frase in momentos.items():
            if abs(medio - medio_ideal) > CALMO_CORTE_CERCA * FPS:
                continue
            inicio = medio - solape // 2
            if not (minimo <= inicio + solape - desde_previo <= maximo and posible(fb - inicio, quedan - 1)):
                continue
            puntaje = abs(medio - medio_ideal) - (5 if fin_de_frase else 0)
            if puntaje_mejor is None or puntaje < puntaje_mejor:
                mejor, puntaje_mejor = inicio, puntaje
        inicios.append(mejor)
    finales = [x + solape for x in inicios[1:]] + [fb]
    return [(cuadro(x / FPS), cuadro(y / FPS)) for x, y in zip(inicios, finales)]


def planificar_broll_calmo(guia, palabras, cortes, total, voz_en_audio, carpeta_guia, avisos, sonda=sondear):
    """Planos de 2,0 a 3,5 s que cubren todo lo que no es ventana de «principal», fundidos 0,4 s entre sí.

    Ningún plano del banco se repite. En cada par que se monta, el fundido lo lleva el plano de la pista de
    más arriba («broll 2»): si entra después, con fundido de entrada; si sale antes, con fundido de salida.
    Así siempre se ve el fundido, porque CapCut dibuja encima la pista de más arriba.
    """
    if "objetivo_broll" in guia:
        avisos.append("B-roll: en modo calmo «objetivo_broll» no se usa; el B-roll cubre todo lo que no es "
                      "ventana de «principal».")
    ventanas = ventanas_calmas(guia, cortes, total, voz_en_audio, avisos)
    con_imagen = unir([(c["desde"], c["hasta"]) for c in cortes])
    banco = preparar_banco(guia, carpeta_guia, avisos, sonda)
    momentos = momentos_de_corte(palabras)
    planos, falta, anterior, cortos, largos = [], 0.0, None, 0, 0
    for a, b in complemento(ventanas, total):
        a, b = cuadro(a), cuadro(b)
        if b - a < CALMO_PLANO_MIN - 1e-6 and not se_cruzan([(x, y) for x, y in complemento(con_imagen, total)],
                                                              a, b):
            continue                       # un hueco corto con el video principal debajo: queda así
        partes = partir_calmo(a, b, momentos)
        for desde, hasta in partes:
            largo = hasta - desde
            if largo < CALMO_PLANO_MIN - 1e-6:
                cortos += 1
            elif largo > CALMO_PLANO_MAX + 1e-6:
                largos += 1
            candidatos = [p for p in banco if not p["usos"] and p["disponible"] >= largo - 0.02]
            if not candidatos:
                falta += largo
                continue
            temas, medio = temas_del_momento(guia, palabras, desde, hasta), (desde + hasta) / 2

            def puntaje(p):
                puntos = 0
                if p["cuando"]:
                    puntos += 10 if p["cuando"][0] <= medio < p["cuando"][1] else -2
                if p["tema"] and p["tema"] in temas:
                    puntos += 5
                if anterior and p["tema"] and p["tema"] == anterior["tema"] and p["archivo"] != anterior["archivo"]:
                    puntos += 2            # los planos de un mismo tema van juntos
                if anterior and p["archivo"] == anterior["archivo"]:
                    puntos -= 3
                return puntos

            elegido = max(candidatos, key=lambda p: (puntaje(p), -p["indice"]))
            elegido["usos"] += 1
            anterior = elegido
            planos.append({"desde": desde, "hasta": hasta, "archivo": elegido["archivo"],
                           "inicio_fuente": round(elegido["desde"], 3), "sonido": elegido["sonido"],
                           "plano_del_banco": elegido["indice"], "repetido": False, "busqueda": elegido["busqueda"],
                           "tema": elegido["tema"]})
    # Cadenas de planos que se montan: pista y fundidos.
    fundido, cadena = cuadro(CALMO_FUNDIDO), 0
    imagen_principal = [(c["desde"], c["hasta"]) for c in cortes]
    for n, plano in enumerate(planos):
        previo = planos[n - 1] if n else None
        se_monta = previo is not None and previo["hasta"] - plano["desde"] > 1e-6
        cadena = cadena + 1 if se_monta else 0
        plano["abre_tramo"] = not se_monta
        plano["pista"] = "broll 2" if cadena % 2 else "broll"
        if cadena % 2:
            plano["fundido_entrada"] = fundido
        elif cadena == 0 and plano["desde"] > 1e-6:
            # The first shot after the speaker dissolves over the speaker's image: it starts one fade earlier
            # when the main clip is still on screen then; with nothing underneath it would fade in from black,
            # so in that case it cuts in.
            debajo = any(a <= plano["desde"] - fundido + 1e-6 and b >= plano["desde"] - 1e-6 for a, b in imagen_principal)
            if debajo:
                plano["desde"] = cuadro(plano["desde"] - fundido)
                plano["fundido_entrada"] = fundido
        if se_monta and cadena % 2 == 0:
            previo["fundido_salida"] = fundido          # el de arriba se va fundido y deja ver este
    logrado = sum(b - a for a, b in unir([(p["desde"], p["hasta"]) for p in planos]))
    territorio = sum(b - a for a, b in complemento(ventanas, total))
    if falta > 0.05:
        avisos.append(f"B-roll: el banco no alcanza. Faltan {es(falta, 1)} s de planos de "
                      f"{es(CALMO_PLANO_MIN, 1)} a {es(CALMO_PLANO_MAX, 1)} s (en modo calmo ningún plano se repite).")
    if cortos:
        avisos.append(f"B-roll: {cortos} plano(s) de menos de {es(CALMO_PLANO_MIN, 1)} s, porque el hueco sin imagen "
                      f"de la pista principal es más corto.")
    if largos:
        avisos.append(f"B-roll: {largos} plano(s) de poco más de {es(CALMO_PLANO_MAX, 1)} s: el tramo no se parte "
                      f"justo en planos de medida.")
    if (guia.get("broll") or []) and not banco:
        avisos.append("B-roll: ningún plano del banco se pudo usar; el video queda sin B-roll.")
    cifras = {"objetivo": territorio / total if total else 0, "logrado": logrado, "territorio": territorio,
              "falta": falta, "planos_del_banco": len(banco), "repetidos": 0, "ventanas": ventanas}
    return planos, cifras


# =====================================================================================================
# Textos
# =====================================================================================================
def fuentes_de(guia, carpeta_guia, avisos, estilo_claves="voces", calmo=False):
    """Las fuentes de cada tipo de texto: {"subtitulos", "titulo", "cta", "claves": [una por voz]}.

    Cada una es la ruta de un archivo que existe y se puede medir, o None (va la fuente de CapCut, con aviso).
    Las voces son A, B y C con «claves_estilo»: «voces»; una sola (el resaltador, o la serif del modo calmo)
    en los demás casos.
    """
    pedido = revisar(guia.get("fuentes") or {}, "fuentes", "fuentes")
    claves = pedido.get("claves", [])
    if not isinstance(claves, list) or len(claves) > len(FUENTES_CLAVES):
        raise ErrorGuia(f"fuentes.claves: es una lista de hasta {len(FUENTES_CLAVES)} rutas (voces A, B y C).")
    avisados = set()

    def resolver(valor, defecto, para):
        ruta = Path(valor).expanduser() if valor else Path(defecto)
        ruta = ruta if ruta.is_absolute() else Path(carpeta_guia) / ruta
        problema = None
        if not ruta.is_file():
            problema = "no existe"
        elif leer_fuente(ruta) is None:
            problema = "no se pudo leer como TTF u OTF"
        if problema:
            if (str(ruta), para) not in avisados:
                avisos.append(f"Fuente: «{ruta}» ({para}) {problema}. Esos textos van con la fuente de CapCut.")
                avisados.add((str(ruta), para))
            return None
        return str(ruta)

    if calmo:
        de_claves = [resolver(None, FUENTE_CALMO_CLAVES, "palabras grandes del modo calmo")]
    elif estilo_claves == "resaltador":
        resaltador = revisar(guia.get("resaltador") or {}, "resaltador", "resaltador")
        de_claves = [resolver(resaltador.get("fuente"), FUENTE_RESALTADOR, "palabras grandes, resaltador")]
    else:
        de_claves = [resolver(claves[n] if n < len(claves) else None, defecto, f"palabras grandes, voz {voz}")
                     for n, (voz, defecto) in enumerate(zip(CLAVE_ORDEN, FUENTES_CLAVES))]
    if claves and (calmo or estilo_claves != "voces"):
        avisos.append("Fuente: «fuentes.claves» solo vale con «claves_estilo»: «voces»; no se usó.")
    return {"subtitulos": resolver(pedido.get("subtitulos"), FUENTE_CALMO_SUB if calmo else FUENTE_SUBTITULOS,
                                   "subtítulos"),
            "titulo": resolver(pedido.get("titulo"), FUENTE_TITULO, "título"),
            "cta": resolver(pedido.get("cta"), FUENTE_CTA, "llamado a la acción"),
            "claves": de_claves}


def con_fuente(texto, fuente):
    """Pone la fuente propia en un texto del plan; sin ella, queda la de CapCut en negrita."""
    if fuente:
        texto["fuente"] = fuente
    else:
        texto["negrita"] = True
    return texto


def buscar_palabra(palabras, texto, en):
    candidatas = [i for i, p in enumerate(palabras) if limpia(p["palabra"]) == limpia(texto)]
    return min(candidatas, key=lambda i: abs(palabras[i]["desde"] - en)) if candidatas else None


def achicar_hasta_que_quepa(tamano, minimo, cabe):
    """El tamaño más grande, bajando de a 5 %, con el que `cabe(tamano)` devuelve algo. (tamano, resultado)."""
    actual = tamano
    while actual >= minimo - 1e-9:
        resultado = cabe(actual)
        if resultado is not None:
            return actual, resultado
        actual = round(actual * 0.95, 2)
    return None, None


def poner_titulo(guia, lienzo, total, fuente, avisos, con_brillo=True):
    t = guia.get("titulo")
    if not t:
        return None
    revisar(t, "titulo", "titulo", ("texto", "hasta"))
    hasta = cuadro(min(t["hasta"], total))
    zona = lienzo.segura
    con_cara = lienzo.se_ve_la_cara(0, hasta)
    alto_maximo = (lienzo.cara[1] - zona[1] - 8) if con_cara else ALTO * TITULO_ALTO_MAXIMO
    ancho_maximo = 2 * min(ANCHO / 2 - zona[0], zona[2] - ANCHO / 2)   # centrado en la pantalla

    def cabe(tamano):
        ancho, alto = medida(t["texto"], tamano, negrita=not fuente, fuente=fuente)
        return (ancho, alto) if ancho <= ancho_maximo and alto <= alto_maximo else None

    tamano, dimension = achicar_hasta_que_quepa(TITULO_TAMANO, TITULO_TAMANO_MINIMO, cabe)
    if tamano is None:
        tamano = TITULO_TAMANO_MINIMO
        dimension = medida(t["texto"], tamano, negrita=not fuente, fuente=fuente)
        avisos.append(f"Título: no cabe ni a tamaño {es(tamano, 1)} sobre la cara; acorta el texto o sus líneas.")
    elif tamano < TITULO_TAMANO_AVISO:
        avisos.append(f"Título: hubo que achicarlo a tamaño {es(tamano, 1)} para que cupiera; con líneas más "
                      f"cortas queda más grande.")
    rect = rect_centrado(ANCHO / 2, zona[1] + 8 + dimension[1] / 2, *dimension)
    lienzo.ocupar(rect, 0, hasta)
    x, y = a_capcut(ANCHO / 2, (rect[1] + rect[3]) / 2)
    texto = con_fuente({"desde": 0, "hasta": hasta, "texto": t["texto"], "pista": "titulo", "tamano": tamano,
                        "x": x, "y": y, "ancho_max": 0.95, **TITULO_ESTILO}, fuente)
    if con_brillo:
        texto["efecto"] = t.get("efecto", "glow")
    elif t.get("efecto"):
        avisos.append("Título: en modo calmo el título no lleva brillo; no se usó «efecto».")
    if t.get("resaltar"):
        texto["resaltar"] = [{"palabra": t["resaltar"], "color": TITULO_RESALTE}]
    return texto


def poner_cta(guia, lienzo, total, fuente, avisos, franja):
    """El llamado a la acción: caja roja con texto blanco, abajo, justo por encima de la franja de subtítulos."""
    c = guia.get("cta")
    if not c:
        return None
    revisar(c, "cta", "cta", ("texto", "desde", "hasta"))
    desde, hasta = cuadro(c["desde"]), cuadro(min(c["hasta"], total))
    if hasta <= desde:
        raise ErrorGuia("cta: «hasta» tiene que ser mayor que «desde» y caer dentro del video.")
    zona = lienzo.segura
    ancho_maximo = 2 * min(ANCHO / 2 - zona[0], zona[2] - ANCHO / 2)

    def cabe(tamano):
        ancho, alto = medida(c["texto"], tamano, negrita=not fuente, caja=True, fuente=fuente)
        return (ancho, alto) if ancho <= ancho_maximo else None

    tamano, dimension = achicar_hasta_que_quepa(CTA_TAMANO, CTA_TAMANO_MINIMO, cabe)
    if tamano is None:
        tamano = CTA_TAMANO_MINIMO
        dimension = medida(c["texto"], tamano, negrita=not fuente, caja=True, fuente=fuente)
        avisos.append("Llamado a la acción: el texto es muy largo para una línea; pártelo con un salto de línea.")
    elif tamano < CTA_TAMANO:
        avisos.append(f"Llamado a la acción: se achicó a tamaño {es(tamano, 1)} para que cupiera.")
    centro_y = franja[1] - CTA_AIRE - dimension[1] / 2
    rect = meter_en(rect_centrado(ANCHO / 2, centro_y, *dimension), zona) \
        or rect_centrado(ANCHO / 2, centro_y, *dimension)
    lienzo.ocupar(rect, desde, hasta)
    x, y = a_capcut((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)
    return con_fuente({"desde": desde, "hasta": hasta, "texto": c["texto"], "pista": "cta", "tamano": tamano,
                       "x": x, "y": y, "ancho_max": 0.95, **CTA_ESTILO}, fuente)


def en_dos_lineas(contenido):
    """El mismo texto partido en dos líneas parejas, o None si es una sola palabra. Un emoji no queda solo."""
    if " " not in contenido or "\n" in contenido:
        return None
    partes = contenido.split(" ")
    cortes = [k for k in range(1, len(partes)) if limpia("".join(partes[k:]))]
    if not cortes:
        return None
    corte = min(cortes, key=lambda k: abs(len(" ".join(partes[:k])) - len(" ".join(partes[k:]))))
    return " ".join(partes[:corte]) + "\n" + " ".join(partes[corte:])


def escribir_con_voz(contenido, voz, dichas):
    """Mayúsculas para las voces A y B; para la C, minúsculas con la inicial como viene en la transcripción."""
    if CLAVE_VOCES[voz]["mayusculas"]:
        return contenido.upper()
    con_inicial = {limpia(d) for d in dichas if d[:1].isupper()}
    piezas = []
    for pieza in contenido.lower().split(" "):
        if limpia(pieza) in con_inicial:
            lugar = next(n for n, letra in enumerate(pieza) if letra.isalpha())
            pieza = pieza[:lugar] + pieza[lugar].upper() + pieza[lugar + 1:]
        piezas.append(pieza)
    return " ".join(piezas)


def medir_clave(contenido, voz, fuente, ancho_seguro):
    """La mejor forma de una palabra grande con esa voz: (tamaño, texto, ancho, alto, parte del ancho seguro).

    El tamaño sale del ancho: se busca CLAVE_ANCHO[1] del ancho seguro, sin pasar de CLAVE_ALTO_MAXIMO de alto.
    Entre una línea y dos, gana la que queda más grande llegando al ancho mínimo.
    """
    con_caja = bool(CLAVE_VOCES[voz]["estilo"].get("caja"))
    opciones = []
    for variante in filter(None, (contenido, en_dos_lineas(contenido))):
        ancho_1, alto_1 = medida(variante, 1.0, negrita=not fuente, caja=con_caja, fuente=fuente)   # a tamaño 1
        tamano = min(CLAVE_ANCHO[1] * ancho_seguro / ancho_1, CLAVE_ALTO_MAXIMO * ALTO / alto_1)
        tamano = math.floor(tamano * 10) / 10
        parte = tamano * ancho_1 / ancho_seguro
        opciones.append((parte >= CLAVE_ANCHO[0], tamano, variante, tamano * ancho_1, tamano * alto_1, parte))
    llega, tamano, variante, ancho, alto, parte = max(opciones, key=lambda o: (o[0], o[1]))
    return llega, (tamano, variante, ancho, alto, parte)


def estilo_del_resaltador(guia):
    """El estilo de la voz R con los colores que pida la guía («resaltador»: color_texto, color_caja)."""
    pedido = revisar(guia.get("resaltador") or {}, "resaltador", "resaltador")
    estilo = json.loads(json.dumps(CLAVE_VOCES["R"]["estilo"]))
    for clave in ("color_texto", "color_caja"):
        valor = pedido.get(clave)
        if valor is not None and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(valor)):
            raise ErrorGuia(f"resaltador.{clave}: va un color como «#FFFFFF».")
    estilo["color"] = pedido.get("color_texto", estilo["color"])
    estilo["caja"]["color"] = pedido.get("color_caja", estilo["caja"]["color"])
    return estilo


def poner_claves(guia, palabras, lienzo, total, fuentes, avisos, estilo_claves="voces", maximo=None):
    """Las palabras grandes. Devuelve (textos, índices de palabras tapadas, detalle de cada una).

    `estilo_claves`: «voces» (A, B y C se turnan), «resaltador» (una sola voz: caja llena) o «calmo» (una sola
    voz: serif cursiva blanca con sombra suave). `maximo` limita cuántas se ponen (las primeras que se dicen).
    """
    orden = {"voces": CLAVE_ORDEN, "resaltador": ("R",), "calmo": ("M",)}[estilo_claves]
    estilos = {voz: CLAVE_VOCES[voz]["estilo"] for voz in orden}
    if estilo_claves == "resaltador":
        estilos["R"] = estilo_del_resaltador(guia)
    entrada = guia.get("entrada_claves", "ninguna")
    if entrada not in SIN_ENTRADA and entrada not in ENTRADAS:
        raise ErrorGuia(f"entrada_claves: puede ser «ninguna» o una de {', '.join(ENTRADAS)}.")
    if estilo_claves == "calmo" and entrada not in SIN_ENTRADA:
        avisos.append("Palabras grandes: en modo calmo van sin animación de entrada; no se usó «entrada_claves».")
        entrada = "ninguna"
    halladas = []
    for i, c in enumerate(guia.get("claves") or []):
        revisar(c, "clave", f"claves[{i}]", ("palabra", "en"))
        indice = buscar_palabra(palabras, c["palabra"], c["en"])
        if indice is None:
            avisos.append(f"Palabra clave: «{c['palabra']}» (cerca de {es(c['en'], 1)} s) no está en la "
                          f"transcripción. No se puso.")
            continue
        halladas.append((indice, max(1, int(c.get("palabras", 1))), c))
    halladas.sort(key=lambda h: h[0])
    if maximo is not None and len(halladas) > maximo:
        avisos.append(f"Palabras grandes: van a lo sumo {maximo}; se usaron las {maximo} primeras que se dicen y "
                      f"quedaron fuera {', '.join('«' + h[2]['palabra'] + '»' for h in halladas[maximo:])}.")
        halladas = halladas[:maximo]
    zona = lienzo.segura
    ancho_seguro = zona[2] - zona[0]
    textos, tapadas, puestas, voz_anterior = [], set(), [], None
    for n, (indice, largo, c) in enumerate(halladas):
        if tapadas & set(range(indice, indice + largo)):
            avisos.append(f"Palabra clave: «{c['palabra']}» se pisa con la anterior en la misma palabra. No se puso.")
            continue
        ultimo = min(indice + largo, len(palabras)) - 1
        desde = cuadro(palabras[indice]["desde"])
        hasta = min(total, max(palabras[ultimo]["hasta"] + CLAVE_COLA, desde + CLAVE_MINIMO))
        siguiente = next((cuadro(palabras[h[0]]["desde"]) for h in halladas[n + 1:] if h[0] > ultimo), None)
        if siguiente is not None:
            hasta = min(hasta, siguiente)      # nunca dos palabras grandes a la vez
        hasta = cuadro(hasta)
        if hasta - desde < 2 / FPS:
            avisos.append(f"Palabra clave: «{c['palabra']}» queda pegada a la siguiente. No se puso.")
            continue
        if hasta - desde < CLAVE_AVISO_CORTA:
            avisos.append(f"Palabra clave: «{c['palabra']}» queda solo {es(hasta - desde, 1)} s en pantalla porque "
                          f"la siguiente empieza enseguida. Conviene quitar una de las dos.")
        dichas = [p["palabra"] for p in palabras[indice:ultimo + 1]]
        base = c.get("texto") or " ".join(palabra_visible(d) for d in dichas)
        # La voz que toca; si con ella la palabra no llega al ancho mínimo, se prueba con las otras.
        turno = orden[len(textos) % len(orden)]
        if turno == voz_anterior:
            turno = orden[(len(textos) + 1) % len(orden)]
        candidatas = [turno] + [v for v in orden if v not in (turno, voz_anterior)]
        elegida = None
        for voz in candidatas:
            fuente = fuentes["claves"][orden.index(voz)]
            llega, forma = medir_clave(escribir_con_voz(base, voz, dichas), voz, fuente, ancho_seguro)
            if llega or elegida is None:
                elegida = (voz, fuente, forma)
            if llega:
                break
        else:
            llega = False
        voz, fuente, (tamano, contenido, ancho, alto, parte) = elegida
        if not llega:
            avisos.append(f"Palabra clave: «{contenido}» es tan corta que ocupa el {es(100 * parte, 0)} % del ancho "
                          f"seguro (menos del {es(100 * CLAVE_ANCHO[0], 0)} %) con el alto máximo.")
        # Dónde: centrada; bajo la cara si se ve el video principal, en la franja central durante el B-roll.
        if lienzo.se_ve_la_cara(desde, hasta):
            primera = lienzo.cara[3] / ALTO + CLAVE_BAJO_LA_CARA + alto / 2 / ALTO
            alturas = [primera + 0.05 * k for k in range(8)]
        else:
            giro = len(textos) % len(CLAVE_FRANJA)
            alturas = list(CLAVE_FRANJA[giro:] + CLAVE_FRANJA[:giro] + CLAVE_FUERA_DE_FRANJA)
        _, rect = lienzo.buscar([(0.5, y) for y in alturas], 0, ancho, alto, desde, hasta)
        if rect is None:
            avisos.append(f"Palabra clave: «{contenido}» no encontró un lugar libre. No se puso.")
            continue
        lienzo.ocupar((rect[0] - CLAVE_AIRE, rect[1] - CLAVE_AIRE, rect[2] + CLAVE_AIRE, rect[3] + CLAVE_AIRE),
                      desde, hasta)
        x, y = a_capcut((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)
        estilo = json.loads(json.dumps(estilos[voz]))
        if voz == "B":
            cajas_usadas = sum(1 for p in puestas if p["voz"] == "B")
            color_caja, color_texto = CLAVE_CAJAS[cajas_usadas % len(CLAVE_CAJAS)]
            estilo["caja"]["color"], estilo["color"] = color_caja, color_texto
        texto = con_fuente({"desde": desde, "hasta": hasta, "texto": contenido, "pista": "palabras", "x": x, "y": y,
                            "tamano": tamano, "rotacion": 0, "ancho_max": 1.0, **estilo,
                            "nota": f"voz {voz}: {CLAVE_VOCES[voz]['nombre']}"}, fuente)
        if entrada not in SIN_ENTRADA:
            texto["entrada"] = entrada
        textos.append(texto)
        tapadas |= set(range(indice, ultimo + 1))
        puestas.append({"primera": indice, "ultima": ultimo, "desde": desde, "hasta": hasta, "voz": voz,
                        "texto": contenido, "tamano": tamano, "ancho": ancho, "alto": alto, "parte": parte,
                        "fuente": Path(fuente).name if fuente else "la de CapCut",
                        "sobre": "video principal" if lienzo.se_ve_la_cara(desde, hasta) else "B-roll"})
        voz_anterior = voz
    return textos, tapadas, puestas


def franja_de_subtitulos(lienzo, fuente, tamano=SUB_ABAJO_TAMANO):
    """El rectángulo fijo, abajo, donde van los subtítulos quietos (alto de una línea al tamaño de partida)."""
    zona = lienzo.segura
    alto = alto_de_linea(fuente) * tamano * PX_POR_TAMANO
    return (zona[0], zona[3] - SUB_ABAJO_AIRE - alto, zona[2], zona[3] - SUB_ABAJO_AIRE)


def grupos_de(palabras, tapadas, maximo=SUB_ABAJO_PALABRAS):
    """Grupos de 1 a `maximo` palabras seguidas; se cortan en la puntuación, las pausas y las grandes."""
    grupos, actual = [], []
    for i, p in enumerate(palabras):
        if i in tapadas or not palabra_visible(p["palabra"]):
            if actual:
                grupos.append(actual)
            actual = []
            continue
        actual.append(i)
        siguiente = palabras[i + 1]["desde"] if i + 1 < len(palabras) else None
        if (len(actual) == maximo or siguiente is None or p["palabra"].rstrip()[-1:] in ".,;:?!…"
                or siguiente - p["hasta"] > SUB_PAUSA):
            grupos.append(actual)
            actual = []
    if actual:
        grupos.append(actual)
    return grupos


def poner_subtitulos_abajo(palabras, tapadas, lienzo, total, fuente, avisos, calmo=False, evitar=None):
    """Subtítulos quietos: un grupo reemplaza al anterior, siempre en el mismo lugar. (textos, grupos, palabras).

    En modo calmo: grupos de hasta 4 palabras, chicos, en minúsculas, con sombra suave y una entrada de 0,3 s.
    `evitar` es el llamado a la acción ({"desde", "hasta", "rect"}): un grupo que lo pisaría no se pone.
    """
    tope, partida = (CALMO_SUB_PALABRAS, CALMO_SUB_TAMANO) if calmo else (SUB_ABAJO_PALABRAS, SUB_ABAJO_TAMANO)
    franja = franja_de_subtitulos(lienzo, fuente, partida)
    ancho_maximo = SUB_ABAJO_ANCHO * (franja[2] - franja[0])

    def contenido_de(grupo):
        texto = " ".join(palabra_visible(palabras[i]["palabra"]) for i in grupo)
        return texto.lower() if calmo else texto

    def ancho_a_partida(grupo):
        return medida(contenido_de(grupo), 1.0, negrita=not fuente, fuente=fuente)[0] * partida

    # A group too wide at the starting size is split in two (as many times as needed) instead of shrinking
    # every subtitle of the video to fit the widest one. If a single word still does not fit, the whole video's
    # subtitles shrink to that word's size (they all share one size so the band does not jump).
    grupos = []
    pendientes = list(reversed(grupos_de(palabras, tapadas, tope)))
    while pendientes:
        grupo = pendientes.pop()
        if len(grupo) > 1 and ancho_a_partida(grupo) > ancho_maximo:
            mitad = (len(grupo) + 1) // 2
            pendientes += [grupo[mitad:], grupo[:mitad]]
        else:
            grupos.append(grupo)
    contenidos = [contenido_de(g) for g in grupos]
    if not grupos:
        return [], 0, 0
    mas_ancho = max(contenidos, key=lambda c: medida(c, 1.0, negrita=not fuente, fuente=fuente)[0])
    a_tamano_1 = medida(mas_ancho, 1.0, negrita=not fuente, fuente=fuente)[0]
    tamano = min(partida, math.floor(10 * ancho_maximo / a_tamano_1) / 10)
    if tamano < partida:
        avisos.append(f"Subtítulos: se achicaron de tamaño {es(partida, 1)} a {es(tamano, 1)} para que el "
                      f"grupo más ancho («{mas_ancho}») ocupe el {es(100 * SUB_ABAJO_ANCHO, 0)} % del ancho seguro.")
    x, y = a_capcut(ANCHO / 2, (franja[1] + franja[3]) / 2)
    estilo = dict(CALMO_SUB_ESTILO, entrada=dict(CALMO_SUB_ENTRADA)) if calmo else SUB_ABAJO_ESTILO
    textos, ocultos = [], []
    for numero, (grupo, contenido) in enumerate(zip(grupos, contenidos)):
        desde = cuadro(palabras[grupo[0]]["desde"])
        fin_de_voz = palabras[grupo[-1]]["hasta"]
        proximo = cuadro(palabras[grupos[numero + 1][0]]["desde"]) if numero + 1 < len(grupos) else total
        hasta = cuadro(min(total, proximo, max(fin_de_voz + SUB_COLA, desde + 2 / FPS)))
        if hasta - desde < 1 / FPS:
            hasta = cuadro(min(total, desde + 2 / FPS))
        texto = con_fuente({"desde": desde, "hasta": hasta, "texto": contenido, "pista": "subtitulos",
                            "tamano": tamano, "x": x, "y": y, "ancho_max": 0.95, **json.loads(json.dumps(estilo)),
                            "nota": f"palabras {grupo[0]} a {grupo[-1]}"}, fuente)
        if evitar and evitar["desde"] < hasta - 1e-6 and desde < evitar["hasta"] - 1e-6 \
                and se_pisan(rect_de_texto(texto), evitar["rect"]):
            ocultos.append(grupo)
            continue
        textos.append(texto)
    if ocultos:
        avisos.append(f"Subtítulos: {len(ocultos)} grupo(s) no se pusieron porque chocaban con el llamado a la acción.")
    puestos = [g for g in grupos if g not in ocultos]
    return textos, len(puestos), sum(len(g) for g in puestos)


def bloques_de(palabras, tapadas):
    """Las palabras chicas agrupadas en bloques: una frase, o una parte pareja de una frase larga."""
    frases, actual = [], []
    for i, p in enumerate(palabras):
        actual.append(i)
        siguiente = palabras[i + 1]["desde"] if i + 1 < len(palabras) else None
        if siguiente is None or p["palabra"].rstrip()[-1:] in ".,;:?!…" or siguiente - p["hasta"] > SUB_PAUSA:
            frases.append(actual)
            actual = []
    bloques = []
    for frase in frases:
        visibles = [i for i in frase if i not in tapadas and palabra_visible(palabras[i]["palabra"])]
        if not visibles:
            continue
        partes = math.ceil(len(visibles) / SUB_MAX_PALABRAS)
        tamano = math.ceil(len(visibles) / partes)
        bloques += [visibles[k:k + tamano] for k in range(0, len(visibles), tamano)]
    return bloques


def palabra_visible(palabra):
    return palabra.strip().strip(".,;:…").strip()


def componer(textos, tamano, ancho_linea, azar, fuente=None):
    """Reparte las palabras en líneas sueltas. Devuelve ([(cx, cy, ancho, alto)], ancho, alto, líneas)."""
    cuadratin = tamano * PX_POR_TAMANO
    medidas = [medida(t, tamano, negrita=False, fuente=fuente) for t in textos]
    hueco = SUB_HUECO * cuadratin
    total = sum(m[0] for m in medidas) + hueco * (len(textos) - 1)
    cantidad = max(1, math.ceil(total / ancho_linea))

    def llenar(limite):
        lineas, linea, ocupado = [], [], 0.0
        for i, (ancho, _) in enumerate(medidas):
            if linea and ocupado + hueco + ancho > limite:
                lineas.append(linea)
                linea, ocupado = [], 0.0
            ocupado += (hueco if linea else 0) + ancho
            linea.append(i)
        return lineas + [linea]

    lineas = llenar(ancho_linea)
    for limite in (total / cantidad * 1.15, total / cantidad * 1.35):   # más parejo, si no agrega líneas
        prueba = llenar(min(limite, ancho_linea))
        if len(prueba) <= len(lineas):
            lineas = prueba
            break
    lugares = [None] * len(textos)
    for numero, linea in enumerate(lineas):
        cursor = azar.uniform(0, SUB_SANGRIA) * cuadratin
        for i in linea:
            ancho, alto = medidas[i]
            cy = numero * SUB_INTERLINEA * cuadratin + azar.uniform(-SUB_BAILE, SUB_BAILE) * cuadratin
            lugares[i] = [cursor + ancho / 2, cy, ancho, alto]
            cursor += ancho + hueco + azar.uniform(0, SUB_HUECO_EXTRA) * cuadratin
    x0 = min(l[0] - l[2] / 2 for l in lugares)
    y0 = min(l[1] - l[3] / 2 for l in lugares)
    x1 = max(l[0] + l[2] / 2 for l in lugares)
    y1 = max(l[1] + l[3] / 2 for l in lugares)
    return [(l[0] - x0, l[1] - y0, l[2], l[3]) for l in lugares], x1 - x0, y1 - y0, len(lineas)


def poner_subtitulos(palabras, tapadas, lienzo, total, semilla, fuente, avisos):
    bloques = bloques_de(palabras, tapadas)
    zona = lienzo.segura
    anchos_de_linea = tuple(SUB_ANCHOS_DE_LINEA) + (zona[2] - zona[0],)
    textos, ancla, achicados, sin_lugar = [], -1, 0, 0
    for numero, bloque in enumerate(bloques):
        contenidos = [palabra_visible(palabras[i]["palabra"]) for i in bloque]
        desde = cuadro(palabras[bloque[0]]["desde"])
        fin_de_voz = palabras[bloque[-1]]["hasta"]
        proximo = cuadro(palabras[bloques[numero + 1][0]]["desde"]) if numero + 1 < len(bloques) else total
        hasta = cuadro(min(total, proximo if proximo - fin_de_voz <= SUB_COLA else fin_de_voz + SUB_COLA))
        hasta = max(hasta, cuadro(min(total, palabras[bloque[-1]]["desde"] + SUB_MINIMO_EN_PANTALLA)))

        def cabe(tamano):
            for ancho_linea in anchos_de_linea:
                azar = random.Random(f"{semilla}-{numero}")
                lugares, ancho, alto, lineas = componer(contenidos, tamano, ancho_linea, azar, fuente)
                if lineas > SUB_MAX_LINEAS:
                    continue
                indice, rect = lienzo.buscar(SUB_ANCLAS, ancla + 1, ancho, alto, desde, hasta, evitar=ancla)
                if rect:
                    return indice, rect, lugares
            return None

        tamano, resultado = achicar_hasta_que_quepa(SUB_TAMANO, SUB_TAMANO_MINIMO, cabe)
        if tamano is None:       # sin lugar libre: va igual, en la zona segura, aunque pise algo
            sin_lugar += 1
            tamano = SUB_TAMANO_MINIMO
            lugares, ancho, alto, _ = componer(contenidos, tamano, anchos_de_linea[-1],
                                               random.Random(f"{semilla}-{numero}"), fuente)
            fx, fy = SUB_ANCLAS[(ancla + 1) % len(SUB_ANCLAS)]
            centrado = rect_centrado(ANCHO * fx, ALTO * fy, ancho, alto)
            resultado = ((ancla + 1) % len(SUB_ANCLAS), meter_en(centrado, zona) or centrado, lugares)
        elif tamano < SUB_TAMANO_AVISO:
            achicados += 1
        ancla, rect, lugares = resultado
        lienzo.ocupar(rect, desde, hasta)    # el bloque siguiente puede empezar antes de que este se vaya
        entrada = SUB_ENTRADAS[numero % len(SUB_ENTRADAS)]
        for i, contenido, (cx, cy, _, _) in zip(bloque, contenidos, lugares):
            inicio = min(cuadro(palabras[i]["desde"]), cuadro(hasta - 2 / FPS))
            x, y = a_capcut(rect[0] + cx, rect[1] + cy)
            texto = {"desde": inicio, "hasta": hasta, "texto": contenido, "pista": "sub",
                     "tamano": tamano, "x": x, "y": y, **SUB_ESTILO,
                     "entrada": {"nombre": entrada, "duracion": SUB_ENTRADA_DURACION},
                     "nota": f"bloque {numero + 1} · palabra {i}"}
            if fuente:
                texto["fuente"] = fuente
            textos.append(texto)
    finales = []     # pistas «sub 1», «sub 2»…: cada palabra va a la primera que esté libre cuando empieza
    for texto in sorted(textos, key=lambda t: t["desde"]):
        libre = next((n for n, fin in enumerate(finales) if fin <= texto["desde"] + 1e-6), len(finales))
        finales[libre:libre + 1] = [texto["hasta"]]
        texto["pista"] = f"sub {libre + 1}"
    if achicados:
        avisos.append(f"Subtítulos: {achicados} bloque(s) se achicaron bajo el tamaño {es(SUB_TAMANO_AVISO, 1)} "
                      f"para caber.")
    if sin_lugar:
        avisos.append(f"Subtítulos: {sin_lugar} bloque(s) no encontraron un lugar libre y pueden pisar otro texto "
                      f"o la cara. Revísalos.")
    return textos, len(bloques)


# =====================================================================================================
# Sonido
# =====================================================================================================
def elemento_de_sonido(nombre, golpe, nota, pista="sfx"):
    """Un elemento de `sonidos` puesto para que el pico del archivo caiga en `golpe`."""
    pico, volumen, _ = SONIDOS[nombre]
    inicio = golpe - pico
    elemento = {"archivo": str(KIT / f"{nombre}.mp3"), "en": cuadro(max(0.0, inicio)), "volumen": volumen,
                "pista": pista, "nota": nota}
    if inicio < 0:
        elemento["desde_fuente"] = round(-inicio, 3)
    return elemento


def golpe_de(sonido):
    """El segundo donde cae el pico de un elemento de `sonidos` del kit."""
    return sonido["en"] + SONIDOS[Path(sonido["archivo"]).stem][0] - sonido.get("desde_fuente", 0.0)


def armar_sonidos(guia, total, planos, claves, cta, titulo, avisos, trazos=(), zooms=()):
    """Los efectos de sonido. `claves` son los (desde, hasta) de las palabras grandes; `trazos`, los segundos
    donde se dibuja un trazo rojo; `zooms`, donde empieza cada zoom de «movimiento»: «mucho»."""
    gancho = guia.get("gancho_hasta")
    clics = guia.get("clics", "muchos")
    if clics not in CLICS_MODOS:
        raise ErrorGuia(f"clics: puede ser {', '.join(CLICS_MODOS)}.")
    aceptados = []      # (golpe, tipo, dato)

    def cabe(golpe, tipo, tope=SFX_MAX_POR_10S):
        for otro, otro_tipo, _ in aceptados:
            if abs(otro - golpe) < SFX_SEPARACION:
                return False
            if otro_tipo == "pop" and otro <= golpe < otro + POP_LIBRE:
                return False
            if {tipo, otro_tipo} == {"pop", "soplido"} and abs(otro - golpe) < POP_LEJOS_DE_SOPLIDO:
                return False
        tiempos = sorted([a[0] for a in aceptados] + [golpe])
        return all(tiempos[i + tope] - tiempos[i] >= 10 for i in range(len(tiempos) - tope))

    def probar(golpe, tipo, dato=None, tope=SFX_MAX_POR_10S):
        if 0 <= golpe < total and cabe(golpe, tipo, tope):
            aceptados.append((golpe, tipo, dato))
            return True
        return False

    # 1. Lo que va siempre: estructura del gancho y clic del llamado a la acción.
    sonidos = []
    if gancho is not None:
        gancho = cuadro(gancho)
        if not 0 < gancho <= total:
            raise ErrorGuia("«gancho_hasta» tiene que caer dentro del video.")
        if clics != "no":
            aceptados.append((0.0, "clic", "gancho-clic"))
        aceptados.append((gancho, "soplido", "gancho-whoosh"))
        dura = SONIDOS["gancho-riser"][2]
        real = sondear(KIT / "gancho-riser.mp3")["duracion"] or dura
        subida = {"archivo": str(KIT / "gancho-riser.mp3"), "en": cuadro(max(0.0, gancho - real)),
                  "volumen": SONIDOS["gancho-riser"][1], "pista": "sfx gancho",
                  "nota": "subida del gancho: termina donde termina el gancho"}
        if real > gancho:
            subida.update(desde_fuente=round(real - gancho, 3), duracion=gancho)
        sonidos.append(subida)
    if cta and clics != "no":
        aceptados.append((cta["desde"], "cta", "cta-clic"))
    # Cada trazo rojo suena con su clic múltiple, con el pico donde se dibuja.
    for en in trazos:
        if not probar(en, "trazo", TRAZO_SONIDO, SFX_MAX_CON_CLICS):
            avisos.append(f"Trazos: el clic del trazo de {es(en, 1)} s no entró (hay otro sonido pegado).")
    # 2. Cascabel con el título.
    if titulo:
        probar(CAMPANA_DEL_TITULO + SONIDOS["navidad-campana"][0], "campana", "navidad-campana")
    # 3. Obturador en los planos de producto; soplido donde empieza un tramo de B-roll o donde la guía lo pide.
    for plano in planos:
        if plano["sonido"] == "producto":
            probar(plano["desde"], "obturador")
    for plano in planos:
        if plano["sonido"] == "entrada" or (plano["abre_tramo"] and plano["sonido"] is None):
            probar(plano["desde"], "soplido", "entrada")
    # 4. Pop en más o menos la mitad de las palabras grandes.
    toca = True
    for desde, _ in claves:
        if toca and probar(desde, "pop"):
            toca = False
        elif not toca:
            toca = True
    # 5. Soplido en uno de cada dos cambios de plano dentro de un tramo.
    cuenta = 0
    for plano in planos:
        cuenta = 0 if plano["abre_tramo"] else cuenta + 1
        if cuenta and cuenta % 2 == 0 and plano["sonido"] is None:
            probar(plano["desde"], "soplido", "cambio")
    # 6. Campana del llamado a la acción, si la guía la pide.
    if cta and (guia.get("cta") or {}).get("campana"):
        probar(cta["desde"] + DING_DEL_CTA, "ding", "campana-ding")
    # 7. Con «clics»: «muchos», un clic corto en cada cambio de plano y en cada palabra grande que quedó muda.
    #    Lo anterior no cambia: estos se suman, con un tope de densidad más alto.
    if clics != "no":
        for inicio in zooms:          # «movimiento»: «mucho»: un clic donde empieza cada zoom
            probar(inicio, "tic", "zoom", SFX_MAX_CON_CLICS)
    if clics == "muchos":
        for plano in planos:
            if plano["sonido"] != "ninguno":
                probar(plano["desde"], "tic", "plano", SFX_MAX_CON_CLICS)
        for desde, _ in claves:
            probar(desde, "tic", "palabra", SFX_MAX_CON_CLICS)

    # Archivos: las variantes se turnan y el mismo archivo no suena dos veces seguidas.
    ultimo_soplido, turnos = None, {"entrada": 0, "cambio": 0, "obturador": 0, "pop": 0}
    notas = {"clic": "clic del segundo 0", "cta": "clic del llamado a la acción", "campana": "cascabel del título",
             "ding": "campana del llamado a la acción", "pop": "pop de palabra grande",
             "obturador": "obturador: plano de producto", "trazo": "clic múltiple: se dibuja un trazo rojo"}
    en_orden = sorted(aceptados, key=lambda a: a[0])
    de_clic = [n for n, a in enumerate(en_orden) if a[1] in ("clic", "cta", "tic")]
    ultimo_clic, turno_de_clic = None, 0
    for n, (golpe, tipo, dato) in enumerate(en_orden):
        if tipo == "tic":
            # Ni igual al clic anterior ni al clic fijo (segundo 0, llamado a la acción) que venga después.
            despues = next((en_orden[m] for m in de_clic if m > n), None)
            prohibidos = {ultimo_clic, despues[2] if despues and despues[1] != "tic" else None}
            while CLICS[turno_de_clic % len(CLICS)] in prohibidos:
                turno_de_clic += 1
            nombre = CLICS[turno_de_clic % len(CLICS)]
            turno_de_clic += 1
            nota = {"plano": "clic: cambio de plano", "zoom": "clic: zoom"}.get(dato, "clic: palabra grande")
        elif tipo in ("obturador", "pop") or dato in ("entrada", "cambio"):
            familia = dato if tipo == "soplido" else tipo
            variantes = {"entrada": SOPLIDOS_DE_ENTRADA, "cambio": SOPLIDOS_DE_CAMBIO, "obturador": OBTURADORES,
                         "pop": POPS}[familia]
            nombre = variantes[turnos[familia] % len(variantes)]
            if nombre == ultimo_soplido:      # las dos familias de soplidos comparten archivos
                turnos[familia] += 1
                nombre = variantes[turnos[familia] % len(variantes)]
            turnos[familia] += 1
            nota = notas.get(tipo) or ("soplido: empieza un tramo de B-roll" if dato == "entrada"
                                       else "soplido: cambio de plano")
        else:
            nombre, nota = dato, notas.get(tipo, "soplido: termina el gancho")
        if tipo == "soplido":
            ultimo_soplido = nombre
        if tipo in ("clic", "cta", "tic"):
            ultimo_clic = nombre
        sonidos.append(elemento_de_sonido(nombre, golpe, nota))

    # Pistas: los que se pisan por su largo van a «sfx 2», «sfx 3»…
    finales = []
    for sonido in sorted((s for s in sonidos if s["pista"] == "sfx"), key=lambda s: s["en"]):
        nombre = Path(sonido["archivo"]).stem
        fin = sonido["en"] + SONIDOS[nombre][2] - sonido.get("desde_fuente", 0.0) + 1 / FPS
        libre = next((i for i, f in enumerate(finales) if f <= sonido["en"]), None)
        if libre is None:
            finales.append(fin)
            libre = len(finales) - 1
        else:
            finales[libre] = fin
        sonido["pista"] = "sfx" if libre == 0 else f"sfx {libre + 1}"
    return sorted(sonidos, key=lambda s: s["en"])


def musica_de(guia, carpeta_guia, avisos):
    m = guia.get("musica")
    if not m:
        return None
    revisar(m, "musica", "musica", ("archivo",))
    ruta = Path(m["archivo"]).expanduser()
    ruta = ruta if ruta.is_absolute() else Path(carpeta_guia) / ruta
    if not ruta.is_file():
        avisos.append(f"Música: no se encontró {ruta}. El plan queda sin música.")
        return None
    return {"archivo": str(ruta), "desde_fuente": m.get("desde_fuente", 0), "volumen": m.get("volumen", MUSICA_VOLUMEN),
            "fundido_entrada": m.get("fundido_entrada", MUSICA_FUNDIDO_ENTRADA),
            "fundido_salida": m.get("fundido_salida", MUSICA_FUNDIDO_SALIDA), "pista": "musica"}


def sumar_lufs(niveles):
    """Sonoridad de varios tramos juntos: [(LUFS, segundos)] -> LUFS (promedio de potencia pesado por duración)."""
    niveles = [(n, d) for n, d in niveles if n is not None and d > 0]
    if not niveles:
        return None
    return 10 * math.log10(sum(d * 10 ** (n / 10) for n, d in niveles) / sum(d for _, d in niveles))


def nivel_de_la_voz(datos, principal, medir):
    """Lo fuerte que suena la voz en la línea final, en LUFS, y de dónde se midió.

    Con la voz en pistas de audio, se mide cada elemento audible con su tramo de origen y se le suma su
    volumen (un volumen 10 son +20 dB). Si no, los clips de la pista principal con su volumen y la ganancia
    del plan."""
    if datos.get("voz_en_audio"):
        elementos, origen = [a for a in datos.get("audios") or [] if a.get("volumen", 1.0) > 0.01], "pistas de audio"
        ganancia_plan = 1.0
    else:
        elementos, origen = datos["cortes"], "pista principal"
        ganancia_plan = (principal or {}).get("volumen", 1.0)
    niveles = []
    for e in elementos:
        if not Path(e["archivo"]).is_file() or e.get("volumen", 1.0) <= 0:
            continue
        medido = medir(e["archivo"], [(e["fuente_desde"], e["fuente_dura"])])
        if medido is not None:
            niveles.append((medido + 20 * math.log10(e.get("volumen", 1.0) * ganancia_plan), e["hasta"] - e["desde"]))
    volumenes = sorted({e.get("volumen", 1.0) for e in elementos})
    return sumar_lufs(niveles), origen, volumenes


def musica_calma(guia, carpeta_guia, datos, principal, total, avisos, medir):
    """La música del modo calmo: fundidos de 2 y 3 s y volumen para que quede ~14 dB bajo la voz.

    Si la guía trae «volumen», se respeta y el informe dice a cuánto queda de la voz."""
    m = guia.get("musica")
    musica = musica_de(dict(guia, musica=dict(m, volumen=m.get("volumen", 1.0))) if m else guia, carpeta_guia, avisos)
    if not musica:
        return None, None
    musica["fundido_entrada"] = m.get("fundido_entrada", CALMO_MUSICA_FUNDIDOS[0])
    musica["fundido_salida"] = m.get("fundido_salida", CALMO_MUSICA_FUNDIDOS[1])
    voz, origen, volumenes = nivel_de_la_voz(datos, principal, medir)
    cancion = medir(musica["archivo"], [(float(musica["desde_fuente"]), total)])
    detalle = {"voz": voz, "origen": origen, "volumenes": volumenes, "cancion": cancion, "pedido": "volumen" in m,
               "tope": False}
    if "volumen" not in m:
        if voz is None or cancion is None:
            musica["volumen"] = MUSICA_VOLUMEN
            avisos.append(f"Música: no se pudo medir la voz o la canción; va a volumen {es(MUSICA_VOLUMEN)}. "
                          f"Ajústala de oído.")
        else:
            volumen = 10 ** ((voz - CALMO_MUSICA_BAJO_LA_VOZ - cancion) / 20)
            if volumen > CALMO_MUSICA_TOPE:
                detalle["tope"] = True
                avisos.append(f"Música: para quedar {es(CALMO_MUSICA_BAJO_LA_VOZ, 0)} dB bajo la voz haría falta "
                              f"volumen {es(volumen)}; queda en {es(CALMO_MUSICA_TOPE)}.")
                volumen = CALMO_MUSICA_TOPE
            musica["volumen"] = round(volumen, 3)
    if voz is not None and cancion is not None:
        detalle["bajo_la_voz"] = voz - (cancion + 20 * math.log10(max(musica["volumen"], 1e-6)))
    return musica, detalle


def sonidos_calmos(guia, total, planos, avisos):
    """Los únicos efectos del modo calmo: un soplido suave en los cambios de tema que marca la guía («temas»),
    a lo sumo uno cada 8 s, y si se pide, una campana bajita al final («campana_final»)."""
    sonidos, golpes = [], []
    campana = guia.get("campana_final")
    if campana not in (None, False) and campana not in CALMO_CAMPANAS:
        raise ErrorGuia(f"campana_final: puede ser {' o '.join(CALMO_CAMPANAS)}.")
    if campana:
        pico, volumen, dura = SONIDOS[campana]
        golpe = max(pico, total - dura + pico)
        elemento = elemento_de_sonido(campana, golpe, "campana bajita al final")
        elemento["volumen"] = round(volumen * CALMO_CAMPANA_VOLUMEN, 3)
        sonidos.append(elemento)
        golpes.append(golpe)
    fundidos = [p["desde"] + CALMO_FUNDIDO / 2 for p in planos if not p["abre_tramo"]]
    for i, t in enumerate(sorted(guia.get("temas") or [], key=lambda t: t.get("desde", 0))):
        revisar(t, "tema", f"temas[{i}]", ("desde", "hasta", "tema"))
        if t["desde"] < 0.5 or t["desde"] >= total:
            continue
        cerca = [f for f in fundidos if abs(f - t["desde"]) <= 1.0]
        golpe = min(cerca, key=lambda f: abs(f - t["desde"])) if cerca else t["desde"]
        if all(abs(golpe - otro) >= CALMO_SOPLIDO_SEPARACION for otro in golpes):
            sonidos.append(elemento_de_sonido(CALMO_SOPLIDO, golpe, f"soplido suave: cambia el tema ({t['tema']})"))
            golpes.append(golpe)
        else:
            avisos.append(f"Sonido: el cambio de tema de {es(t['desde'], 1)} s queda a menos de "
                          f"{es(CALMO_SOPLIDO_SEPARACION, 0)} s de otro efecto; va sin soplido.")
    return sorted(sonidos, key=lambda s: s["en"])


# =====================================================================================================
# Trazos rojos, color y textos que se quitan
# =====================================================================================================
def trazos_de(guia, planos, ventanas_visibles, total, avisos, sonda=sondear):
    """Los trazos rojos dibujados a mano: capas de video con transparencia y los segundos de sus clics.

    Con una lista, cada uno va donde se pide; con «auto», un círculo centrado sobre 2 o 3 planos de B-roll
    cuyo banco habla de logo o detalle. A lo sumo 3 por video, nunca dos a menos de 5 s, nunca mientras se ve
    la cara de quien habla. Devuelve (capas, segundos, detalle)."""
    pedido = guia.get("trazos")
    if pedido in (None, False, []):
        return [], [], []
    if pedido == "auto":
        candidatos = []
        for p in planos:
            if TRAZO_AUTO.search(p.get("busqueda", "")):
                candidatos.append({"en": cuadro(p["desde"] + min(0.5, (p["hasta"] - p["desde"]) / 3)),
                                   "tipo": "circulo", "x": 0.5, "y": 0.5, "escala": 1.0,
                                   "motivo": f"plano de {Path(p['archivo']).name}"})
    elif isinstance(pedido, list):
        candidatos = []
        for i, t in enumerate(pedido):
            revisar(t, "trazo", f"trazos[{i}]", ("en", "tipo"))
            if t["tipo"] not in TRAZOS:
                raise ErrorGuia(f"trazos[{i}]: «tipo» puede ser {' o '.join(TRAZOS)}.")
            candidatos.append({"en": cuadro(float(t["en"])), "tipo": t["tipo"], "x": float(t.get("x", 0.5)),
                               "y": float(t.get("y", 0.5)), "escala": float(t.get("escala", 1.0)),
                               "motivo": "pedido en la guía"})
    else:
        raise ErrorGuia("«trazos» puede ser \"auto\" o una lista de {\"en\", \"tipo\", \"x\", \"y\", \"escala\"}.")
    capas, segundos, detalle = [], [], []
    for t in sorted(candidatos, key=lambda c: c["en"]):
        archivo = OVERLAYS / TRAZOS[t["tipo"]]
        dura = (sonda(archivo)["duracion"] if archivo.is_file() else 0) or TRAZO_DURACION
        desde = cuadro(max(0.0, t["en"] - SONIDOS[TRAZO_SONIDO][0]))
        hasta = cuadro(min(total, desde + dura))
        motivo = None
        if not archivo.is_file():
            motivo = f"no está el archivo {archivo}"
        elif len(capas) >= TRAZO_MAXIMO:
            motivo = f"ya hay {TRAZO_MAXIMO} trazos"
        elif any(abs(t["en"] - otro) < TRAZO_SEPARACION for otro in segundos):
            motivo = f"queda a menos de {es(TRAZO_SEPARACION, 0)} s de otro trazo"
        elif se_cruzan(ventanas_visibles, desde, hasta):
            motivo = "cae mientras se ve la cara de quien habla"
        elif not 0 <= t["en"] < total:
            motivo = "cae fuera del video"
        if motivo:
            avisos.append(f"Trazos: el {t['tipo']} de {es(t['en'], 1)} s no se puso: {motivo}.")
            continue
        x, y = a_capcut(ANCHO * t["x"], ALTO * t["y"])
        capas.append({"archivo": str(archivo), "desde": desde, "hasta": hasta, "ajuste": "encajar",
                      "escala": t["escala"], "x": x, "y": y, "pista": "trazos", "volumen": 0,
                      "nota": f"trazo rojo ({t['tipo']}): {t['motivo']}"})
        segundos.append(t["en"])
        detalle.append({"en": t["en"], "tipo": t["tipo"], "motivo": t["motivo"]})
    if pedido == "auto" and len(capas) < 2:
        avisos.append(f"Trazos: en «auto» se pusieron {len(capas)}; hacen falta más planos del banco que digan "
                      f"«logo» o «detalle» en su «nota», «tema» o «etiquetas».")
    return capas, segundos, detalle


def color_de(guia, calmo):
    """El bloque «color» del plan, o None. En modo calmo va «calido» si la guía no dice otra cosa."""
    pedido = guia.get("color", "calido" if calmo else None)
    if pedido is None:
        return None
    if isinstance(pedido, dict):          # a look of its own: {"look": {param: -1..1}, "compensar", "pistas"}
        look = pedido.get("look")
        if not isinstance(look, dict) or not all(isinstance(v, (int, float)) and -1 <= v <= 1 for v in look.values()):
            raise ErrorGuia("color: un look propio va como {\"look\": {parámetro: valor entre -1 y 1}}.")
        return {"look": dict(look), "compensar": pedido.get("compensar", True),
                "pistas": list(pedido.get("pistas", COLOR_PISTAS))}
    if pedido not in COLOR_LOOKS:
        raise ErrorGuia(f"color: puede ser {', '.join(COLOR_LOOKS)}, un look propio o null.")
    return {"look": dict(COLOR_LOOKS[pedido]), "compensar": True, "pistas": list(COLOR_PISTAS)}


def quitar_textos_de(guia):
    pedido = guia.get("quitar_textos")
    if pedido is None:
        return None
    if not (isinstance(pedido, list) and all(isinstance(t, str) and t for t in pedido)):
        raise ErrorGuia("quitar_textos: es una lista con el contenido exacto de cada texto que se quita.")
    return list(pedido)


# =====================================================================================================
# Voz y zooms
# =====================================================================================================
def medir_lufs(archivo, rangos):
    """Sonoridad integrada (LUFS) de uno o varios rangos (desde, duración) de un archivo. None si no se pudo."""
    if len(rangos) == 1:
        entrada = ["-ss", f"{rangos[0][0]:.4f}", "-t", f"{rangos[0][1]:.4f}", "-i", str(archivo)]
        filtro = "ebur128=framelog=quiet"
    else:
        partes = "+".join(f"between(t,{a:.4f},{a + d:.4f})" for a, d in rangos)
        entrada = ["-i", str(archivo)]
        filtro = f"aselect='{partes}',asetpts=N/SR/TB,ebur128=framelog=quiet"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *entrada, "-vn", "-af", filtro, "-f", "null", "-"],
                       capture_output=True, text=True)
    hallado = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)
    if r.returncode != 0 or not hallado:
        return None
    valor = float(hallado[-1])
    return valor if valor > -69 else None


def volumen_de_la_voz(guia, cortes, avisos, medir=medir_lufs):
    """El bloque `principal` del plan y las filas del informe. La ganancia se elige por toma (archivo)."""
    v = guia.get("voz")
    if v is None or v is False:
        return None, []
    v = {} if v is True else revisar(v, "voz", "voz")
    objetivo, tope = float(v.get("objetivo_lufs", VOZ_OBJETIVO_LUFS)), float(v.get("tope", VOZ_TOPE))
    por_archivo = {}
    for c in cortes:
        por_archivo.setdefault(c["archivo"], []).append((c["fuente_desde"], c["fuente_dura"]))
    nivel_de_toma = {}
    for archivo, rangos in por_archivo.items():
        nivel_de_toma[archivo] = medir(archivo, rangos) if Path(archivo).is_file() else None
        if nivel_de_toma[archivo] is None:
            avisos.append(f"Voz: no se pudo medir «{Path(archivo).name}»"
                          f"{'' if Path(archivo).is_file() else ' (el archivo no está)'}; sus clips quedan con "
                          f"el volumen general.")
    filas = []
    for c in cortes:
        toma = nivel_de_toma[c["archivo"]]
        propio = medir(c["archivo"], [(c["fuente_desde"], c["fuente_dura"])]) if toma is not None else None
        ganancia = None
        if toma is not None:
            ganancia = round(min(tope, 10 ** ((objetivo - toma) / 20)), 1)
        filas.append({"desde": c["desde"], "hasta": c["hasta"], "archivo": Path(c["archivo"]).name, "clip": propio,
                      "toma": toma, "ganancia": ganancia, "corto": c["hasta"] - c["desde"] < VOZ_CLIP_CORTO,
                      "queda": None if toma is None else toma + 20 * math.log10(ganancia),
                      "topada": toma is not None and 10 ** ((objetivo - toma) / 20) > tope})
    medidas = [f for f in filas if f["ganancia"] is not None]
    if not medidas:
        return None, filas
    peso = {}
    for f in medidas:
        peso[f["ganancia"]] = peso.get(f["ganancia"], 0) + f["hasta"] - f["desde"]
    general = max(peso, key=peso.get)
    for f in filas:
        if f["ganancia"] is None:
            f["ganancia"] = general
    tramos = []
    for f in filas:
        if f["ganancia"] == general:
            continue
        if tramos and abs(tramos[-1]["hasta"] - f["desde"]) < 1e-3 and tramos[-1]["volumen"] == f["ganancia"]:
            tramos[-1]["hasta"] = f["hasta"]
        else:
            tramos.append({"desde": f["desde"], "hasta": f["hasta"], "volumen": f["ganancia"]})
    principal = {"volumen": general}
    if tramos:
        principal["tramos"] = tramos
    if any(f["topada"] for f in filas):
        avisos.append(f"Voz: hay clips tan bajos que la ganancia llegó al tope de {es(tope, 1)}; esos clips "
                      f"quedan bajo los {es(objetivo, 0)} LUFS (ver la tabla de la voz).")
    return principal, filas


def zooms_de(guia, cortes, planos, ventanas, avisos):
    zooms, detalle, usados = [], [], set()
    tapado = [(p["desde"], p["hasta"]) for p in planos]
    for i, z in enumerate(guia.get("zooms_cara") or []):
        z = {"en": z} if isinstance(z, (int, float)) else revisar(z, "zoom", f"zooms_cara[{i}]", ("en",))
        en, escala = float(z["en"]), float(z.get("escala", ZOOM_ESCALA))
        corte = next((n for n, c in enumerate(cortes) if c["desde"] <= en < c["hasta"]), None)
        if corte is None:
            avisos.append(f"Zoom: el segundo {es(en, 1)} no cae sobre ningún clip de la pista principal. No se puso.")
            continue
        c = cortes[corte]
        if corte in usados:
            avisos.append(f"Zoom: el segundo {es(en, 1)} cae en un clip que ya tiene zoom "
                          f"({es(c['desde'])}–{es(c['hasta'])} s). No se repitió.")
            continue
        if c["hasta"] - c["desde"] < 4 / FPS:
            avisos.append(f"Zoom: el clip de {es(c['desde'])} s es demasiado corto para un zoom. No se puso.")
            continue
        usados.add(corte)
        if se_cruzan(tapado, en, en + 1 / FPS):
            avisos.append(f"Zoom: en el segundo {es(en, 1)} hay B-roll encima; el zoom no se va a ver ahí. "
                          f"Agrega una ventana de «principal» en ese momento.")
        elif not se_cruzan(ventanas, en, en + 1 / FPS):
            avisos.append(f"Zoom: el segundo {es(en, 1)} no está dentro de una ventana de «principal»; se ve solo "
                          f"porque ahí no cayó B-roll.")
        # Un cuadro adentro de cada borde, para que el zoom no roce el clip vecino.
        zooms.append({"desde": cuadro(c["desde"] + 1 / FPS), "hasta": cuadro(c["hasta"] - 1 / FPS),
                      "escala_desde": 1.0, "escala_hasta": escala})
        detalle.append({"en": en, "desde": c["desde"], "hasta": c["hasta"], "escala": escala})
    return zooms, detalle


def zooms_de_movimiento(cortes, planos, ventanas, ya_con_zoom):
    """«movimiento»: «mucho»: un zoom en cada clip de la pista principal que se ve (dentro de una ventana de
    «principal» y no tapado entero por el B-roll) y dura al menos 1 s. Se turnan hacia adentro (1,00 a 1,12,
    1,15 o 1,18) y hacia afuera (1,15 a 1,00). Devuelve (zooms, detalle)."""
    tapado = unir([(p["desde"], p["hasta"]) for p in planos])
    zooms, detalle = [], []
    for c in cortes:
        largo = c["hasta"] - c["desde"]
        if largo < ZOOM_MUCHO_MINIMO - 1e-6 or (c["desde"], c["hasta"]) in ya_con_zoom:
            continue
        visible = complemento(tapado, c["hasta"])
        if not se_cruzan(ventanas, c["desde"], c["hasta"]) or not se_cruzan(visible, c["desde"], c["hasta"]):
            continue
        if len(zooms) % 2 == 0:
            desde, hasta = 1.0, ZOOM_MUCHO_ESCALAS[(len(zooms) // 2) % len(ZOOM_MUCHO_ESCALAS)]
        else:
            desde, hasta = ZOOM_MUCHO_AFUERA, 1.0
        zooms.append({"desde": cuadro(c["desde"] + 1 / FPS), "hasta": cuadro(c["hasta"] - 1 / FPS),
                      "escala_desde": desde, "escala_hasta": hasta})
        detalle.append({"en": c["desde"], "desde": c["desde"], "hasta": c["hasta"], "escala": hasta,
                        "escala_desde": desde, "sentido": "adentro" if hasta > desde else "afuera"})
    return zooms, detalle


def flashes_de(guia, cortes, planos, ventanas, total, sonidos, avisos):
    """Los flashes del plan y su detalle para el informe.

    En «auto»: uno al entrar a cada tramo de B-roll, otro al volver al video principal y otro donde se tocan,
    a la vista y dentro de una ventana de «principal», dos clips de tomas distintas. Como transición si hay
    un corte de la pista principal a la vista a 2 cuadros o menos; si no, como tarjeta blanca.
    """
    pedido = guia.get("flashes", "auto")
    if pedido in ("no", False, None):
        return [], []
    if pedido != "auto" and not (isinstance(pedido, list)
                                 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in pedido)):
        raise ErrorGuia("«flashes» puede ser \"auto\", \"no\" o una lista de segundos.")
    tapado = [(p["desde"], p["hasta"]) for p in planos]

    def cubierto(momento):
        return any(a <= momento < b for a, b in tapado)

    # Cortes de la pista principal que se ven de los dos lados; se anota si además cambia la toma.
    a_la_vista = [(a["hasta"], a["archivo"] != b["archivo"]) for a, b in zip(cortes, cortes[1:])
                  if abs(a["hasta"] - b["desde"]) < 1e-3
                  and not cubierto(a["hasta"] - 0.02) and not cubierto(a["hasta"] + 0.02)]
    if pedido == "auto":
        tramos = []
        for plano in planos:
            if plano["abre_tramo"]:
                tramos.append([plano["desde"], plano["hasta"]])
            else:
                tramos[-1][1] = plano["hasta"]
        por_largo = sorted(tramos, key=lambda t: t[0] - t[1])     # los tramos más largos primero
        candidatos = [(a, "entra el B-roll") for a, _ in por_largo]
        candidatos += [(b, "vuelve el video principal") for _, b in por_largo if b < total - FLASH_DURACION]
        candidatos += [(t, "cambia la toma del video principal") for t, cambia_toma in a_la_vista
                       if cambia_toma and any(a <= t <= b for a, b in ventanas)]
        elegidos = []
        for momento, motivo in candidatos:
            if all(abs(momento - otro) >= FLASH_SEPARACION for otro, _ in elegidos):
                elegidos.append((momento, motivo))
    else:
        elegidos = []
        for momento in pedido:
            if not 0 <= momento < total:
                avisos.append(f"Flash: el segundo {es(momento, 1)} cae fuera del video. No se puso.")
                continue
            elegidos.append((momento, "pedido en la guía"))
    golpes = [golpe_de(s) for s in sonidos if Path(s["archivo"]).stem != "gancho-riser"]
    flashes, detalle = [], []
    for momento, motivo in sorted(elegidos):
        en_corte = any(abs(momento - t) <= FLASH_CERCA_DE_CORTE + 1e-6 for t, _ in a_la_vista)
        if en_corte:
            flash = {"en": momento, "modo": "transicion", "nota": motivo}
        else:
            flash = {"en": momento, "modo": "capa", "duracion": FLASH_DURACION, "opacidad": FLASH_OPACIDAD,
                     "pista": "flashes", "nota": motivo}
        flashes.append(flash)
        detalle.append({"en": momento, "modo": flash["modo"], "motivo": motivo,
                        "sobre_broll": cubierto(momento + 0.02),
                        "con_sonido": any(abs(g - momento) <= 1.5 / FPS for g in golpes)})
    return flashes, detalle


# =====================================================================================================
# Todo junto
# =====================================================================================================
def intersecar(a, b):
    """Los tramos comunes de dos listas de intervalos."""
    salida = []
    for x, y in unir(a):
        for p, q in unir(b):
            if min(y, q) - max(x, p) > 1e-6:
                salida.append((max(x, p), min(y, q)))
    return unir(salida)


def opcion(guia, clave, valores, defecto):
    valor = guia.get(clave, defecto)
    if valor not in valores:
        raise ErrorGuia(f"{clave}: puede ser {', '.join(valores)}.")
    return valor


def armar(datos, guia, carpeta_guia, medir=medir_lufs, sonda=sondear):
    """(plan, informe). `informe` es un diccionario con las cifras y los avisos."""
    revisar(guia, "guia", "guía")
    palabras, cortes, total = datos["palabras"], datos["cortes"], float(datos["duracion"])
    if not palabras:
        raise ErrorGuia("palabras.json no trae palabras: no hay con qué armar los subtítulos.")
    avisos = []
    cara = dict(ZONA_CARA, **{k: v for k, v in revisar(guia.get("cara") or {}, "cara", "cara").items() if k != "nota"})
    semilla = guia.get("semilla", 7)
    estilo = opcion(guia, "estilo", ESTILOS, "normal")
    calmo = estilo == "calmo"
    movimiento = opcion(guia, "movimiento", MOVIMIENTOS, "normal")
    claves_estilo = opcion(guia, "claves_estilo", CLAVES_ESTILOS, CLAVES_ESTILOS[0])
    if calmo:
        for clave, ignorado in (("movimiento", "mucho"), ("clics", None), ("flashes", None), ("trazos", None),
                                ("gancho_hasta", None), ("claves_estilo", None)):
            if clave in guia and (ignorado is None or guia[clave] == ignorado) and guia[clave] not in ("no", "normal"):
                avisos.append(f"Modo calmo: «{clave}» no se usa (sin clics, flashes, trazos, gancho ni movimiento "
                              f"extra; las palabras grandes van en serif blanca).")
        movimiento = "normal"

    if calmo:
        planos, broll = planificar_broll_calmo(guia, palabras, cortes, total, bool(datos.get("voz_en_audio")),
                                               Path(carpeta_guia), avisos, sonda)
    else:
        planos, broll = planificar_broll(guia, palabras, total, Path(carpeta_guia), avisos, sonda)
    con_imagen = unir([(c["desde"], c["hasta"]) for c in cortes]) or [(0.0, total)]
    visible = intersecar(complemento([(p["desde"], p["hasta"]) for p in planos], total), con_imagen)
    lienzo = Lienzo(cara, visible)
    fuentes = fuentes_de(guia, carpeta_guia, avisos, claves_estilo, calmo)
    modo_sub = opcion(guia, "subtitulos", SUB_MODOS, "abajo")
    if calmo and modo_sub != "abajo":
        avisos.append("Modo calmo: los subtítulos van abajo y quietos; no se usó «subtitulos»: «dispersos».")
        modo_sub = "abajo"
    franja = franja_de_subtitulos(lienzo, fuentes["subtitulos"], CALMO_SUB_TAMANO if calmo else SUB_ABAJO_TAMANO)
    if modo_sub == "abajo":      # la franja de abajo queda reservada: nada más cae ahí
        lienzo.ocupar(franja, 0, total)
    titulo = poner_titulo(guia, lienzo, total, fuentes["titulo"], avisos, con_brillo=not calmo)
    cta = poner_cta(guia, lienzo, total, fuentes["cta"], avisos, franja)
    grandes, tapadas, claves_puestas = poner_claves(guia, palabras, lienzo, total, fuentes, avisos,
                                                    "calmo" if calmo else claves_estilo,
                                                    CALMO_CLAVES_MAXIMO if calmo else None)
    if modo_sub == "abajo":
        evitar = {"desde": cta["desde"], "hasta": cta["hasta"], "rect": rect_de_texto(cta)} if cta else None
        chicos, bloques, palabras_chicas = poner_subtitulos_abajo(palabras, tapadas, lienzo, total,
                                                                  fuentes["subtitulos"], avisos, calmo, evitar)
    else:
        chicos, bloques = poner_subtitulos(palabras, tapadas, lienzo, total, semilla, fuentes["subtitulos"], avisos)
        palabras_chicas = len(chicos)
    if calmo:
        capas_trazos, segundos_trazos, detalle_trazos = [], [], []
    else:
        capas_trazos, segundos_trazos, detalle_trazos = trazos_de(guia, planos, visible, total, avisos, sonda)
    principal, voz = volumen_de_la_voz(guia, cortes, avisos, medir)
    zooms, detalle_zooms = zooms_de(guia, cortes, planos, broll["ventanas"], avisos)
    if movimiento == "mucho":
        mas, detalle_mas = zooms_de_movimiento(cortes, planos, broll["ventanas"],
                                               {(z["desde"], z["hasta"]) for z in detalle_zooms})
        zooms = sorted(zooms + mas, key=lambda z: z["desde"])
        detalle_zooms = sorted(detalle_zooms + detalle_mas, key=lambda z: z["desde"])
    detalle_musica = None
    if calmo:
        sonidos = sonidos_calmos(guia, total, planos, avisos)
        musica, detalle_musica = musica_calma(guia, carpeta_guia, datos, principal, total, avisos, medir)
        flashes, detalle_flashes = [], []
    else:
        sonidos = armar_sonidos(guia, total, planos, [(c["desde"], c["hasta"]) for c in claves_puestas], cta, titulo,
                                avisos, segundos_trazos, [z["desde"] for z in zooms] if movimiento == "mucho" else ())
        musica = musica_de(guia, carpeta_guia, avisos)
        flashes, detalle_flashes = flashes_de(guia, cortes, planos, broll["ventanas"], total, sonidos, avisos)
        if not guia.get("cta"):
            avisos.append("La guía no trae llamado a la acción («cta»); el brief lo pide siempre.")
        if guia.get("gancho_hasta") is None:
            avisos.append("La guía no trae «gancho_hasta»: no se puso el clic, la subida ni el soplido del gancho.")

    # Recorte y velocidad de la pista principal: vienen de palabras.json, que ya trae todo en tiempo final.
    recorte = datos.get("principal") or {}
    if not isinstance(recorte, dict):
        raise ErrorGuia("palabras.json: «principal» tiene que ser un objeto con «desde», «hasta» y «velocidad» "
                        "o «velocidades».")
    recorte = {clave: recorte[clave] for clave in ("desde", "hasta", "velocidad", "velocidades")
               if recorte.get(clave) is not None}
    if "velocidades" in recorte:
        velocidades = recorte["velocidades"]
        if not (isinstance(velocidades, list) and len(velocidades) == len(cortes)
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in velocidades)):
            raise ErrorGuia(f"palabras.json: «principal.velocidades» lleva un número por clip de la pista principal "
                            f"({len(cortes)}).")
    plan = {"nota": f"Plan armado por armar_plan.py para {datos.get('borrador', '?')} · {datos.get('linea', '?')}."}
    if principal or recorte:
        plan["principal"] = {**recorte, **(principal or {})}
    plan["textos"] = [t for t in (titulo, cta) if t] + grandes + chicos
    plan["capas"] = capas_de(planos, movimiento) + capas_trazos
    plan["flashes"] = flashes
    plan["sonidos"] = sonidos
    if musica:
        plan["musica"] = musica
    plan["zooms"] = zooms
    color = color_de(guia, calmo)
    if color:
        plan["color"] = color
    quitar = quitar_textos_de(guia)
    if quitar is not None:
        plan["quitar_textos"] = quitar

    informe = {"borrador": datos.get("borrador", "?"), "linea": datos.get("linea", "?"), "total": total,
               "broll": broll, "planos": planos, "cortes": cortes, "bloques": bloques, "palabras": len(palabras),
               "tapadas": len(tapadas), "claves": len(grandes), "chicos": palabras_chicas, "titulo": titulo, "cta": cta,
               "modo_sub": modo_sub, "clics": "no" if calmo else guia.get("clics", "muchos"), "recorte": recorte,
               "sonidos": sonidos, "musica": musica, "voz": voz, "principal": principal, "zooms": detalle_zooms,
               "flashes": detalle_flashes, "fuentes": fuentes,
               "tamanos_sub": sorted({t["tamano"] for t in chicos}),
               "gancho": None if calmo else guia.get("gancho_hasta"), "avisos": avisos,
               "claves_puestas": claves_puestas, "claves_pedidas": len(guia.get("claves") or []),
               "estilo": estilo, "movimiento": movimiento, "claves_estilo": "calmo" if calmo else claves_estilo,
               "color": guia.get("color", "calido" if calmo else None), "trazos": detalle_trazos,
               "quitar_textos": quitar or [], "musica_calma": detalle_musica,
               "voz_en_audio": bool(datos.get("voz_en_audio"))}
    return plan, informe


# =====================================================================================================
# Informe
# =====================================================================================================
def efectos_por_10s(sonidos, total):
    """(promedio por cada 10 s, máximo en una ventana de 10 s). La subida del gancho no cuenta como golpe."""
    golpes = sorted(golpe_de(s) for s in sonidos if Path(s["archivo"]).stem != "gancho-riser")
    if not golpes:
        return 0.0, 0
    maximo = max(sum(1 for g in golpes if a <= g < a + 10) for a in golpes)
    return len(golpes) / total * 10, maximo


def cambios_de_imagen(informe):
    """El tramo más largo sin que cambie la imagen (cortes del video principal que se ven y planos de B-roll)."""
    planos = [(p["desde"], p["hasta"]) for p in informe["planos"]]
    momentos = {0.0, informe["total"]}
    for a, b in planos:
        momentos |= {a, b}

    def tapado(momento):
        return any(a <= momento < b for a, b in planos)

    for c in informe["cortes"]:   # un corte del video principal cuenta si no queda tapado de los dos lados
        if not (tapado(c["desde"] - 0.02) and tapado(c["desde"] + 0.02)):
            momentos.add(c["desde"])
    orden = sorted(momentos)
    return max(b - a for a, b in zip(orden, orden[1:]))


def lista_de_control(informe):
    """Los 12 puntos del brief: (texto, veredicto, número que lo respalda)."""
    total, planos, sonidos = informe["total"], informe["planos"], informe["sonidos"]
    nombres = [Path(s["archivo"]).stem for s in sonidos]
    titulo, cta, broll = informe["titulo"], informe["cta"], informe["broll"]
    largos = [p["hasta"] - p["desde"] for p in planos]
    promedio, maximo = efectos_por_10s(sonidos, total)
    filas = [("cumple" if total <= 60 else "no cumple", f"dura {es(total, 1)} s")]
    if titulo:
        emoji = any(ord(letra) >= 0x2190 for letra in titulo["texto"])
        filas.append(("cumple" if titulo.get("efecto") and emoji else "a revisar a mano",
                      f"título a tamaño {es(titulo['tamano'], 1)} con efecto «{titulo.get('efecto')}» desde 0 s hasta "
                      f"{es(titulo['hasta'], 1)} s; emoji: {'sí' if emoji else 'no'}"))
    else:
        filas.append(("no cumple", "la guía no trae título"))
    if informe["gancho"] is not None:
        subida = next(s for s in sonidos if Path(s["archivo"]).stem == "gancho-riser")
        fin = subida["en"] + subida.get("duracion", SONIDOS["gancho-riser"][2])
        soplido = next(golpe_de(s) for s in sonidos if Path(s["archivo"]).stem == "gancho-whoosh")
        hay_clic = any(Path(s["archivo"]).stem == "gancho-clic" and golpe_de(s) < 0.1 for s in sonidos)
        filas.append(("cumple" if hay_clic else "no cumple",
                      ("clic en 0 s" if hay_clic else "sin clic en 0 s («clics»: «no»)")
                      + f"; subida de {es(subida['en'], 1)} a {es(fin, 1)} s; soplido en {es(soplido, 1)} s "
                        f"(el gancho termina en {es(informe['gancho'], 1)} s)"))
    else:
        filas.append(("no cumple", "la guía no trae «gancho_hasta»"))
    campanas = [s for s in sonidos if "campana" in Path(s["archivo"]).stem]
    filas.append(("a revisar a mano",
                  f"{len(campanas)} campana(s), la primera en "
                  f"{es(campanas[0]['en'], 1) + ' s' if campanas else '—'}; título desde 0 s; paleta roja, verde y "
                  f"dorada en {informe['claves']} palabras grandes. Si recarga o no, se ve en CapCut"))
    if planos:
        quieto = cambios_de_imagen(informe)
        filas.append(("cumple" if max(largos) <= 1.5 and quieto <= 1.5 else
                      "a revisar a mano" if max(largos) <= 1.5 else "no cumple",
                      f"plano de B-roll más largo: {es(max(largos))} s; tramo más largo sin cambio de imagen: "
                      f"{es(quieto, 1)} s (ahí manda el corte del video principal)"))
        filas.append(("a revisar a mano", f"{len(planos)} planos de {len({p['archivo'] for p in planos})} archivos; "
                                          f"que sea ropa en uso depende del banco de la guía"))
    else:
        filas.append(("no cumple", "no hay planos de B-roll"))
        filas.append(("no cumple", "no hay planos de B-roll"))
    golpes = [golpe_de(s) for s in sonidos if Path(s["archivo"]).stem != "gancho-riser"]
    con_sonido = sum(1 for p in planos if any(abs(g - p["desde"]) <= 0.1 for g in golpes))
    tope = SFX_MAX_CON_CLICS if informe["clics"] == "muchos" else SFX_MAX_POR_10S
    filas.append(("a revisar a mano",
                  f"{con_sonido} de {len(planos)} planos entran con sonido; {es(promedio, 1)} efectos cada 10 s en "
                  f"promedio y {maximo} como máximo en 10 s (tope {tope}; «clics»: «{informe['clics']}»). Que no "
                  f"tapen la voz se oye en CapCut"))
    filas.append(("a revisar a mano" if informe["zooms"] else "no cumple",
                  f"{len(informe['zooms'])} zoom(s) sobre clips enteros de la pista principal" if informe["zooms"]
                  else "la guía no trae «zooms_cara»"))
    dibujadas = informe["chicos"] + informe["tapadas"]
    filas.append(("cumple" if dibujadas == informe["palabras"] and informe["claves"] else "a revisar a mano",
                  f"{dibujadas} de {informe['palabras']} palabras en pantalla en el momento en que se dicen "
                  f"({informe['chicos']} chicas en {informe['bloques']} "
                  f"{'grupos abajo' if informe['modo_sub'] == 'abajo' else 'bloques dispersos'} y "
                  f"{informe['tapadas']} dentro de "
                  f"{informe['claves']} palabras grandes)"))
    if cta:
        clic = next((golpe_de(s) for s in sonidos if Path(s["archivo"]).stem == "cta-clic"), None)
        filas.append(("cumple" if clic is not None else "no cumple",
                      f"«{cta['texto']}» de {es(cta['desde'], 1)} a {es(cta['hasta'], 1)} s; clic en "
                      f"{es(clic, 2) if clic is not None else '—'} s"))
    else:
        filas.append(("no cumple", "la guía no trae «cta»"))
    medidas = [f for f in informe["voz"] if f["toma"] is not None]
    if medidas:
        quedan = [f["queda"] for f in medidas]
        filas.append(("a revisar a mano",
                      f"voz medida entre {es(min(f['toma'] for f in medidas), 1)} y "
                      f"{es(max(f['toma'] for f in medidas), 1)} LUFS; con la ganancia queda entre "
                      f"{es(min(quedan), 1)} y {es(max(quedan), 1)} LUFS. El ruido y la mejora de voz se oyen en CapCut"))
    else:
        filas.append(("a revisar a mano", "la voz no se midió (la guía no trae «voz» o faltan los archivos)"))
    filas.append(("a revisar a mano",
                  f"B-roll en el {es(100 * broll['logrado'] / total, 0)} % del video ({len(planos)} planos); que "
                  f"muestren el producto depende del banco"))
    if informe.get("estilo") == "calmo":     # video personal y calmo: sin gancho, clics, flashes ni planos cortos
        filas = [("no aplica: modo calmo", "ver «Modo calmo»") if n in CALMO_NO_APLICA else fila
                 for n, fila in enumerate(filas)]
    return [(texto, veredicto, numero) for texto, (veredicto, numero) in zip(CHECKLIST, filas)]


def clics_por_10s(sonidos, total):
    """Cuántos clics cortos (texto-tic, gancho-clic, cta-clic) suenan cada 10 s, en promedio."""
    return sum(1 for s in sonidos if Path(s["archivo"]).stem in CLICS) / total * 10 if total else 0.0


def cifras_nuevas(informe, plan):
    """Líneas de cifras del estilo, el color, los trazos y los textos que se quitan."""
    lineas = [f"- Estilo: «{informe.get('estilo', 'normal')}»; palabras grandes: «{informe.get('claves_estilo')}»; "
              f"movimiento: «{informe.get('movimiento', 'normal')}»."]
    color = informe.get("color")
    lineas.append("- Color: " + (f"«{color}» ({', '.join(f'{k} {es(v, 3)}' for k, v in plan['color']['look'].items())}; "
                                 f"compensar, sobre {' y '.join(plan['color']['pistas'])})."
                                 if plan.get("color") else "sin ajuste (la guía no pide «color»)."))
    trazos = informe.get("trazos") or []
    lineas.append(f"- Trazos rojos: {len(trazos)}"
                  + (" (" + ", ".join(f"{t['tipo']} en {es(t['en'], 1)} s" for t in trazos) + ")" if trazos else "")
                  + ".")
    if informe.get("quitar_textos"):
        lineas.append(f"- Textos del borrador que se quitan: {len(informe['quitar_textos'])} "
                      f"({', '.join('«' + t + '»' for t in informe['quitar_textos'])}).")
    return lineas


def seccion_movimiento(informe, plan):
    zooms = informe["zooms"]
    por_tipo = {}
    for p in informe["planos"]:
        por_tipo[p.get("movimiento", "empuje")] = por_tipo.get(p.get("movimiento", "empuje"), 0) + 1
    adentro = sum(1 for z in zooms if z.get("sentido", "adentro") == "adentro")
    return ["## Movimiento", "",
            f"- Zooms sobre quien habla: {len(zooms)} ({adentro} hacia adentro, {len(zooms) - adentro} hacia afuera), "
            f"cada uno sobre un clip entero de la pista principal.",
            "- Movimiento de los planos de B-roll: " + (", ".join(f"{n} «{t}»" for t, n in sorted(por_tipo.items()))
                                                       or "ninguno") + ". Nunca el mismo dos veces seguidas. El paneo "
            "lateral no va todavía: `capas_capcut.py` no tiene `x_hasta` ni `y_hasta`.",
            f"- Clics: {es(clics_por_10s(plan['sonidos'], informe['total']), 1)} cada 10 s en promedio.", ""]


def seccion_calma(informe, plan):
    total, planos = informe["total"], informe["planos"]
    largos = [p["hasta"] - p["desde"] for p in planos]
    fundidos = sum(1 for p in planos if not p["abre_tramo"])
    promedio, maximo = efectos_por_10s(plan["sonidos"], total)
    lineas = ["## Modo calmo", "",
              f"- Voz: {'en pistas de audio (voz en off)' if informe.get('voz_en_audio') else 'en la pista principal'}.",
              f"- Planos: {len(planos)}" + (f", de {es(min(largos))} a {es(max(largos))} s ({es(sum(largos) / len(largos))} "
                                             f"en promedio): " + ", ".join(es(l) for l in largos) if planos else "")
              + ". Acercamiento lento de 1,00 a 1,06 en cada uno; ningún plano se repite.",
              f"- Fundidos encadenados: {fundidos}, de {es(CALMO_FUNDIDO, 1)} s (el plano de la pista «broll 2» lleva el "
              f"fundido, porque CapCut dibuja encima la pista de más arriba).",
              f"- Cobertura: B-roll en el {es(100 * informe['broll']['logrado'] / total, 1)} % del video "
              f"({es(informe['broll']['logrado'], 1)} s); el resto es la ventana de quien habla.",
              f"- Efectos: {len(plan['sonidos'])} ({es(promedio, 2)} cada 10 s en promedio; {maximo} como máximo en "
              f"10 s). Sin clics, pops, obturadores, flashes ni subidas."]
    m = informe.get("musica_calma")
    if plan.get("musica") and m:
        musica = plan["musica"]
        voz = "sin medir" if m["voz"] is None else f"{es(m['voz'], 1)} LUFS ({m['origen']}"
        if m["voz"] is not None:
            voz += (f", con volúmenes {', '.join(f'{v:g}' for v in m['volumenes'])} de CapCut; un volumen 10 son +20 dB)"
                    if m["volumenes"] else ")")
        lineas += [f"- Música: {Path(musica['archivo']).name} desde {es(float(musica['desde_fuente']), 1)} s, volumen "
                   f"{es(musica['volumen'], 3)} ({'pedido en la guía' if m['pedido'] else 'calculado'}), fundido de "
                   f"entrada de {es(musica['fundido_entrada'], 1)} s y de salida de {es(musica['fundido_salida'], 1)} s.",
                   f"- Nivel: voz {voz}; canción {'sin medir' if m['cancion'] is None else es(m['cancion'], 1) + ' LUFS'}"
                   + (f"; la música queda {es(m['bajo_la_voz'], 1)} dB bajo la voz (se busca "
                      f"{es(CALMO_MUSICA_BAJO_LA_VOZ, 0)})." if "bajo_la_voz" in m else "."),
                   "- **La herramienta no puede subir la música hacia el final**: `capas_capcut.py` solo pone un "
                   "volumen y los fundidos, sin fotogramas clave de volumen. Si se quiere esa subida, se hace en CapCut."]
    else:
        lineas.append("- Música: ninguna (la guía no trae «musica» o no se encontró).")
    return lineas + [""]


def escribir_informe(informe, plan):
    total, broll, planos = informe["total"], informe["broll"], informe["planos"]
    largos = [p["hasta"] - p["desde"] for p in planos]
    promedio, maximo = efectos_por_10s(informe["sonidos"], total)
    pistas = sorted({t["pista"] for t in plan["textos"]})
    lineas = [f"# Informe del plan · {informe['borrador']} · {informe['linea']}", "",
              "Lo escribe `armar_plan.py`. Las medidas de los textos son estimaciones, no lo que dibuja CapCut.", "",
              "## Cifras", "",
              f"- Duración: {es(total, 1)} s.",
              f"- **B-roll: {es(100 * broll['logrado'] / total, 1)} %** ({es(broll['logrado'], 1)} s) · video "
              f"principal: {es(100 - 100 * broll['logrado'] / total, 1)} % ({es(total - broll['logrado'], 1)} s). "
              f"Objetivo de B-roll: {es(100 * broll['objetivo'], 0)} %.",
              f"- Planos de B-roll: {len(planos)}"
              + (f", de {es(sum(largos) / len(largos))} s en promedio (entre {es(min(largos))} y {es(max(largos))} s)"
                 if planos else "")
              + f". Banco: {broll['planos_del_banco']} planos; {broll['repetidos']} uso(s) repetido(s).",
              f"- Efectos de sonido: {len(informe['sonidos'])} ({es(promedio, 1)} cada 10 s en promedio; "
              f"{maximo} como máximo en una ventana de 10 s). La subida del gancho no se cuenta como golpe.",
              f"- Textos: {len(plan['textos'])} ({informe['chicos']} palabras chicas en {informe['bloques']} "
              f"{'grupos quietos abajo' if informe['modo_sub'] == 'abajo' else 'bloques dispersos'}, "
              f"{informe['claves']} palabras grandes de {informe['claves_pedidas']} pedidas"
              f"{', título' if informe['titulo'] else ''}{', llamado a la acción' if informe['cta'] else ''}) en "
              f"{len(pistas)} pistas de texto.",
              "- Música: " + (f"{Path(informe['musica']['archivo']).name} a volumen {es(informe['musica']['volumen'])}."
                              if informe["musica"] else "sin música (la guía no la pide)."),
              f"- Zooms: {len(informe['zooms'])}.",
              "- Pista principal: " + (", ".join(f"{clave} " + (" / ".join(es(v) for v in valor)
                                                                 if isinstance(valor, list) else es(valor))
                                                 for clave, valor in informe["recorte"].items())
                                       + " (de palabras.json; todos los tiempos de este plan van en tiempo final)."
                                       if informe["recorte"] else "sin recorte ni cambio de velocidad."),
              f"- Flashes: {len(informe['flashes'])} "
              f"({sum(1 for f in informe['flashes'] if f['modo'] == 'transicion')} como transición «Flash blanco» y "
              f"{sum(1 for f in informe['flashes'] if f['modo'] == 'capa')} como tarjeta blanca)."]
    lineas += cifras_nuevas(informe, plan) + [""]
    if informe.get("estilo") == "calmo":
        lineas += seccion_calma(informe, plan)
    if informe.get("movimiento") == "mucho":
        lineas += seccion_movimiento(informe, plan)
    if broll["falta"] > 0.05:
        lineas += [f"**Al banco le faltan {es(broll['falta'], 1)} s de planos.**", ""]

    fuentes = informe["fuentes"]
    usadas = sorted({Path(f).name for f in [fuentes["subtitulos"], fuentes["titulo"], fuentes["cta"]]
                     + fuentes["claves"] if f})
    lineas += ["## Qué mirar primero al abrir la copia", ""]
    if usadas:
        lineas += [
            f"1. **Las fuentes propias ({', '.join(usadas)}).** Es la primera vez que un plan lleva la clave "
            "`fuente`. `capas_capcut.py` copia cada archivo dentro de la copia, en `assets/capas/`, y escribe esa "
            "ruta absoluta en el `font_path` del texto y en el `font.path` de cada estilo, sin identificador de "
            "fuente de CapCut. Según `references/herramientas.md`, una fuente propia nunca estuvo en una copia abierta en CapCut: "
            "hay que ver que la cargue. Si no la carga, mostrará su fuente por defecto y los anchos de abajo no valen.",
            "2. **El tamaño real de esas fuentes.** Los anchos salen de las medidas de cada archivo, con la escala "
            f"medida para la fuente de CapCut ({es(PX_POR_TAMANO, 1)} px de cuadratín por punto). Si CapCut escala "
            "las fuentes propias de otra forma (por alto de línea y no por cuadratín), las palabras grandes se verán "
            "más chicas o más grandes que lo buscado, y los subtítulos más juntos o más separados.",
            (f"3. **Los fundidos entre planos** (`fundido_entrada` y `fundido_salida` de `capas`): que "
             f"`capas_capcut.py` los aplique y que se vean como un fundido encadenado."
             if informe.get("estilo") == "calmo" else
             f"3. **Los flashes.** {FLASH_ADVERTENCIA[0].upper() + FLASH_ADVERTENCIA[1:]}."),
            "4. El volumen de la voz sobre clips con mejora de voz, y el brillo del título.", ""]
    else:
        lineas += ["1. Ningún texto lleva fuente propia: los archivos no estaban (ver los avisos).",
                   f"2. **Los flashes.** {FLASH_ADVERTENCIA[0].upper() + FLASH_ADVERTENCIA[1:]}.", ""]

    lineas += ["## Palabras grandes", ""]
    if informe["claves_puestas"]:
        ancho_seguro = zona_segura()[2] - zona_segura()[0]
        lineas += [f"Todas derechas, centradas y sin brillo. El tamaño se calcula para que el ancho quede entre el "
                   f"{es(100 * CLAVE_ANCHO[0], 0)} % y el {es(100 * CLAVE_ANCHO[2], 0)} % del ancho seguro "
                   f"({es(ancho_seguro, 0)} px), sin pasar del {es(100 * CLAVE_ALTO_MAXIMO, 0)} % del alto del cuadro.", "",
                   "| En | Texto | Voz | Fuente | Tamaño | Ancho | Del ancho seguro | Líneas | Sobre | En pantalla |",
                   "|---|---|---|---|---|---|---|---|---|---|"]
        for c in informe["claves_puestas"]:
            texto = c["texto"].replace("\n", " / ")
            lineas.append(f"| {es(c['desde'])} s | {texto} | {c['voz']} ({CLAVE_VOCES[c['voz']]['nombre']}) | "
                          f"{c['fuente']} | {es(c['tamano'], 1)} | {es(c['ancho'], 0)} px | {es(100 * c['parte'], 0)} % | "
                          f"{c['texto'].count(chr(10)) + 1} | {c['sobre']} | {es(c['hasta'] - c['desde'], 1)} s |")
        lineas.append("")
    else:
        lineas += ["Ninguna.", ""]
    if informe["tamanos_sub"]:
        lineas += [f"Subtítulos chicos: tamaño {' y '.join(es(t, 1) for t in informe['tamanos_sub'])}, fuente "
                   f"{Path(fuentes['subtitulos']).name if fuentes['subtitulos'] else 'la de CapCut'}.", ""]

    lineas += ["## Lista de control del brief", "", "| # | Punto | Estado | Número |", "|---|---|---|---|"]
    for n, (texto, veredicto, numero) in enumerate(lista_de_control(informe), 1):
        lineas.append(f"| {n} | {texto} | **{veredicto}** | {numero} |")

    lineas += ["", "## Avisos", ""]
    lineas += [f"- {aviso}" for aviso in informe["avisos"]] or ["- Ninguno."]

    lineas += ["", "## Voz", ""]
    if informe["voz"]:
        lineas += ["La ganancia se elige por toma (archivo de origen), para que el volumen no salte dentro de una "
                   "misma toma; la medida de cada clip va al lado como control (en clips de menos de "
                   f"{es(VOZ_CLIP_CORTO, 0)} s no es fiable).", "",
                   "Estos clips tienen aplicada la mejora de voz de CapCut, que no se puede medir desde acá: la "
                   "ganancia es un punto de partida y se ajusta de oído.", "",
                   "| Clip | Archivo | Clip (LUFS) | Toma (LUFS) | Ganancia | Queda en (LUFS) |", "|---|---|---|---|---|---|"]
        for f in informe["voz"]:
            clip = "—" if f["clip"] is None else es(f["clip"], 1) + (" (clip corto)" if f["corto"] else "")
            lineas.append(f"| {es(f['desde'])}–{es(f['hasta'])} s | {f['archivo']} | {clip} | "
                          f"{'—' if f['toma'] is None else es(f['toma'], 1)} | "
                          f"{'—' if f['ganancia'] is None else '×' + es(f['ganancia'], 1)}"
                          f"{' (tope)' if f['topada'] else ''} | {'—' if f['queda'] is None else es(f['queda'], 1)} |")
        if informe["principal"]:
            tramos = informe["principal"].get("tramos", [])
            lineas += ["", f"En el plan: `principal.volumen` {es(informe['principal']['volumen'], 1)}"
                           + (f" y {len(tramos)} tramo(s) con otro volumen." if tramos else ", igual en todos los clips.")]
    else:
        lineas.append("La guía no pide ajustar la voz («voz»). El plan no toca el volumen de la pista principal.")

    lineas += ["", "## Zooms a la cara", ""]
    if informe["zooms"]:
        lineas.append("La herramienta no parte clips: cada zoom va sobre el clip entero que contiene el momento pedido.")
        lineas.append("")
        for z in informe["zooms"]:
            lineas.append(f"- Pedido en {es(z['en'], 1)} s → clip de {es(z['desde'])} a {es(z['hasta'])} s "
                          f"({es(z['hasta'] - z['desde'], 1)} s), escala de 1,00 a {es(z['escala'])}.")
    else:
        lineas.append("Ninguno.")

    lineas += ["", "## Flashes", ""]
    if informe["flashes"]:
        tarjetas = [f for f in informe["flashes"] if f["modo"] == "capa"]
        lineas += [f"**Advertencia: {FLASH_ADVERTENCIA}.**", "",
                   f"{len(informe['flashes'])} flashes: {len(informe['flashes']) - len(tarjetas)} como transición "
                   f"«Flash blanco» en un corte de la pista principal que queda a la vista y {len(tarjetas)} como "
                   f"tarjeta blanca que se apaga en {es(FLASH_DURACION, 1)} s.", ""]
        if tarjetas:
            lineas += ["La tarjeta va en la pista «flashes». `capas_capcut.py` crea esa pista después de la de "
                       "B-roll («broll») y antes de los textos, así que queda **por encima del B-roll** y por debajo "
                       "de los textos.", ""]
        lineas += ["| En | Modo | Por qué | Sobre qué imagen | ¿Coincide con un sonido? |", "|---|---|---|---|---|"]
        for f in informe["flashes"]:
            lineas.append(f"| {es(f['en'])} s | {'transición' if f['modo'] == 'transicion' else 'tarjeta blanca'} | "
                          f"{f['motivo']} | {'B-roll' if f['sobre_broll'] else 'video principal'} | "
                          f"{'sí' if f['con_sonido'] else 'no'} |")
    else:
        lineas.append("Ninguno.")

    lineas += ["", "## Reparto de la imagen", "", "| Desde | Hasta | Qué se ve |", "|---|---|---|"]
    tramos, cursor = [], 0.0       # [desde, hasta, cantidad de planos] (0 = video principal)
    for p in planos:
        if p["desde"] > cursor + 1e-6:
            tramos.append([cursor, p["desde"], 0])
        if p["abre_tramo"]:
            tramos.append([p["desde"], p["hasta"], 1])
        else:
            tramos[-1][1], tramos[-1][2] = p["hasta"], tramos[-1][2] + 1
        cursor = p["hasta"]
    if cursor < total - 1e-6:
        tramos.append([cursor, total, 0])
    for a, b, cantidad in tramos:
        que = "video principal" if not cantidad else f"B-roll: {cantidad} plano{'s' if cantidad > 1 else ''}"
        lineas.append(f"| {es(a)} s | {es(b)} s | {que} ({es(b - a, 1)} s) |")
    return "\n".join(lineas) + "\n"


# =====================================================================================================
class AyudaEnEspanol(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, "uso: ")


def main(argv=None):
    parser = argparse.ArgumentParser(
        formatter_class=AyudaEnEspanol, add_help=False,
        description="Arma el plan de capas (B-roll, subtítulos, palabras grandes, sonido, música, voz, zooms y "
                    "flashes) "
                    "que aplica capas_capcut.py, a partir de las palabras con tiempos y de una guía corta. "
                    "El formato de la guía está en references/guia-y-plan.md.")
    parser._positionals.title, parser._optionals.title = "archivos", "opciones"
    parser.add_argument("-h", "--help", action="help", help="muestra esta ayuda y termina")
    parser.add_argument("palabras", help="palabras.json, de transcribir_linea.py")
    parser.add_argument("guia", help="la guía del video (ver ejemplo-guia.json)")
    parser.add_argument("plan", help="dónde escribir el plan para capas_capcut.py")
    parser.add_argument("--informe", metavar="ARCHIVO.md", help="escribe además un informe con las cifras, la "
                        "lista de control del brief y los avisos")
    args = parser.parse_args(argv)
    try:
        try:
            datos = json.loads(Path(args.palabras).read_text(encoding="utf-8"))
            guia = json.loads(Path(args.guia).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ErrorGuia(f"No se pudo leer la entrada: {error}")
        plan, informe = armar(datos, guia, Path(args.guia).resolve().parent)
    except ErrorGuia as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    Path(args.plan).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.informe:
        Path(args.informe).write_text(escribir_informe(informe, plan), encoding="utf-8")
    broll, total = informe["broll"], informe["total"]
    promedio, _ = efectos_por_10s(plan["sonidos"], total)
    print(f"{len(plan['textos'])} textos · {len(plan['capas'])} planos de B-roll "
          f"({es(100 * broll['logrado'] / total, 0)} % del video) · {len(plan['sonidos'])} sonidos "
          f"({es(promedio, 1)} cada 10 s) · {len(plan['flashes'])} flashes · {len(plan['zooms'])} zooms "
          f"→ {args.plan}")
    for aviso in informe["avisos"]:
        print(f"  aviso: {aviso}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
