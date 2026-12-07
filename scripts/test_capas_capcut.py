"""Pruebas de capas_capcut.py. Correr con:  python3 -m unittest -v   (desde esta carpeta)

Arma copias del borrador «1202» en una carpeta temporal con --probar. Nunca escribe en la carpeta
de borradores de CapCut. Como CapCut puede estar guardando ese borrador mientras corre la prueba,
primero se saca una foto del borrador a la carpeta temporal y la herramienta trabaja sobre la foto:
así la comprobación de «el origen no cambió» no depende de lo que haga CapCut.

Variables de entorno:
  CAPAS_ORIGEN_PRUEBA=/ruta/a/otro/borrador   usa otro borrador como muestra
  CAPAS_CONSERVAR=1                            no borra la carpeta temporal y muestra su ruta
  CAPAS_ORIGEN_1203=/ruta/a/un/borrador        segundo borrador de muestra, con varias líneas de tiempo
  CAPAS_LINEA_VARIOS_CLIPS=<línea>             línea con varios clips (velocidad por clip, color, fundidos)
  CAPAS_LINEA_VOZ_EN_OFF=<línea>               un clip a cámara y voz en off en una pista de audio propia
  CAPAS_LINEA_BROLL_ESTACIONADO=<línea>        B-roll propio estacionado después del final del video
  CAPAS_LINEA_EMPIEZA_TARDE=<línea>            el primer clip no empieza en 0
  CAPAS_LINEA_CON_HUECOS=<línea>               huecos entre clips de la pista principal
Sin el borrador de muestra, o sin la variable de una línea, esas pruebas se saltan con un aviso.
"""
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
HERRAMIENTA = AQUI / "capas_capcut.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(AQUI))
import capas_capcut  # noqa: E402  (solo para leer sus plantillas y la carpeta de datos de CapCut)
DRAFTS = Path.home() / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
ORIGEN_REAL = Path(os.environ.get("CAPAS_ORIGEN_PRUEBA") or DRAFTS / "1202")
ORIGEN_1203 = Path(os.environ.get("CAPAS_ORIGEN_1203") or DRAFTS / "1203")  # varias líneas, voz en off y B-roll
# Líneas de tiempo de ese segundo borrador que usa cada prueba. Sin la variable, la prueba se salta.
LINEAS_1203 = {clave: os.environ.get(f"CAPAS_LINEA_{clave.upper()}") for clave in
               ("varios_clips", "voz_en_off", "broll_estacionado", "empieza_tarde", "con_huecos")}
FUENTE_SISTEMA = Path("/Applications/CapCut.app/Contents/Resources/Font/SystemFont/en.ttf")
NOMBRE_COMPLETO = "ZZ prueba capas completo (test)"
NOMBRE_SIN_TOCAR = "ZZ prueba capas sin tocar (test)"
NOMBRE_ESTILO = "ZZ prueba capas estilo (test)"
FACTOR_16_9 = (16 / 9) / (9 / 16)  # lo que hay que agrandar un clip horizontal para cubrir un lienzo vertical
M = {}  # lo que arma setUpModule


def correr(*args):
    return subprocess.run([sys.executable, str(HERRAMIENTA), *map(str, args)], capture_output=True, text=True)


def huellas(carpeta):
    return {str(f.relative_to(carpeta)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(carpeta.rglob("*")) if f.is_file()}


def fin(segmento):
    return segmento["target_timerange"]["start"] + segmento["target_timerange"]["duration"]


def materiales_por_id(d):
    return {m["id"]: (tipo, m) for tipo, lista in d["materials"].items() if isinstance(lista, list)
            for m in lista if isinstance(m, dict) and "id" in m}


def pista_principal(d):
    return next(t for t in d["tracks"] if t["type"] == "video" and t["segments"])


def campos_que_el_plan_puede_cambiar(plan):
    """Lo único de cada clip de la pista principal que un plan tiene permiso de cambiar."""
    libres = set()
    principal = plan.get("principal") or {}
    if "volumen" in principal or principal.get("tramos"):
        libres |= {"volume", "last_nonzero_volume"}
    if {"desde", "hasta", "velocidad", "velocidades"} & set(principal):
        libres.add("target_timerange")  # los clips se corren; el rango de origen nunca cambia
    if "velocidad" in principal or "velocidades" in principal:
        libres.add("speed")
    if "principal" in (plan.get("color") or {}).get("pistas", ["principal"]) and plan.get("color"):
        libres |= {"extra_material_refs", "enable_adjust"}
    if plan.get("zooms"):
        libres.add("common_keyframes")
    if any(flash.get("modo", "auto") != "capa" for flash in plan.get("flashes", [])):
        libres.add("extra_material_refs")
    return libres


def revisar_cortes(caso, antes, despues, plan):
    """Los cortes del usuario siguen iguales: mismos clips, tiempos y demás campos, salvo lo que el plan pide."""
    libres = campos_que_el_plan_puede_cambiar(plan)
    sin_segmentos = lambda pista: {k: v for k, v in pista.items() if k != "segments"}
    caso.assertEqual(sin_segmentos(antes), sin_segmentos(despues))
    originales = antes["segments"]
    principal = plan.get("principal") or {}
    if "desde" in principal or "hasta" in principal:
        # Solo con recorte pedido pueden faltar clips: quedan los que estaban, seguidos y en el mismo orden.
        ids = [s["id"] for s in originales]
        quedan = [s["id"] for s in despues["segments"]]
        primero = ids.index(quedan[0])
        caso.assertEqual(quedan, ids[primero:primero + len(quedan)])
        originales = originales[primero:primero + len(quedan)]
    caso.assertEqual(len(originales), len(despues["segments"]))
    for a, b in zip(originales, despues["segments"]):
        caso.assertEqual({k: v for k, v in a.items() if k not in libres},
                         {k: v for k, v in b.items() if k not in libres})


def revisar_estructura(caso, d):
    """Cada segmento tiene sus materiales y ninguna pista tiene segmentos que se pisan."""
    mats = materiales_por_id(d)
    for pista in d["tracks"]:
        for segmento in pista["segments"]:
            caso.assertIn(segmento["material_id"], mats, pista["name"])
            for ref in segmento["extra_material_refs"]:
                caso.assertIn(ref, mats, pista["name"])
            caso.assertGreater(segmento["target_timerange"]["duration"], 0)
            caso.assertLessEqual(fin(segmento), d["duration"])
        for a, b in zip(pista["segments"], pista["segments"][1:]):
            caso.assertLessEqual(fin(a), b["target_timerange"]["start"], f"se pisan en «{pista['name']}»")


def encimados_a_la_vez(segmentos):
    """Cuántos segmentos llegan a estar encimados al mismo tiempo (las pistas mínimas que hacen falta)."""
    eventos = sorted([(s["target_timerange"]["start"], 1) for s in segmentos] + [(fin(s), -1) for s in segmentos])
    actual = maximo = 0
    for _, paso in eventos:
        actual += paso
        maximo = max(maximo, actual)
    return maximo


def en_cache(plantilla):
    return (capas_capcut.DATOS_CAPCUT / plantilla["path"]).exists()


def foto_del_origen(destino, origen=ORIGEN_REAL):
    """Copia el borrador de muestra; reintenta si CapCut justo estaba guardando."""
    for _ in range(3):
        shutil.rmtree(destino, ignore_errors=True)
        try:
            shutil.copytree(origen, destino, ignore=shutil.ignore_patterns(".locked"))
            json.loads((destino / "draft_info.json").read_bytes())
            for f in destino.glob("Timelines/**/*.json"):
                json.loads(f.read_bytes())
            return True
        except (shutil.Error, ValueError, OSError):
            continue
    return False


def setUpModule():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise unittest.SkipTest("hace falta ffmpeg y ffprobe para generar los medios de prueba")
    if not (ORIGEN_REAL / "draft_info.json").is_file():
        raise unittest.SkipTest(f"no existe el borrador de muestra {ORIGEN_REAL}")
    tmp = Path(tempfile.mkdtemp(prefix="capas-capcut-test-")).resolve()
    M["tmp"] = tmp
    origen = tmp / "origen" / ORIGEN_REAL.name
    if not foto_del_origen(origen):
        shutil.rmtree(tmp, ignore_errors=True)
        raise unittest.SkipTest(f"{ORIGEN_REAL} no se puede leer (¿cifrado, o CapCut lo está guardando?)")
    M["origen"] = origen
    M["huellas_antes"] = huellas(origen)

    # Medios mínimos: un tono de 1 s, una «canción» de 4 s, un clip de color de 2 s y una imagen.
    medios = tmp / "medios"
    medios.mkdir()
    ff = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    for orden in (
        ff + ["sine=frequency=880:duration=1", str(medios / "tono.wav")],
        ff + ["sine=frequency=220:duration=4", str(medios / "cancion.wav")],
        ff + ["color=c=red:s=320x568:r=30:d=2", "-pix_fmt", "yuv420p", str(medios / "clip.mp4")],
        ff + ["color=c=blue:s=540x300", "-frames:v", "1", str(medios / "tarjeta.png")],
        ff + ["color=c=green:s=640x360:r=30:d=2", "-pix_fmt", "yuv420p", str(medios / "horizontal.mp4")],
        # El mismo clip horizontal, marcado como girado 90°: en pantalla es vertical (360×640).
        ["ffmpeg", "-v", "error", "-y", "-display_rotation", "90", "-i", str(medios / "horizontal.mp4"), "-c", "copy",
         str(medios / "girado.mp4")],
        # Un clip marcado como HDR HLG, como el B-roll de iPhone en HDR.
        ff + ["color=c=gray:s=360x640:r=30:d=2", "-vf",
              "setparams=color_trc=arib-std-b67:color_primaries=bt2020:colorspace=bt2020nc", "-pix_fmt", "yuv420p",
              str(medios / "hlg.mp4")],
    ):
        subprocess.run(orden, check=True)

    # La línea de tiempo principal del borrador de muestra, tal como está ahora.
    proyecto = json.loads((origen / "Timelines/project.json").read_text())
    linea = next(t for t in proyecto["timelines"] if t["id"] == proyecto["main_timeline_id"])
    M["linea"] = linea["name"]
    M["id_linea"] = linea["id"]
    base = json.loads((origen / "Timelines" / linea["id"] / "draft_info.json").read_text())
    M["base"] = base
    principal = pista_principal(base)["segments"]
    total = base["duration"] / 1e6
    if total < 8:
        raise unittest.SkipTest("el borrador de muestra dura menos de 8 s")
    M["corte"] = fin(principal[0]) / 1e6 if len(principal) > 1 else None
    corte = M["corte"]
    mitad_primer_clip = fin(principal[0]) / 2e6

    textos = [
        {"desde": 0, "hasta": 3, "texto": "Atropellan al DUEÑO de \nLA MARCA 😱", "pista": "gancho", "tamano": 13.9,
         "y": 0.83, "caja": {"color": "#000000", "alfa": 1.0, "radio": 0.3}, "resaltar": [
             {"palabra": "DUEÑO", "color": "#FF3B30"}, {"palabra": "😱", "tamano": 20}]},
        {"desde": 0.2, "hasta": 0.6, "texto": "que", "pista": "subtitulos", "y": -0.45, "escala": 1.3,
         "entrada": "fundido"},
        {"desde": 0.6, "hasta": 1.0, "texto": "les", "pista": "subtitulos", "y": -0.45, "negrita": True,
         "entrada": {"nombre": "Acercamiento", "duracion": 0.2}},
        {"desde": 1.0, "hasta": 1.5, "texto": "pasa", "pista": "subtitulos", "y": -0.45, "cursiva": True,
         "subrayado": True, "contorno": {"color": "#000000", "ancho": 0.08},
         "sombra": {"color": "#000000", "alfa": 0.6, "distancia": 3}},
        {"desde": 4.0, "hasta": 5.0, "texto": "40% OFF", "pista": "palabras", "tamano": 24, "color": "#FFD400",
         "alineacion": "izquierda", "efecto": "neon"},
        {"desde": 4.5, "hasta": 5.5, "texto": "HOY", "pista": "palabras", "rotacion": -3},
        {"desde": total - 2, "hasta": total + 5, "texto": "Comenta MARCA", "pista": "cta", "color": "#111111",
         "caja": {"color": "#FFFFFF"}, **({"fuente": str(FUENTE_SISTEMA)} if FUENTE_SISTEMA.is_file() else {})},
    ]
    capas = [
        {"archivo": "medios/clip.mp4", "desde": 1.0, "x": 0.3, "y": 0.4, "escala": 0.6, "entrada_pop": 0.2},
        {"archivo": "medios/tarjeta.png", "desde": 1.5, "hasta": 2.5, "escala": 0.5, "y": -0.2,
         "entrada_pop": {"duracion": 0.3, "desde_escala": 0.2, "rebote": 1.1}},
    ]
    sonidos = [
        {"archivo": "medios/tono.wav", "en": 0.5, "volumen": 0.45},
        {"archivo": "medios/tono.wav", "en": 1.0, "volumen": 0.45},
        {"archivo": "medios/tono.wav", "en": 3.0, "duracion": 0.5},
    ]
    musica = {"archivo": "medios/cancion.wav", "desde_fuente": 0.5, "volumen": 0.3, "fundido_entrada": 0.5,
              "fundido_salida": 1.0}
    completo = {"textos": textos, "capas": capas, "sonidos": sonidos, "musica": musica,
                "flashes": [{"en": mitad_primer_clip}],
                "zooms": [{"desde": max(0, (corte or 2) - 1), "hasta": (corte or 2) + 1, "escala_desde": 1.0,
                           "escala_hasta": 1.15}]}
    if corte:
        completo["flashes"].append({"en": corte + 0.03})
    # Todo lo que no toca la pista principal: sin zooms y con el flash como tarjeta blanca.
    sin_tocar = {"textos": textos, "capas": capas, "sonidos": sonidos, "musica": musica,
                 "flashes": [{"en": corte or 2.0, "modo": "capa"}]}
    paso = min(0.2, (total - 1.0) / 200)
    karaoke = [{"desde": round(n * paso, 4), "hasta": round(n * paso + 2.5 * paso, 4), "texto": f"palabra{n}",
                "pista": "karaoke", "y": -0.45} for n in range(200)]
    random.Random(1202).shuffle(karaoke)  # el plan no tiene por qué venir ordenado
    paso_broll = min(1.2, (total - 2.0) / 30)
    broll = [{"archivo": "medios/tarjeta.png", "desde": round(n * paso_broll, 4),
              "hasta": round(n * paso_broll + 1.25 * paso_broll, 4), "pista": "broll", "ajuste": "cubrir"}
             for n in range(30)]
    segundo = principal[1] if len(principal) > 1 else None
    M["segundo"] = segundo
    estilo = {
        "principal": {"volumen": 6.0, **({"tramos": [{"desde": segundo["target_timerange"]["start"] / 1e6,
                                                     "hasta": fin(segundo) / 1e6, "volumen": 0.0}]} if segundo else {})},
        "textos": karaoke + [
            {"desde": 0, "hasta": 2, "texto": "FELIZ NAVIDAD", "pista": "titulos", "y": 0.5,
             "efecto": {"nombre": "DeepGlow", "color": "#00E5FF", "intensidad": 0.8, "rango": 0.5}},
            {"desde": 2, "hasta": 4, "texto": "40% OFF 🎄", "pista": "titulos", "efecto": "neón brillante"},
            {"desde": 4, "hasta": 6, "texto": "SOLO HOY", "pista": "titulos", "efecto": "fuego",
             "resaltar": [{"palabra": "HOY", "color": "#FF3B30"}]},
        ],
        "capas": broll + [
            {"archivo": "medios/horizontal.mp4", "desde": 0, "hasta": 2, "pista": "cubrir", "ajuste": "cubrir",
             "escala": 1.05, "escala_hasta": 1.15},
            {"archivo": "medios/girado.mp4", "desde": 2, "hasta": 4, "pista": "cubrir", "ajuste": "cubrir"},
            {"archivo": "medios/horizontal.mp4", "desde": 4, "hasta": 6, "inicio_fuente": 0.5, "pista": "cubrir",
             "ajuste": "encajar", "escala_hasta": 1.2, "entrada_pop": 0.2},
            {"archivo": "medios/horizontal.mp4", "desde": 6, "hasta": 7, "pista": "cubrir", "ajuste": "cubrir",
             "x": 3.0},
        ],
    }
    # Recorte y velocidad: fuera los dos últimos clips (en «1202», hasta el final del clip 12) y todo a 1,5.
    # Los demás tiempos del plan van ya en la línea de tiempo FINAL.
    M["conservados"] = conservados = max(1, len(principal) - 2)
    velocidad = 1.5
    finales, cursor = [], 0.0
    for s in principal[:conservados]:
        cursor += s["source_timerange"]["duration"] / (s["speed"] * velocidad) / 1e6
        finales.append(cursor)
    M["finales"] = finales  # dónde termina cada clip en la línea final (sin ajustar al cuadro)
    rapido = {
        "principal": {"hasta": fin(principal[conservados - 1]) / 1e6, "velocidad": velocidad, "volumen": 4.0},
        "textos": [{"desde": 0.5, "hasta": 1.5, "texto": "en la línea final", "pista": "subtitulos"},
                   {"desde": finales[-1] - 1, "hasta": finales[-1] + 4, "texto": "cierre", "pista": "cta"}],
        "sonidos": [{"archivo": "medios/tono.wav", "en": finales[0], "volumen": 0.45}],
        "zooms": [{"desde": finales[0] - 0.5, "hasta": finales[0] + 0.3, "escala_desde": 1.0, "escala_hasta": 1.2}],
    }
    if conservados > 1:
        rapido["flashes"] = [{"en": finales[0]}]
        rapido["principal"]["tramos"] = [{"desde": finales[0], "hasta": finales[1], "volumen": 0.0}]
    solo_recorte = {"principal": {"desde": principal[1]["target_timerange"]["start"] / 1e6,
                                  "hasta": fin(principal[-2]) / 1e6}} if len(principal) > 3 else None
    M["planes"] = {"completo": completo, "sin_tocar": sin_tocar, "estilo": estilo, "rapido": rapido}

    # Un borrador de muestra con fotogramas clave ya puestos «en CapCut» en el segundo clip (solo en la foto).
    con_claves = tmp / "origen_claves" / ORIGEN_REAL.name
    shutil.copytree(origen, con_claves)
    datos = json.loads(json.dumps(base))
    clip = pista_principal(datos)["segments"][min(1, len(principal) - 1)]
    desde_fuente = clip["source_timerange"]["start"]
    clip["common_keyframes"] = [{"id": "CLAVE-DEL-USUARIO", "material_id": "", "property_type": "KFTypeScaleX",
                                 "keyframe_list": [
                                     {"id": f"PUNTO-{n}", "curveType": "Line", "time_offset": desde_fuente + n * 100_000,
                                      "left_control": {"x": 0.0, "y": 0.0}, "right_control": {"x": 0.0, "y": 0.0},
                                      "values": [1.0 + n / 10], "string_value": "", "graphID": ""} for n in range(2)]}]
    M["claves_del_usuario"] = clip["common_keyframes"]
    M["clip_con_claves"] = clip["id"]
    for archivo in (con_claves / "Timelines" / linea["id"]).glob("*"):
        if archivo.name in ("draft_info.json", "draft_info.json.bak", "template-2.tmp"):
            archivo.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    M["origen_claves"] = con_claves
    M["salida"] = tmp / "salida"
    for nombre, plan, clave in ((NOMBRE_COMPLETO, completo, "completo"), (NOMBRE_SIN_TOCAR, sin_tocar, "sin_tocar"),
                                (NOMBRE_ESTILO, estilo, "estilo"), ("ZZ prueba capas rapido (test)", rapido, "rapido"),
                                ("ZZ prueba capas recorte (test)", solo_recorte, "recorte")):
        if plan is None:
            continue
        archivo = tmp / f"plan-{clave}.json"
        archivo.write_text(json.dumps(plan, ensure_ascii=False, indent=1))
        M[f"plan_{clave}"] = archivo
        M[f"corrida_{clave}"] = correr("--origen", origen, "--linea", M["linea"], "--plan", archivo,
                                       "--nombre", nombre, "--probar", M["salida"])
        M[f"carpeta_{clave}"] = M["salida"] / nombre
    M["huellas_despues"] = huellas(origen)


def tearDownModule():
    tmp = M.get("tmp")
    if tmp and os.environ.get("CAPAS_CONSERVAR"):
        print(f"\nCarpeta temporal conservada: {tmp}")
    elif tmp:
        shutil.rmtree(tmp, ignore_errors=True)


class CopiaCompleta(unittest.TestCase):
    """La copia con todos los tipos de elemento del plan."""

    @classmethod
    def setUpClass(cls):
        corrida = M["corrida_completo"]
        if corrida.returncode != 0:
            raise AssertionError(f"la herramienta falló:\n{corrida.stdout}\n{corrida.stderr}")
        cls.carpeta = M["carpeta_completo"]
        cls.d = json.loads((cls.carpeta / "draft_info.json").read_text())
        cls.mats = materiales_por_id(cls.d)
        cls.pistas = {t["name"]: t for t in cls.d["tracks"] if t.get("name")}

    def test_los_json_se_pueden_leer(self):
        leidos = 0
        for archivo in self.carpeta.rglob("*"):
            if archivo.is_file() and archivo.suffix == ".json" and archivo.stat().st_size:
                json.loads(archivo.read_text())
                leidos += 1
        self.assertGreater(leidos, 5)
        proyecto = json.loads((self.carpeta / "Timelines/project.json").read_text())
        linea = self.carpeta / "Timelines" / proyecto["main_timeline_id"]
        contenido = (self.carpeta / "draft_info.json").read_bytes()
        for lugar in (self.carpeta, linea):
            for nombre in ("draft_info.json", "draft_info.json.bak", "template-2.tmp"):
                self.assertEqual((lugar / nombre).read_bytes(), contenido, f"{lugar.name}/{nombre}")

    def test_cada_segmento_tiene_sus_materiales(self):
        for pista in self.d["tracks"]:
            for segmento in pista["segments"]:
                self.assertIn(segmento["material_id"], self.mats, pista["name"])
                for ref in segmento["extra_material_refs"]:
                    self.assertIn(ref, self.mats, pista["name"])
        ids = [m["id"] for lista in self.d["materials"].values() if isinstance(lista, list) for m in lista]
        self.assertEqual(len(ids), len(set(ids)), "hay ids de material repetidos")
        segmentos = [s["id"] for t in self.d["tracks"] for s in t["segments"]]
        self.assertEqual(len(segmentos), len(set(segmentos)), "hay ids de segmento repetidos")

    def test_ninguna_pista_tiene_segmentos_que_se_pisan(self):
        for pista in self.d["tracks"]:
            inicios = [s["target_timerange"]["start"] for s in pista["segments"]]
            self.assertEqual(inicios, sorted(inicios), f"la pista «{pista['name']}» no está ordenada")
            for a, b in zip(pista["segments"], pista["segments"][1:]):
                self.assertLessEqual(fin(a), b["target_timerange"]["start"], f"se pisan en «{pista['name']}»")
            for segmento in pista["segments"]:
                self.assertGreater(segmento["target_timerange"]["duration"], 0)
                self.assertLessEqual(fin(segmento), self.d["duration"], f"«{pista['name']}» pasa del final")

    def test_los_medios_existen_dentro_de_la_copia(self):
        ids_base = set(materiales_por_id(M["base"]))
        medios = self.carpeta / "assets/capas"
        nuevos = [m for tipo in ("videos", "audios") for m in self.d["materials"][tipo] if m["id"] not in ids_base]
        self.assertEqual(len(nuevos), 2 + 1 + 3 + 1)  # 2 capas, 1 tarjeta blanca, 3 sonidos, 1 canción
        for material in nuevos:
            ruta = Path(material["path"])
            self.assertTrue(ruta.is_absolute() and ruta.is_file(), ruta)
            self.assertEqual(ruta.parent, medios)
            self.assertGreater(material["duration"], 0)
        for material in self.d["materials"]["texts"]:
            for estilo in json.loads(material["content"])["styles"]:
                self.assertTrue(Path(estilo["font"]["path"]).is_file(), estilo["font"]["path"])
        self.assertEqual(json.loads((medios / "plan.json").read_text()), json.loads(M["plan_completo"].read_text()))

    def test_las_pistas_del_plan_estan_con_sus_segmentos(self):
        esperado = {"gancho": ("text", 1), "subtitulos": ("text", 3), "palabras": ("text", 1),
                    "palabras_2": ("text", 1), "cta": ("text", 1), "capas": ("video", 1), "capas_2": ("video", 1),
                    "flashes": ("video", 1), "sfx": ("audio", 2), "sfx_2": ("audio", 1), "musica": ("audio", 1)}
        self.assertEqual({n: (t["type"], len(t["segments"])) for n, t in self.pistas.items()}, esperado)
        for indice, pista in enumerate(self.d["tracks"]):
            if pista.get("name") in esperado:
                self.assertFalse(pista["is_default_name"])
                for segmento in pista["segments"]:
                    self.assertEqual(segmento["track_render_index"], indice)
        self.assertIn("«palabras_2»", M["corrida_completo"].stdout)  # avisa que movió un elemento

    def test_el_origen_no_cambio(self):
        self.assertEqual(M["huellas_antes"], M["huellas_despues"])
        self.assertGreater(len(M["huellas_antes"]), 10)

    def test_no_se_escribio_en_la_carpeta_de_capcut(self):
        for nombre in (NOMBRE_COMPLETO, NOMBRE_SIN_TOCAR):
            self.assertFalse((DRAFTS / nombre).exists())

    def test_los_cortes_del_usuario_siguen_iguales(self):
        antes, despues = pista_principal(M["base"]), self.d["tracks"][0]
        revisar_cortes(self, antes, despues, M["planes"]["completo"])
        self.assertNotIn("volume", campos_que_el_plan_puede_cambiar(M["planes"]["completo"]))
        con_transicion = con_zoom = 0
        for a, b in zip(antes["segments"], despues["segments"]):
            sin = lambda s: {k: v for k, v in s.items() if k not in ("extra_material_refs", "common_keyframes")}
            self.assertEqual(sin(a), sin(b))
            agregados = [r for r in b["extra_material_refs"] if r not in a["extra_material_refs"]]
            self.assertEqual([r for r in b["extra_material_refs"] if r not in agregados], a["extra_material_refs"])
            for ref in agregados:
                self.assertEqual(self.mats[ref][0], "transitions")
                self.assertEqual(self.mats[ref][1]["name"], "Flash blanco")
            con_transicion += len(agregados)
            if b["common_keyframes"] != a["common_keyframes"]:
                con_zoom += 1
                fuente = b["source_timerange"]
                for grupo in b["common_keyframes"]:
                    self.assertEqual(grupo["property_type"], "KFTypeScaleX")
                    for punto in grupo["keyframe_list"]:
                        self.assertGreaterEqual(punto["time_offset"], fuente["start"])
                        self.assertLessEqual(punto["time_offset"], fuente["start"] + fuente["duration"])
                        self.assertTrue(1.0 <= punto["values"][0] <= 1.15 + 1e-9)
        self.assertEqual(con_transicion, 1 if M["corte"] else 0)
        self.assertEqual(con_zoom, 2 if M["corte"] else 1)

    def test_identidad_propia_de_la_copia(self):
        proyecto = json.loads((self.carpeta / "Timelines/project.json").read_text())
        self.assertEqual([t["name"] for t in proyecto["timelines"]], [M["linea"]])
        nueva = proyecto["main_timeline_id"]
        self.assertNotEqual(nueva, M["id_linea"])
        self.assertEqual(proyecto["timelines"][0]["id"], nueva)
        self.assertEqual(self.d["id"], nueva)
        self.assertEqual([p.name for p in (self.carpeta / "Timelines").iterdir() if p.is_dir()], [nueva])
        meta = json.loads((self.carpeta / "draft_meta_info.json").read_text())
        original = json.loads((M["origen"] / "draft_meta_info.json").read_text())
        self.assertEqual(meta["draft_name"], NOMBRE_COMPLETO)
        self.assertEqual(meta["draft_fold_path"], str(self.carpeta))
        self.assertNotEqual(meta["draft_id"], original["draft_id"])
        self.assertEqual(meta["tm_duration"], self.d["duration"])
        self.assertEqual(self.d["duration"], M["base"]["duration"])
        self.assertTrue((self.carpeta / ".generado_capas").is_file())
        self.assertFalse((self.carpeta / ".locked").exists())

    def test_textos(self):
        gancho = self.pistas["gancho"]["segments"][0]
        material = self.mats[gancho["material_id"]][1]
        contenido = json.loads(material["content"])
        texto = contenido["text"]
        self.assertEqual(texto, "Atropellan al DUEÑO de \nLA MARCA 😱")
        # Los rangos van en unidades UTF-16, seguidos y cubriendo todo el texto (el emoji ocupa dos).
        rangos = [e["range"] for e in contenido["styles"]]
        self.assertEqual(rangos, [[0, 14], [14, 19], [19, 31], [31, 33]])
        self.assertEqual(rangos[-1][1], len(texto.encode("utf-16-le")) // 2)
        rojo, emoji = contenido["styles"][1], contenido["styles"][3]
        self.assertEqual(rojo["fill"]["content"]["solid"]["color"], [1.0, 59 / 255, 48 / 255])
        self.assertEqual((emoji["size"], contenido["styles"][0]["size"]), (20.0, 13.9))
        self.assertEqual((material["background_style"], material["background_color"], material["check_flag"]),
                         (2, "#000000", 7 | 16))
        self.assertEqual(gancho["clip"]["transform"], {"x": 0.0, "y": 0.83})
        self.assertEqual(gancho["target_timerange"], {"start": 0, "duration": 3_000_000})

        que, les, pasa = self.pistas["subtitulos"]["segments"]
        self.assertEqual(que["clip"]["scale"], {"x": 1.3, "y": 1.3})
        animacion = self.mats[que["extra_material_refs"][0]]
        self.assertEqual(animacion[0], "material_animations")
        if animacion[1]["animations"]:  # solo si el recurso está en la caché de CapCut de esta máquina
            self.assertEqual(animacion[1]["animations"][0]["name"], "Aparición progresiva")
            self.assertTrue(Path(animacion[1]["animations"][0]["path"]).exists())
            self.assertLessEqual(animacion[1]["animations"][0]["duration"], que["target_timerange"]["duration"])
        self.assertEqual(self.mats[les["material_id"]][1]["bold_width"], 0.008)
        m_pasa = self.mats[pasa["material_id"]][1]
        estilo = json.loads(m_pasa["content"])["styles"][0]
        self.assertTrue(estilo["italic"] and estilo["underline"] and estilo["strokes"] and estilo["shadows"])
        self.assertEqual((m_pasa["check_flag"], m_pasa["has_shadow"], m_pasa["underline"]), (7 | 8 | 32, True, True))

        oferta = self.pistas["palabras"]["segments"][0]
        efectos = [self.mats[r][1] for r in oferta["extra_material_refs"] if self.mats[r][0] == "effects"]
        neon = capas_capcut.PLANTILLAS["efectos_texto"]["neón brillante"]
        self.assertEqual([e["name"] for e in efectos], ["neón brillante"] if en_cache(neon) else [])

        cta = self.pistas["cta"]["segments"][0]
        self.assertEqual(fin(cta), self.d["duration"])  # se recortó al final de la línea de tiempo
        self.assertIn("se recortó", M["corrida_completo"].stdout)
        indices = [s["render_index"] for t in self.d["tracks"] if t["type"] == "text" for s in t["segments"]]
        self.assertEqual(len(indices), len(set(indices)))
        self.assertTrue(all(i >= 14000 for i in indices))

    def test_capas_sonidos_musica_y_flash(self):
        clip = self.pistas["capas"]["segments"][0]
        m_clip = self.mats[clip["material_id"]][1]
        self.assertEqual((m_clip["type"], m_clip["width"], m_clip["height"]), ("video", 320, 568))
        self.assertEqual(clip["target_timerange"], {"start": 1_000_000, "duration": 2_000_000})
        self.assertEqual((clip["volume"], clip["clip"]["scale"]["x"]), (0.0, 0.6))
        puntos = [(p["time_offset"], round(p["values"][0], 4)) for p in clip["common_keyframes"][0]["keyframe_list"]]
        self.assertEqual(puntos, [(0, 0.36), (140_000, 0.648), (200_000, 0.6)])
        self.assertEqual([self.mats[r][0] for r in clip["extra_material_refs"]],
                         ["speeds", "placeholder_infos", "canvases", "sound_channel_mappings", "material_colors",
                          "vocal_separations"])
        tarjeta = self.pistas["capas_2"]["segments"][0]
        self.assertEqual(self.mats[tarjeta["material_id"]][1]["type"], "photo")

        self.assertEqual([s["target_timerange"]["start"] for s in self.pistas["sfx"]["segments"]], [500_000, 3_000_000])
        self.assertEqual(self.pistas["sfx"]["segments"][1]["target_timerange"]["duration"], 500_000)
        self.assertEqual(self.pistas["sfx_2"]["segments"][0]["target_timerange"]["start"], 1_000_000)
        self.assertEqual(self.pistas["sfx"]["segments"][0]["volume"], 0.45)

        cancion = self.pistas["musica"]["segments"][0]
        self.assertEqual(cancion["source_timerange"], {"start": 500_000, "duration": 3_500_000})
        self.assertEqual((cancion["target_timerange"]["start"], cancion["volume"]), (0, 0.3))
        fundidos = [self.mats[r][1] for r in cancion["extra_material_refs"] if self.mats[r][0] == "audio_fades"]
        self.assertEqual([(f["fade_in_duration"], f["fade_out_duration"]) for f in fundidos], [(500_000, 1_000_000)])
        self.assertIn("no se repite", M["corrida_completo"].stdout)

        blanco = self.pistas["flashes"]["segments"][0]
        self.assertEqual(Path(self.mats[blanco["material_id"]][1]["path"]).name, "blanco-1080x1920.png")
        alfa = blanco["common_keyframes"][0]
        self.assertEqual(alfa["property_type"], "KFTypeAlpha")
        self.assertEqual([p["values"][0] for p in alfa["keyframe_list"]], [0.9, 0.0])


class CopiaSinTocarLaPistaPrincipal(unittest.TestCase):
    """Sin zooms y con el flash como tarjeta, la pista principal queda idéntica a la del origen."""

    def test_pista_principal_identica(self):
        corrida = M["corrida_sin_tocar"]
        self.assertEqual(corrida.returncode, 0, corrida.stdout + corrida.stderr)
        d = json.loads((M["carpeta_sin_tocar"] / "draft_info.json").read_text())
        self.assertEqual(campos_que_el_plan_puede_cambiar(M["planes"]["sin_tocar"]), set())
        revisar_cortes(self, pista_principal(M["base"]), d["tracks"][0], M["planes"]["sin_tocar"])
        self.assertEqual(d["tracks"][0], pista_principal(M["base"]))
        self.assertEqual(len([t for t in d["tracks"] if t.get("name") == "flashes"][0]["segments"]), 1)
        self.assertEqual(d["materials"].get("transitions", []), M["base"]["materials"].get("transitions", []))


class CopiaConEstilo(unittest.TestCase):
    """Volumen de la voz, B-roll a pantalla completa, efectos de texto y un plan con mucha carga."""

    @classmethod
    def setUpClass(cls):
        corrida = M["corrida_estilo"]
        if corrida.returncode != 0:
            raise AssertionError(f"la herramienta falló:\n{corrida.stdout}\n{corrida.stderr}")
        cls.salida = corrida.stdout
        cls.d = json.loads((M["carpeta_estilo"] / "draft_info.json").read_text())
        cls.mats = materiales_por_id(cls.d)
        cls.pistas = {t["name"]: t for t in cls.d["tracks"] if t.get("name")}

    def test_estructura(self):
        revisar_estructura(self, self.d)
        self.assertEqual(M["huellas_antes"], M["huellas_despues"])

    def test_volumen_de_la_voz_sin_tocar_los_cortes(self):
        antes, despues = pista_principal(M["base"]), self.d["tracks"][0]
        revisar_cortes(self, antes, despues, M["planes"]["estilo"])
        for a, b in zip(antes["segments"], despues["segments"]):
            esperado = 0.0 if M["segundo"] and a["id"] == M["segundo"]["id"] else 6.0
            self.assertEqual((b["volume"], b["last_nonzero_volume"]), (esperado, esperado))
            self.assertEqual((a["target_timerange"], a["source_timerange"]), (b["target_timerange"], b["source_timerange"]))
        # La diferencia de volumen solo se acepta porque el plan trae «principal».
        sin_principal = {k: v for k, v in M["planes"]["estilo"].items() if k != "principal"}
        with self.assertRaises(AssertionError):
            revisar_cortes(self, antes, despues, sin_principal)
        self.assertIn(f"{len(antes['segments'])} clip(s) con el volumen cambiado", self.salida)

    def test_broll_a_pantalla_completa(self):
        cubre, girado, encaja, corrido = self.pistas["cubrir"]["segments"]
        puntos = lambda s: [(p["time_offset"], round(p["values"][0], 4)) for k in s["common_keyframes"]
                            for p in k["keyframe_list"]]
        # Horizontal 16:9 en lienzo 9:16: hay que agrandarlo 3,16 veces; «escala» multiplica sobre eso.
        self.assertAlmostEqual(cubre["clip"]["scale"]["x"], FACTOR_16_9 * 1.05, places=6)
        self.assertEqual(cubre["clip"]["scale"]["x"], cubre["clip"]["scale"]["y"])
        self.assertEqual(puntos(cubre), [(0, round(FACTOR_16_9 * 1.05, 4)), (2_000_000, round(FACTOR_16_9 * 1.15, 4))])
        self.assertEqual(cubre["common_keyframes"][0]["property_type"], "KFTypeScaleX")
        # El mismo archivo marcado como girado ya es vertical: cubre con escala 1.
        self.assertAlmostEqual(girado["clip"]["scale"]["x"], 1.0, places=6)
        m_girado = self.mats[girado["material_id"]][1]
        self.assertEqual((m_girado["width"], m_girado["height"]), (360, 640))
        self.assertEqual(girado["common_keyframes"], [])
        # «encajar» deja la escala 1 de CapCut; el empuje sale del final de la entrada pop, en tiempo del material.
        self.assertEqual(encaja["clip"]["scale"]["x"], 1.0)
        # El archivo dura 2 s y arranca en 0,5: la capa se acorta a 1,5 s y el empuje termina con ella.
        self.assertEqual(encaja["target_timerange"], {"start": 4_000_000, "duration": 1_500_000})
        self.assertEqual(puntos(encaja), [(500_000, 0.6), (640_000, 1.08), (700_000, 1.0), (2_000_000, 1.2)])
        # Un desplazamiento que deja franjas se avisa (el margen horizontal es 3,16 − 1).
        self.assertEqual(corrido["clip"]["transform"]["x"], 3.0)
        self.assertIn("deja de cubrir el lienzo (margen: x hasta ±2.16, y hasta ±0.00)", self.salida)
        self.assertEqual(self.salida.count("deja de cubrir el lienzo"), 1)

    def test_efectos_de_texto(self):
        plantillas = capas_capcut.PLANTILLAS["efectos_texto"]
        self.assertEqual(sorted(plantillas), ["ART EN ANIMATED FIRE BURNING EFFECT", "DeepGlow", "neón brillante"])
        glow, neon, fuego = self.pistas["titulos"]["segments"]
        casos = ((glow, "DeepGlow", "bloom", 1), (neon, "neón brillante", "bloom", 1),
                 (fuego, "ART EN ANIMATED FIRE BURNING EFFECT", "text_effect", 2))
        for segmento, nombre, tipo, veces in casos:
            material = self.mats[segmento["material_id"]][1]
            estilos = json.loads(material["content"])["styles"]
            refs = [r for r in segmento["extra_material_refs"] if self.mats[r][0] == "effects"]
            self.assertEqual(self.mats[segmento["extra_material_refs"][0]][0], "material_animations")
            if not en_cache(plantillas[nombre]):
                self.assertEqual(refs, [])
                self.assertIn(f"el efecto «{nombre}» no está en la caché", self.salida)
                continue
            self.assertEqual(len(refs), veces, nombre)
            self.assertEqual(len(set(refs)), 1)
            efecto = self.mats[refs[0]][1]
            self.assertEqual((efecto["name"], efecto["type"]), (nombre, tipo))
            self.assertTrue(Path(efecto["path"]).is_dir())
            self.assertEqual(set(efecto), set(plantillas[nombre]))
            if tipo == "bloom":
                self.assertEqual(material["check_flag"], 7 | 64)
                self.assertTrue(all("effectStyle" not in e for e in estilos))
            else:  # el efecto con nombre va también dentro de cada estilo del texto
                self.assertEqual(material["check_flag"], 7)
                self.assertEqual(len(estilos), 2)
                for e in estilos:
                    self.assertEqual(e["effectStyle"], {"path": efecto["path"], "id": efecto["resource_id"]})
        if en_cache(plantillas["DeepGlow"]):
            brillo = self.mats[glow["extra_material_refs"][1]][1]["bloom_params"]
            self.assertEqual((brillo["color"], brillo["strength"], brillo["range"]), ("#00e5ff", 0.8, 0.5))
            original = self.mats[neon["extra_material_refs"][1]][1]["bloom_params"]
            self.assertEqual(original, plantillas["neón brillante"]["bloom_params"])

    def test_reparto_compacto_con_mucha_carga(self):
        for base, cantidad in (("karaoke", 200), ("broll", 30)):
            pistas = {n: t for n, t in self.pistas.items() if n == base or n.startswith(base + "_")}
            segmentos = [s for t in pistas.values() for s in t["segments"]]
            self.assertEqual(len(segmentos), cantidad)
            necesarias = encimados_a_la_vez(segmentos)
            self.assertGreaterEqual(necesarias, 2)
            # Ni una pista más de las que hacen falta, y con los nombres seguidos: base, base_2, base_3…
            self.assertEqual(sorted(pistas), sorted([base] + [f"{base}_{n}" for n in range(2, necesarias + 1)]))
            for pista in pistas.values():
                for a, b in zip(pista["segments"], pista["segments"][1:]):
                    self.assertLessEqual(fin(a), b["target_timerange"]["start"])
        textos = {json.loads(self.mats[s["material_id"]][1]["content"])["text"]
                  for n, t in self.pistas.items() if n.startswith("karaoke") for s in t["segments"]}
        self.assertEqual(textos, {f"palabra{n}" for n in range(200)})
        self.assertEqual(encimados_a_la_vez([s for n, t in self.pistas.items() if n.startswith("karaoke")
                                             for s in t["segments"]]), 3)
        indices = [s["render_index"] for t in self.d["tracks"] if t["type"] == "text" for s in t["segments"]]
        self.assertEqual(len(indices), len(set(indices)))


class RecorteYVelocidad(unittest.TestCase):
    """«principal» con recorte por límites de clip y velocidad: la línea de tiempo final."""

    @classmethod
    def setUpClass(cls):
        corrida = M["corrida_rapido"]
        if corrida.returncode != 0:
            raise AssertionError(f"la herramienta falló:\n{corrida.stdout}\n{corrida.stderr}")
        cls.salida = corrida.stdout
        cls.carpeta = M["carpeta_rapido"]
        cls.d = json.loads((cls.carpeta / "draft_info.json").read_text())
        cls.mats = materiales_por_id(cls.d)
        cls.pistas = {t["name"]: t for t in cls.d["tracks"] if t.get("name")}
        cls.antes = pista_principal(M["base"])["segments"]
        cls.clips = cls.d["tracks"][0]["segments"]
        cls.cuadro = 1_000_000 // 30

    def test_quedan_los_clips_del_recorte_con_su_origen_intacto(self):
        n = M["conservados"]
        self.assertEqual([s["id"] for s in self.clips], [s["id"] for s in self.antes[:n]])
        revisar_cortes(self, pista_principal(M["base"]), self.d["tracks"][0], M["planes"]["rapido"])
        revisar_estructura(self, self.d)
        for a, b in zip(self.antes, self.clips):
            self.assertEqual(a["source_timerange"], b["source_timerange"])
        # Los clips que quedaron fuera no están, ni tampoco sus materiales.
        for fuera in self.antes[n:]:
            self.assertNotIn(fuera["material_id"], self.mats)
            self.assertFalse(set(fuera["extra_material_refs"]) & set(self.mats))
        self.assertEqual(len(self.d["materials"]["videos"]), n)
        # Sin pedirlo en el plan, esas diferencias no se aceptan.
        sin_recorte = {**M["planes"]["rapido"], "principal": {"volumen": 4.0, "tramos": [{}]}}
        with self.assertRaises(AssertionError):
            revisar_cortes(self, pista_principal(M["base"]), self.d["tracks"][0], sin_recorte)
        self.assertEqual(M["huellas_antes"], M["huellas_despues"])

    def test_velocidad_escrita_como_capcut_y_clips_seguidos(self):
        cursor = 0
        for a, b, final in zip(self.antes, self.clips, M["finales"]):
            self.assertEqual(b["speed"], round(a["speed"] * 1.5, 6))
            self.assertFalse(b["is_tone_modify"])  # así CapCut conserva el tono de la voz
            velocidades = [self.mats[r][1] for r in b["extra_material_refs"] if self.mats[r][0] == "speeds"]
            self.assertEqual([(m["speed"], m["mode"], m["curve_speed"]) for m in velocidades], [(b["speed"], 0, None)])
            tramo = b["target_timerange"]
            self.assertEqual(tramo["start"], cursor, "hay un hueco o un solape entre clips")
            cursor = tramo["start"] + tramo["duration"]
            self.assertLessEqual(abs(cursor - final * 1e6), self.cuadro)  # cada límite, a un cuadro del exacto
            exacta = b["source_timerange"]["duration"] / b["speed"]
            self.assertLessEqual(abs(tramo["duration"] - exacta), self.cuadro)
            self.assertEqual(tramo["start"], round(tramo["start"] * 30 / 1e6) * 1_000_000 // 30)  # ajustado al cuadro
        suma = sum(s["source_timerange"]["duration"] for s in self.antes[:M["conservados"]]) / 1.5
        self.assertEqual(self.d["duration"], cursor)
        self.assertLessEqual(abs(self.d["duration"] - suma), self.cuadro)
        meta = json.loads((self.carpeta / "draft_meta_info.json").read_text())
        self.assertEqual(meta["tm_duration"], self.d["duration"])
        self.assertIn("velocidad ×1.5", self.salida)

    def test_el_resto_del_plan_va_en_la_linea_final(self):
        total = self.d["duration"]
        cierre = self.pistas["cta"]["segments"][0]
        self.assertEqual(fin(cierre), total)  # se recortó al final de la línea FINAL, no de la original
        self.assertLess(total, M["base"]["duration"])
        sonido = self.pistas["sfx"]["segments"][0]
        self.assertEqual(sonido["target_timerange"]["start"], fin(self.clips[0]))
        if M["conservados"] > 1:
            self.assertEqual((self.clips[1]["volume"], self.clips[0]["volume"]), (0.0, 4.0))  # tramo en tiempos finales
            transiciones = [r for r in self.clips[0]["extra_material_refs"] if self.mats[r][0] == "transitions"]
            self.assertEqual(len(transiciones), 1)
        # El zoom cae donde corresponde: cada fotograma clave está en el tiempo del MATERIAL, o sea
        # inicio de fuente + (tiempo en la línea final − inicio del clip) × velocidad, sin salirse de la fuente.
        plan = M["planes"]["rapido"]["zooms"][0]
        con_zoom = [s for s in self.clips if s["common_keyframes"]]
        self.assertEqual(len(con_zoom), 2 if M["conservados"] > 1 else 1)
        primero = con_zoom[0]
        puntos = primero["common_keyframes"][0]["keyframe_list"]
        entrada = round(plan["desde"] * 30) * 1_000_000 // 30
        esperado = primero["source_timerange"]["start"] + round((entrada - primero["target_timerange"]["start"]) * 1.5)
        self.assertEqual(puntos[0]["time_offset"], esperado)
        self.assertEqual(puntos[0]["values"], [1.0])
        for s in con_zoom:
            fuente = s["source_timerange"]
            for p in s["common_keyframes"][0]["keyframe_list"]:
                self.assertTrue(fuente["start"] <= p["time_offset"] <= fuente["start"] + fuente["duration"])
                self.assertTrue(1.0 <= p["values"][0] <= 1.2 + 1e-9)
        if len(con_zoom) == 2:  # el valor es continuo al cruzar el corte
            self.assertAlmostEqual(con_zoom[0]["common_keyframes"][0]["keyframe_list"][-1]["values"][0],
                                   con_zoom[1]["common_keyframes"][0]["keyframe_list"][0]["values"][0])

    def test_info_con_plan_muestra_los_limites_finales(self):
        corrida = correr("--origen", M["origen"], "--linea", M["linea"], "--info", "--plan", M["plan_rapido"])
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertIn("Línea de tiempo FINAL según «principal» del plan", corrida.stdout)
        self.assertIn(f"({M['conservados']} de {len(self.antes)} clips), velocidad ×1.5", corrida.stdout)
        self.assertIn(f"Pista 0: video (sin nombre), {M['conservados']} segmento(s)", corrida.stdout)
        b, a = self.clips[0], self.antes[0]
        self.assertIn(f"{b['target_timerange']['start'] / 1e6:8.3f} → {fin(b) / 1e6:8.3f} s  ×1.5  original "
                      f"{a['target_timerange']['start'] / 1e6:8.3f}–{fin(a) / 1e6:8.3f}", corrida.stdout)
        self.assertEqual(huellas(M["origen"]), M["huellas_antes"])
        sin_cambios = correr("--origen", M["origen"], "--linea", M["linea"], "--info", "--plan", M["plan_sin_tocar"])
        self.assertIn("la línea de tiempo final es esta misma", sin_cambios.stdout)

    def test_solo_recorte_corre_los_clips_al_segundo_cero(self):
        if "corrida_recorte" not in M:
            self.skipTest("el borrador de muestra tiene menos de 4 clips")
        self.assertEqual(M["corrida_recorte"].returncode, 0, M["corrida_recorte"].stderr)
        d = json.loads((M["carpeta_recorte"] / "draft_info.json").read_text())
        clips, medio = d["tracks"][0]["segments"], self.antes[1:-1]
        self.assertEqual([s["id"] for s in clips], [s["id"] for s in medio])
        corrimiento = medio[0]["target_timerange"]["start"]
        for a, b in zip(medio, clips):
            self.assertEqual(b["target_timerange"], {"start": a["target_timerange"]["start"] - corrimiento,
                                                    "duration": a["target_timerange"]["duration"]})
            self.assertEqual({k: v for k, v in a.items() if k != "target_timerange"},
                             {k: v for k, v in b.items() if k != "target_timerange"})
        self.assertEqual(clips[0]["target_timerange"]["start"], 0)
        self.assertEqual(d["duration"], fin(clips[-1]))

    def test_los_fotogramas_clave_que_ya_tenia_un_clip_no_se_mueven(self):
        # Están en el tiempo del material: con otra velocidad siguen cayendo sobre el mismo momento del clip.
        plan = M["tmp"] / "plan-claves.json"
        plan.write_text(json.dumps({"principal": {"velocidad": 1.5}, "zooms": [
            {"desde": 0, "hasta": M["base"]["duration"] / 1.5e6 - 0.1, "escala_desde": 1.0, "escala_hasta": 1.1}]}))
        corrida = correr("--origen", M["origen_claves"], "--linea", M["linea"], "--plan", plan,
                         "--nombre", "ZZ prueba capas claves (test)", "--probar", M["salida"])
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        d = json.loads((M["salida"] / "ZZ prueba capas claves (test)" / "draft_info.json").read_text())
        clip = next(s for s in d["tracks"][0]["segments"] if s["id"] == M["clip_con_claves"])
        self.assertEqual(clip["common_keyframes"], M["claves_del_usuario"])
        self.assertEqual(clip["speed"], 1.5)
        fuente = clip["source_timerange"]
        for p in clip["common_keyframes"][0]["keyframe_list"]:
            self.assertTrue(fuente["start"] <= p["time_offset"] <= fuente["start"] + fuente["duration"])
        self.assertIn("ya tiene fotogramas clave de escala hechos en CapCut; no se tocó", corrida.stdout)


class OtrasPistasDelBorrador(unittest.TestCase):
    """Recorte y velocidad sobre un borrador que ya trae pistas propias (acá, una copia hecha por la herramienta)."""

    @classmethod
    def setUpClass(cls):
        principal = pista_principal(M["base"])["segments"]
        if len(principal) < 3:
            raise unittest.SkipTest("el borrador de muestra tiene menos de 3 clips")
        cls.corte = fin(principal[-2]) / 1e6          # el recorte deja fuera el último clip
        cls.total = M["base"]["duration"] / 1e6
        dentro = {"desde": 0.3, "hasta": 0.9, "texto": "queda", "pista": "propia"}
        fuera = {"desde": cls.corte + 0.1, "hasta": min(cls.corte + 0.6, cls.total), "texto": "se va", "pista": "propia"}
        cruza = {"desde": cls.corte - 0.4, "hasta": cls.corte + 0.2, "texto": "cruza", "pista": "propia"}
        sonido = {"archivo": "medios/tono.wav", "en": 0.2}
        cls.origenes = {}
        for nombre, plan in (("textos", {"textos": [dentro, fuera]}), ("cruza", {"textos": [dentro, cruza]}),
                             ("sonido", {"textos": [dentro, fuera], "sonidos": [sonido]})):
            archivo = M["tmp"] / f"plan-otras-{nombre}.json"
            archivo.write_text(json.dumps(plan, ensure_ascii=False))
            corrida = correr("--origen", M["origen"], "--linea", M["linea"], "--plan", archivo,
                             "--nombre", f"ZZ otras {nombre} (test)", "--probar", M["salida"])
            if corrida.returncode != 0:
                raise AssertionError(corrida.stdout + corrida.stderr)
            cls.origenes[nombre] = M["salida"] / f"ZZ otras {nombre} (test)"

    def aplicar(self, origen, principal, nombre):
        archivo = M["tmp"] / "plan-otras.json"
        archivo.write_text(json.dumps({"principal": principal}))
        corrida = correr("--origen", self.origenes[origen], "--plan", archivo, "--nombre", nombre,
                         "--probar", M["salida"])
        return corrida, M["salida"] / nombre

    def test_recorte_quita_lo_de_afuera_y_conserva_lo_de_adentro(self):
        corrida, carpeta = self.aplicar("sonido", {"hasta": self.corte}, "ZZ otras recortado (test)")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        d = json.loads((carpeta / "draft_info.json").read_text())
        revisar_estructura(self, d)
        pistas = {t["name"]: t for t in d["tracks"] if t.get("name")}
        textos = [json.loads(m["content"])["text"] for m in d["materials"]["texts"]]
        self.assertEqual(textos, ["queda"])  # el texto de afuera se fue con su material
        self.assertEqual([s["target_timerange"] for s in pistas["propia"]["segments"]],
                         [{"start": 300_000, "duration": 600_000}])
        self.assertEqual(len(pistas["sfx"]["segments"]), 1)
        self.assertEqual(d["duration"], round(self.corte * 1e6))

    def test_recorte_falla_si_un_elemento_cruza_el_limite(self):
        corrida, carpeta = self.aplicar("cruza", {"hasta": self.corte}, "ZZ otras cruza recortado (test)")
        self.assertEqual(corrida.returncode, 2)
        self.assertIn("cruza el recorte", corrida.stderr)
        self.assertIn("«propia»", corrida.stderr)
        self.assertFalse(carpeta.exists())

    def test_velocidad_corre_los_textos_y_falla_con_audio_propio(self):
        corrida, carpeta = self.aplicar("textos", {"velocidad": 1.5}, "ZZ otras rapido (test)")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        d = json.loads((carpeta / "draft_info.json").read_text())
        revisar_estructura(self, d)
        queda = next(t for t in d["tracks"] if t.get("name") == "propia")["segments"][0]["target_timerange"]
        primero = pista_principal(M["base"])["segments"][0]
        if fin(primero) >= 900_000 and primero["target_timerange"]["start"] == 0 and primero["speed"] == 1.0:
            self.assertEqual(queda, {"start": 200_000, "duration": 400_000})  # 0,3–0,9 s pasa a 0,2–0,6 s
        con_audio, carpeta = self.aplicar("sonido", {"velocidad": 1.5}, "ZZ otras sonido rapido (test)")
        self.assertEqual(con_audio.returncode, 2)
        self.assertIn("otras pistas con audio o video propio", con_audio.stderr)
        self.assertFalse(carpeta.exists())


def foto_1203():
    """Foto del borrador «1203» en la carpeta temporal (una sola vez), con sus líneas de tiempo leídas."""
    if "origen_1203" in M:
        return M["origen_1203"]
    if not (ORIGEN_1203 / "Timelines/project.json").is_file():
        raise unittest.SkipTest(f"no existe el borrador de muestra {ORIGEN_1203}")
    destino = M["tmp"] / "origen_1203" / ORIGEN_1203.name
    if not foto_del_origen(destino, ORIGEN_1203):
        raise unittest.SkipTest(f"{ORIGEN_1203} no se puede leer (¿cifrado, o CapCut lo está guardando?)")
    proyecto = json.loads((destino / "Timelines/project.json").read_text())
    M["lineas_1203"] = {t["name"]: json.loads((destino / "Timelines" / t["id"] / "draft_info.json").read_text())
                        for t in proyecto["timelines"] if not t.get("is_marked_delete")}
    M["huellas_1203"] = huellas(destino)
    M["origen_1203"] = destino
    return destino


def linea_1203(clave):
    """Nombre de la línea del borrador «1203» para esta prueba; se salta si no se indicó o no está."""
    nombre = LINEAS_1203[clave]
    if not nombre:
        raise unittest.SkipTest(f"falta CAPAS_LINEA_{clave.upper()}: el nombre de la línea de tiempo de muestra")
    foto_1203()
    if nombre not in M["lineas_1203"]:
        raise unittest.SkipTest(f"el borrador {ORIGEN_1203} no tiene la línea «{nombre}»")
    return nombre


def con_1203(linea, plan, nombre):
    """Corre la herramienta sobre la foto de «1203» con un plan escrito junto a los medios de prueba."""
    archivo = M["tmp"] / f"plan-1203-{nombre}.json"
    archivo.write_text(json.dumps(plan, ensure_ascii=False))
    corrida = correr("--origen", foto_1203(), "--linea", linea, "--plan", archivo, "--nombre", f"ZZ 1203 {nombre} (test)",
                     "--probar", M["salida"])
    return corrida, M["salida"] / f"ZZ 1203 {nombre} (test)", archivo


class VelocidadesColorYFundidos(unittest.TestCase):
    """Línea CAPAS_LINEA_VARIOS_CLIPS (varios clips): velocidad por clip, color con compensación y B-roll con
    fundidos encadenados."""

    LOOK = {"contrast": 0.35, "saturation": 0.2, "white": -0.9}

    @classmethod
    def setUpClass(cls):
        cls.linea = linea_1203("varios_clips")
        cls.base = M["lineas_1203"][cls.linea]
        cls.antes = pista_principal(cls.base)["segments"]
        cls.factores = [1.0 if n % 2 == 0 else 1.1 for n in range(len(cls.antes))]
        cls.plan = {
            "principal": {"velocidades": cls.factores},
            "color": {"look": cls.LOOK, "compensar": True, "pistas": ["principal", "broll"]},
            "zooms": [{"desde": 4, "hasta": 6, "escala_desde": 1.0, "escala_hasta": 1.2}],
            "capas": [
                {"archivo": "medios/horizontal.mp4", "desde": 1, "hasta": 3, "pista": "broll", "ajuste": "cubrir",
                 "fundido_entrada": 0.3, "escala_hasta": 1.1},
                {"archivo": "medios/clip.mp4", "desde": 2.5, "hasta": 4.5, "pista": "broll", "fundido_entrada": 0.5,
                 "entrada_pop": 0.2},
                {"archivo": "medios/horizontal.mp4", "desde": 4.0, "hasta": 6.0, "pista": "broll",
                 "fundido_entrada": 0.5, "fundido_salida": 0.4},
                {"archivo": "medios/hlg.mp4", "desde": 8, "hasta": 10, "pista": "broll"},
                {"archivo": "medios/tarjeta.png", "desde": 11, "hasta": 12, "pista": "flashes",
                 "fundido_entrada": 0.8, "fundido_salida": 0.8},
            ],
        }
        cls.corrida, cls.carpeta, cls.archivo_plan = con_1203(cls.linea, cls.plan, "varios")
        if cls.corrida.returncode != 0:
            raise AssertionError(f"la herramienta falló:\n{cls.corrida.stdout}\n{cls.corrida.stderr}")
        cls.salida = cls.corrida.stdout
        cls.d = json.loads((cls.carpeta / "draft_info.json").read_text())
        cls.mats = materiales_por_id(cls.d)
        cls.clips = cls.d["tracks"][0]["segments"]
        cls.capas = sorted((s for t in cls.d["tracks"] if (t.get("name") or "").startswith(("broll", "flashes"))
                            for s in t["segments"]), key=lambda s: s["target_timerange"]["start"])
        cls.cuadro = 1_000_000 // 30

    def ajuste(self, segmento):
        return {self.mats[r][1]["type"]: self.mats[r][1]["value"] for r in segmento["extra_material_refs"]
                if self.mats[r][0] == "effects"}

    def test_velocidad_por_clip_seguidos_y_con_el_origen_intacto(self):
        revisar_estructura(self, self.d)
        revisar_cortes(self, pista_principal(self.base), self.d["tracks"][0], self.plan)
        cursor, exacto = 0, 0.0
        for a, b, factor in zip(self.antes, self.clips, self.factores):
            self.assertEqual(a["source_timerange"], b["source_timerange"])
            self.assertEqual(b["speed"], round(a["speed"] * factor, 6))
            self.assertFalse(b["is_tone_modify"])
            velocidades = [self.mats[r][1]["speed"] for r in b["extra_material_refs"] if self.mats[r][0] == "speeds"]
            self.assertEqual(velocidades, [b["speed"]])
            tramo = b["target_timerange"]
            self.assertEqual(tramo["start"], cursor, "hay un hueco o un solape entre clips")
            cursor = tramo["start"] + tramo["duration"]
            exacto += b["source_timerange"]["duration"] / b["speed"]
            self.assertLessEqual(abs(cursor - exacto), self.cuadro)
        suma = sum(a["source_timerange"]["duration"] / (a["speed"] * f) for a, f in zip(self.antes, self.factores))
        self.assertEqual(self.d["duration"], cursor)
        self.assertLessEqual(abs(self.d["duration"] - suma), self.cuadro * len(self.clips))
        self.assertIn("velocidades por clip (×1, ×1.1", self.salida)
        self.assertEqual(huellas(M["origen_1203"]), M["huellas_1203"])

    def test_los_zooms_caen_en_el_tiempo_del_material(self):
        con_zoom = [s for s in self.clips if s["common_keyframes"]]
        self.assertTrue(con_zoom)
        for s in con_zoom:
            fuente = s["source_timerange"]
            for p in s["common_keyframes"][0]["keyframe_list"]:
                self.assertTrue(fuente["start"] <= p["time_offset"] <= fuente["start"] + fuente["duration"])

    def test_cada_clip_principal_tiene_el_ajuste_con_la_forma_de_capcut(self):
        plantilla = capas_capcut.PLANTILLAS["ajuste_color"]
        tipos = [t[0] for t in plantilla["tipos"]]
        for a, b in zip(self.antes, self.clips):
            refs = b["extra_material_refs"]
            nuevos = [r for r in refs if r not in a["extra_material_refs"]]
            self.assertEqual([self.mats[r][1]["type"] for r in nuevos], tipos)
            # Como en «1122 LOOK 00»: después de velocidad y marcador, antes del lienzo; el resto igual.
            self.assertEqual([r for r in refs if r not in nuevos], a["extra_material_refs"])
            self.assertEqual(refs[2:2 + len(tipos)], nuevos)
            for r in nuevos:
                efecto = self.mats[r][1]
                self.assertEqual(set(efecto), set(plantilla["efecto"]))
                self.assertEqual(efecto["effect_id"], "7501974767453474064")
                if efecto["type"] != "lut":
                    self.assertTrue(efecto["path"].startswith(str(capas_capcut.DATOS_CAPCUT)))
                self.assertTrue(-1.0 <= efecto["value"] <= 1.0)
            valores = self.ajuste(b)
            self.assertEqual((valores["contrast"], valores["saturation"]), (0.35, 0.2))  # la compensación no los toca
            self.assertTrue(-1.0 <= valores["white"] <= -0.9)
            self.assertTrue(b["enable_adjust"])
        self.assertIn("Ajuste de color: 13 clip(s), 12 con compensación medida", self.salida)

    def test_broll_con_ajuste_y_hlg_sin_compensacion(self):
        broll, hlg, flash = self.capas[:3], self.capas[3], self.capas[4]
        for s in broll:
            self.assertEqual(len(self.ajuste(s)), len(capas_capcut.PLANTILLAS["ajuste_color"]["tipos"]))
        self.assertEqual({k: v for k, v in self.ajuste(hlg).items() if k not in ("lut", "smart_color_adjust")},
                         capas_capcut.valores_de_ajuste(self.LOOK))
        self.assertIn("en HDR HLG (arib-std-b67) llevan solo el look", self.salida)
        self.assertIn("hlg.mp4", self.salida)
        self.assertEqual(self.ajuste(flash), {})  # la pista «flashes» no lleva color

    def test_fundidos_con_opacidad_y_el_siguiente_encima(self):
        primero, segundo, tercero, _, flash = self.capas
        alfa = lambda s: [(p["time_offset"], p["values"][0]) for k in s["common_keyframes"]
                          if k["property_type"] == "KFTypeAlpha" for p in k["keyframe_list"]]
        self.assertEqual(alfa(primero), [(0, 0.0), (300_000, 1.0)])
        self.assertEqual(alfa(tercero), [(0, 0.0), (500_000, 1.0), (1_600_000, 1.0), (2_000_000, 0.0)])
        # Se combina con «escala_hasta» y «entrada_pop»: un grupo de escala y otro de opacidad.
        for s in (primero, segundo):
            self.assertEqual(sorted(k["property_type"] for k in s["common_keyframes"]), ["KFTypeAlpha", "KFTypeScaleX"])
        # Cada clip que entra con fundido queda en una pista más arriba que el que tapa.
        indice = lambda s: next(n for n, t in enumerate(self.d["tracks"]) if s in t["segments"])
        self.assertLess(indice(primero), indice(segundo))
        self.assertLess(indice(segundo), indice(tercero))
        self.assertEqual(self.d["tracks"][indice(tercero)]["name"], "broll_3")
        self.assertEqual(alfa(flash), [(0, 0.0), (500_000, 1.0), (1_000_000, 0.0)])
        self.assertIn("los fundidos suman más que la capa", self.salida)

    def test_info_con_velocidades_muestra_los_limites_finales(self):
        corrida = correr("--origen", M["origen_1203"], "--linea", self.linea, "--info", "--plan",
                         self.archivo_plan)
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertIn("Línea de tiempo FINAL según «principal» del plan: velocidades por clip", corrida.stdout)
        b, a = self.clips[1], self.antes[1]
        self.assertIn(f"{b['target_timerange']['start'] / 1e6:8.3f} → {fin(b) / 1e6:8.3f} s  ×1.1  original "
                      f"{a['target_timerange']['start'] / 1e6:8.3f}–{fin(a) / 1e6:8.3f}", corrida.stdout)

    def test_acotado_a_menos_uno_y_uno(self):
        valores = capas_capcut.valores_de_ajuste({"white": -0.9, "contrast": 0.95},
                                                 {"white": -0.25, "contrast": 0.1, "brightness": 0.05})
        self.assertEqual((valores["white"], valores["contrast"], valores["brightness"]), (-1.0, 1.0, 0.05))
        self.assertEqual(valores["fade"], 0.0)


class VozEnOffYTextosQuitados(unittest.TestCase):
    """Línea CAPAS_LINEA_VOZ_EN_OFF: un clip y una pista de voz en off propia del borrador."""

    @classmethod
    def setUpClass(cls):
        cls.linea = linea_1203("voz_en_off")
        cls.base = M["lineas_1203"][cls.linea]
        cls.plan = {"quitar_textos": ["Texto predeterminado", "No está"],
                    "textos": [{"desde": 1, "hasta": 2, "texto": "nuevo", "pista": "titulos"}],
                    "color": {"look": {"contrast": 0.2}}}
        cls.corrida, cls.carpeta, _ = con_1203(cls.linea, cls.plan, "voz en off")
        if cls.corrida.returncode != 0:
            raise AssertionError(f"la herramienta falló:\n{cls.corrida.stdout}\n{cls.corrida.stderr}")
        cls.d = json.loads((cls.carpeta / "draft_info.json").read_text())

    def textos(self, d):
        return [json.loads(m["content"])["text"] for m in d["materials"].get("texts", [])]

    def test_la_voz_en_off_queda_identica(self):
        revisar_estructura(self, self.d)
        antes = [t for t in self.base["tracks"] if t["type"] == "audio"]
        despues = [t for t in self.d["tracks"] if t["type"] == "audio" and not t.get("name")]
        self.assertTrue(antes and antes[0]["segments"])
        self.assertEqual(despues, antes)
        mats_antes, mats_despues = materiales_por_id(self.base), materiales_por_id(self.d)
        for pista in antes:
            for s in pista["segments"]:
                for ref in [s["material_id"], *s["extra_material_refs"]]:
                    self.assertEqual(mats_despues[ref], mats_antes[ref])
        self.assertEqual(self.d["duration"], self.base["duration"])

    def test_el_texto_de_relleno_se_va_con_sus_materiales_y_nada_mas(self):
        self.assertIn("Texto predeterminado", self.textos(self.base))
        self.assertNotIn("Texto predeterminado", self.textos(self.d))
        self.assertIn("nuevo", self.textos(self.d))
        quitado = next(s for t in self.base["tracks"] if t["type"] == "text" for s in t["segments"])
        mats = materiales_por_id(self.d)
        for ref in [quitado["material_id"], *quitado["extra_material_refs"]]:
            self.assertNotIn(ref, mats)
        # Solo se fueron el texto y sus materiales (y llegó lo del plan).
        ids_antes = set(materiales_por_id(self.base))
        self.assertEqual(ids_antes - set(mats), {quitado["material_id"], *quitado["extra_material_refs"]})
        self.assertEqual(len(self.d["tracks"]), len(self.base["tracks"]) + 1)  # la pista queda; se suma «titulos»
        self.assertIn("Textos del borrador quitados: 1", self.corrida.stdout)
        self.assertIn("no hay ningún texto «No está»", self.corrida.stdout)

    def test_velocidad_falla_por_la_voz_en_off(self):
        corrida, carpeta, _ = con_1203(self.linea, {"principal": {"velocidades": [1.5]}}, "voz en off rapido")
        self.assertEqual(corrida.returncode, 2)
        self.assertIn("otras pistas con audio o video propio", corrida.stderr)
        self.assertIn("la herramienta no cambia su velocidad", corrida.stderr)
        self.assertFalse(carpeta.exists())


class RecorteConBrollEstacionado(unittest.TestCase):
    """Línea CAPAS_LINEA_BROLL_ESTACIONADO: el video en la pista 0 y una segunda pista de video propia con B-roll
    estacionado después del final del video."""

    def test_la_pista_estacionada_se_quita_con_sus_materiales(self):
        linea = linea_1203("broll_estacionado")
        base = M["lineas_1203"][linea]
        principal = pista_principal(base)
        final = fin(principal["segments"][-1])
        estacionadas = [t for t in base["tracks"] if t is not principal and t["segments"]
                        and all(s["target_timerange"]["start"] >= final for s in t["segments"])]
        if not estacionadas:
            self.skipTest(f"«{linea}» ya no tiene B-roll estacionado después del video")
        corrida, carpeta, _ = con_1203(linea, {"principal": {"hasta": final / 1e6}}, "compress")
        self.assertEqual(corrida.returncode, 0, corrida.stdout + corrida.stderr)
        d = json.loads((carpeta / "draft_info.json").read_text())
        revisar_estructura(self, d)
        self.assertEqual(len(d["tracks"]), len(base["tracks"]) - len(estacionadas))
        self.assertEqual(d["tracks"][0], principal)
        self.assertEqual(d["duration"], final)
        mats = materiales_por_id(d)
        for pista in estacionadas:
            for s in pista["segments"]:
                self.assertFalse({s["material_id"], *s["extra_material_refs"]} & set(mats))
        self.assertEqual(corrida.stdout.count("todo quedaba fuera del recorte, se quitó con sus materiales"),
                         len(estacionadas))
        for n, pista in enumerate(d["tracks"]):
            for s in pista["segments"]:
                self.assertEqual(s["track_render_index"], n)


class Rechazos(unittest.TestCase):
    """Lo que la herramienta tiene que rechazar sin escribir nada."""

    def intentar(self, plan, nombre="ZZ prueba capas rechazo (test)"):
        archivo = M["tmp"] / "plan-rechazo.json"
        archivo.write_text(json.dumps(plan, ensure_ascii=False))
        corrida = correr("--origen", M["origen"], "--linea", M["linea"], "--plan", archivo, "--nombre", nombre,
                         "--probar", M["salida"])
        return corrida, M["salida"] / nombre

    def test_no_sobrescribe_una_copia_que_ya_existe(self):
        antes = huellas(M["carpeta_completo"])
        corrida, _ = self.intentar({"textos": [{"desde": 0, "hasta": 1, "texto": "hola"}]}, NOMBRE_COMPLETO)
        self.assertEqual(corrida.returncode, 2)
        self.assertIn("Ya existe", corrida.stderr)
        self.assertEqual(huellas(M["carpeta_completo"]), antes)

    def test_planes_con_errores(self):
        casos = {
            "clave desconocida": {"textos": [{"desde": 0, "hasta": 1, "texto": "hola", "borde": 1}]},
            "no existe el archivo": {"sonidos": [{"archivo": "medios/no-esta.wav", "en": 1}]},
            "no se conoce": {"textos": [{"desde": 0, "hasta": 1, "texto": "hola", "entrada": "Explosión"}]},
            "no aparece en el texto": {"textos": [{"desde": 0, "hasta": 1, "texto": "hola",
                                                   "resaltar": [{"palabra": "chao"}]}]},
            "la línea de tiempo dura": {"textos": [{"desde": 9999, "hasta": 10000, "texto": "tarde"}]},
            "#RRGGBB": {"textos": [{"desde": 0, "hasta": 1, "texto": "hola", "color": "rojo"}]},
            "no tiene audio": {"sonidos": [{"archivo": "medios/tarjeta.png", "en": 1}]},
            "no hay un corte": {"flashes": [{"en": 0.5, "modo": "transicion"}]},
            "no coincide con los límites": {"principal": {"tramos": [{"desde": 0.5, "hasta": 1.0, "volumen": 0}]}},
            "«velocidades», «volumen» o «tramos»": {"principal": {}},
            "no las dos": {"principal": {"velocidad": 1.1, "velocidades": [1.0]}},
            "una velocidad por clip": {"principal": {"velocidades": [1.0]}},
            "«velocidades[0]» vale 4 y tiene que estar entre 0.5 y 3.0": {"principal": {"velocidades": [4] + [1.0] * (
                len(pista_principal(M["base"])["segments"]) - 1)}},
            "clave desconocida exposure": {"color": {"look": {"exposure": 0.2}}},
            "«contrast» vale 1.5 y tiene que estar entre -1 y 1": {"color": {"look": {"contrast": 1.5}}},
            "«pistas» tiene que ser una lista": {"color": {"look": {"contrast": 0.1}, "pistas": ["todo"]}},
            "indica valores en «look» o «compensar»": {"color": {}},
            "lista de textos exactos": {"quitar_textos": "Texto predeterminado"},
            "clave desconocida x_hasta": {"capas": [{"archivo": "medios/clip.mp4", "desde": 0, "x_hasta": 0.5}]},
            "«hasta» vale 1.000 s y no cae en un límite de clip": {"principal": {"hasta": 1.0}},
            "«desde» vale 0.500 s y no cae en un límite de clip": {"principal": {"desde": 0.5}},
            "tiene que estar entre 0.5 y 3.0": {"principal": {"velocidad": 5}},
            "tiene que estar entre 0 y 10": {"principal": {"volumen": 11}},
            "no se conoce «Arcoíris»": {"textos": [{"desde": 0, "hasta": 1, "texto": "hola", "efecto": "Arcoíris"}]},
            "solo valen para los efectos de brillo": {"textos": [{"desde": 0, "hasta": 1, "texto": "hola",
                                                              "efecto": {"nombre": "fuego", "color": "#FF0000"}}]},
            "clave desconocida salida": {"textos": [{"desde": 0, "hasta": 1, "texto": "hola", "salida": "fundido"}]},
            "clave desconocida entrada": {"capas": [{"archivo": "medios/clip.mp4", "desde": 0, "entrada": "zoom"}]},
            "puede ser encajar o cubrir": {"capas": [{"archivo": "medios/clip.mp4", "desde": 0, "ajuste": "llenar"}]},
        }
        for n, (mensaje, plan) in enumerate(casos.items()):
            with self.subTest(mensaje):
                corrida, carpeta = self.intentar(plan, f"ZZ prueba capas rechazo {n} (test)")
                self.assertEqual(corrida.returncode, 2, corrida.stdout + corrida.stderr)
                self.assertIn(mensaje, corrida.stderr)
                self.assertFalse(carpeta.exists(), "quedó una copia a medio escribir")

    def test_pide_la_linea_cuando_hay_varias(self):
        proyecto = json.loads((M["origen"] / "Timelines/project.json").read_text())
        if len([t for t in proyecto["timelines"] if not t.get("is_marked_delete")]) < 2:
            self.skipTest("el borrador de muestra tiene una sola línea de tiempo")
        corrida = correr("--origen", M["origen"], "--plan", M["plan_sin_tocar"], "--nombre", "ZZ sin linea (test)",
                         "--probar", M["salida"])
        self.assertEqual(corrida.returncode, 2)
        self.assertIn("--linea", corrida.stderr)
        self.assertFalse((M["salida"] / "ZZ sin linea (test)").exists())


class ModoReal(unittest.TestCase):
    """Sin --probar, pero con HOME apuntando a una carpeta temporal: la «carpeta de CapCut» es de mentira
    y `pgrep` es un sustituto que dice si CapCut está abierto o no. La carpeta real no se toca."""

    @classmethod
    def setUpClass(cls):
        cls.casa = M["tmp"] / "casa"
        cls.drafts = cls.casa / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
        cls.drafts.mkdir(parents=True)
        cls.bin = M["tmp"] / "bin"
        cls.bin.mkdir()

    def correr(self, capcut_abierto, nombre):
        sustituto = self.bin / "pgrep"
        sustituto.write_text(f"#!/bin/sh\nexit {0 if capcut_abierto else 1}\n")
        sustituto.chmod(0o755)
        entorno = {**os.environ, "HOME": str(self.casa), "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}"}
        return subprocess.run([sys.executable, str(HERRAMIENTA), "--origen", str(M["origen"]), "--linea", M["linea"],
                               "--plan", str(M["plan_completo"]), "--nombre", nombre],
                              capture_output=True, text=True, env=entorno)

    def test_se_niega_con_capcut_abierto(self):
        corrida = self.correr(True, "ZZ con capcut abierto")
        self.assertEqual(corrida.returncode, 2)
        self.assertIn("CapCut está abierto", corrida.stderr)
        self.assertFalse((self.drafts / "ZZ con capcut abierto").exists())

    def test_crea_la_copia_y_no_la_sobrescribe(self):
        nombre = "ZZ copia real de mentira"
        corrida = self.correr(False, nombre)
        self.assertEqual(corrida.returncode, 0, corrida.stdout + corrida.stderr)
        copia = self.drafts / nombre
        d = json.loads((copia / "draft_info.json").read_text())
        meta = json.loads((copia / "draft_meta_info.json").read_text())
        self.assertEqual((meta["draft_name"], meta["draft_fold_path"], meta["draft_root_path"]),
                         (nombre, str(copia), str(self.drafts)))
        nombres = {t["name"] for t in d["tracks"] if t.get("name")}
        self.assertTrue({"gancho", "subtitulos", "capas", "sfx", "musica", "flashes"} <= nombres)
        nuevos = [m["path"] for tipo in ("videos", "audios") for m in d["materials"][tipo]
                  if "/assets/capas/" in m["path"]]
        self.assertEqual(len(nuevos), 7 + (1 if M["corte"] else 0))  # el flash del corte es otra tarjeta blanca
        self.assertTrue(all(Path(r).is_file() and Path(r).is_relative_to(copia) for r in nuevos))
        # En esta casa de mentira no está la caché de CapCut: los textos quedan sin animación y el flash
        # del corte pasa a ser una tarjeta blanca, con aviso.
        self.assertIn("no está en la caché de CapCut", corrida.stdout)
        self.assertIn("el efecto «neón brillante» no está en la caché", corrida.stdout)
        self.assertEqual(d["materials"].get("effects", []), M["base"]["materials"].get("effects", []))
        self.assertEqual(d["materials"].get("transitions", []), M["base"]["materials"].get("transitions", []))
        self.assertTrue(all(not m["animations"] for m in d["materials"]["material_animations"]
                            if m["id"] not in materiales_por_id(M["base"])))
        if M["corte"]:
            self.assertEqual(len(next(t for t in d["tracks"] if t.get("name") == "flashes")["segments"]), 2)

        antes = huellas(copia)
        otra = self.correr(False, nombre)
        self.assertEqual(otra.returncode, 2)
        self.assertIn("Ya existe", otra.stderr)
        self.assertEqual(huellas(copia), antes)
        self.assertEqual(huellas(M["origen"]), M["huellas_antes"])
        self.assertFalse((DRAFTS / nombre).exists())

    def test_probar_no_acepta_la_carpeta_de_capcut(self):
        corrida = correr("--origen", M["origen"], "--linea", M["linea"], "--plan", M["plan_sin_tocar"],
                         "--nombre", "ZZ probar en capcut (test)", "--probar", DRAFTS)
        self.assertEqual(corrida.returncode, 2)
        self.assertIn("--probar no puede apuntar", corrida.stderr)
        self.assertFalse((DRAFTS / "ZZ probar en capcut (test)").exists())


class Info(unittest.TestCase):
    def test_info_muestra_lineas_pistas_y_segmentos(self):
        corrida = correr("--origen", M["origen"], "--info")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertIn(f"Línea de tiempo «{M['linea']}»", corrida.stdout)
        principal = pista_principal(M["base"])
        self.assertIn(f"Pista 0: video (sin nombre), {len(principal['segments'])} segmento(s)", corrida.stdout)
        ruta = materiales_por_id(M["base"])[principal["segments"][0]["material_id"]][1]["path"]
        self.assertIn(ruta, corrida.stdout)
        self.assertEqual(huellas(M["origen"]), M["huellas_antes"])



class PrimerClipEnCero(unittest.TestCase):
    """Línea CAPAS_LINEA_EMPIEZA_TARDE, cuyo primer clip no empieza en 0: con velocidad por clip, el primer clip queda en 0,
    igual que en transcribir_linea.py, así no hay cuadros negros al empezar."""

    def test_el_primer_clip_empieza_en_cero(self):
        linea = linea_1203("empieza_tarde")
        antes = pista_principal(M["lineas_1203"][linea])["segments"]
        if not antes[0]["target_timerange"]["start"]:
            self.skipTest("el primer clip ya empieza en 0")
        corrida, copia, _ = con_1203(linea, {"principal": {"velocidades": [1.05] * len(antes)}}, "cero")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        despues = pista_principal(json.loads((copia / "draft_info.json").read_text()))["segments"]
        self.assertEqual(despues[0]["target_timerange"]["start"], 0)
        for a, b in zip(despues, despues[1:]):
            self.assertEqual(a["target_timerange"]["start"] + a["target_timerange"]["duration"], b["target_timerange"]["start"])
        self.assertIn(f"empezaba en {antes[0]['target_timerange']['start'] / 1e6:.3f} s", corrida.stdout + corrida.stderr)


class CompactarSinCambiarVelocidad(unittest.TestCase):
    """Con todas las velocidades en 1, la pista principal se compacta igual (primer clip en 0, sin huecos), como
    la deja transcribir_linea.py; y el color no toca los trazos rojos con transparencia."""

    def test_velocidad_1_cierra_los_huecos_y_el_color_no_va_en_los_trazos(self):
        linea = linea_1203("con_huecos")
        antes = pista_principal(M["lineas_1203"][linea])["segments"]
        huecos = [b["target_timerange"]["start"] - (a["target_timerange"]["start"] + a["target_timerange"]["duration"])
                  for a, b in zip(antes, antes[1:])]
        if not any(h > 0 for h in huecos):
            self.skipTest("la línea ya no tiene huecos")
        circulo = AQUI / "overlays" / "circulo-rojo.mov"
        plan = {"principal": {"velocidades": [1.0] * len(antes)},
                "color": {"look": {"contrast": 0.2}, "compensar": True, "pistas": ["principal", "broll"]},
                "capas": [{"archivo": str(circulo), "desde": 2.0, "hasta": 3.6, "pista": "trazos", "volumen": 0}]}
        corrida, copia, _ = con_1203(linea, plan, "huecos")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        d = json.loads((copia / "draft_info.json").read_text())
        despues = pista_principal(d)["segments"]
        self.assertEqual(despues[0]["target_timerange"]["start"], 0)
        for a, b in zip(despues, despues[1:]):
            self.assertEqual(a["target_timerange"]["start"] + a["target_timerange"]["duration"], b["target_timerange"]["start"])
        self.assertEqual([s["source_timerange"] for s in despues], [s["source_timerange"] for s in antes])
        efectos = {m["id"]: m["type"] for m in d["materials"]["effects"]}
        trazo = next(t for t in d["tracks"] if t.get("name") == "trazos")["segments"][0]
        self.assertFalse([r for r in trazo["extra_material_refs"] if efectos.get(r) == "contrast"])
        self.assertTrue(any(efectos.get(r) == "contrast" for r in despues[0]["extra_material_refs"]))

if __name__ == "__main__":
    unittest.main()
