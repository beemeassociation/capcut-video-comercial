"""Pruebas de armar_plan.py. Correr con:  python3 -m unittest -v test_armar_plan   (desde esta carpeta)

Usa palabras y cortes inventados y clips mínimos generados con ffmpeg en una carpeta temporal. La última
prueba aplica el plan con capas_capcut.py --probar sobre una foto del borrador «1202», también en la
carpeta temporal. Nunca escribe en la carpeta de borradores de CapCut.

Variables de entorno:
  CAPAS_ORIGEN_PRUEBA=/ruta/a/otro/borrador   usa otro borrador como muestra
  ARMAR_CONSERVAR=1                            no borra la carpeta temporal y muestra su ruta
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(AQUI))
import armar_plan as ap  # noqa: E402

DRAFTS = Path.home() / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
ORIGEN_REAL = Path(os.environ.get("CAPAS_ORIGEN_PRUEBA") or DRAFTS / "1202")
LINEA = "Línea de tiempo 01"
CUADRO = 1 / ap.FPS
M = {}


def setUpModule():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise unittest.SkipTest("hace falta ffmpeg y ffprobe para generar los medios de prueba")
    tmp = Path(tempfile.mkdtemp(prefix="armar-plan-test-")).resolve()
    M["tmp"] = tmp
    medios = tmp / "medios"
    medios.mkdir()
    lavfi = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    for nombre, color in (("broll_a.mp4", "red"), ("broll_b.mp4", "green"), ("broll_c.mp4", "blue")):
        subprocess.run(lavfi + [f"color=c={color}:s=180x320:r=30:d=12", "-pix_fmt", "yuv420p", str(medios / nombre)],
                       check=True)
    for nombre, volumen in (("voz_fuerte.mp4", 1.0), ("voz_baja.mp4", 0.1)):   # dos tomas a distinto nivel
        subprocess.run(lavfi + ["color=c=gray:s=180x320:r=30:d=20", "-f", "lavfi", "-i",
                                f"sine=frequency=300:duration=20,volume={volumen}", "-shortest", "-pix_fmt", "yuv420p",
                                str(medios / nombre)], check=True)
    subprocess.run(lavfi + ["sine=frequency=220:duration=90", str(medios / "cancion.wav")], check=True)
    M["medios"] = medios
    M["datos"] = datos_de_prueba(40.0, [(0, 10, "voz_fuerte.mp4"), (10, 25, "voz_baja.mp4"), (25, 40, "voz_fuerte.mp4")])
    M["plan"], M["informe"] = ap.armar(M["datos"], guia_de_prueba(banco_grande()), medios, medir=medida_falsa)
    M["plan_d"], M["informe_d"] = ap.armar(M["datos"], guia_de_prueba(banco_grande(), subtitulos="dispersos",
                                                                    clics="normal"), medios, medir=medida_falsa)


def tearDownModule():
    tmp = M.get("tmp")
    if tmp and os.environ.get("ARMAR_CONSERVAR"):
        print(f"\nCarpeta temporal conservada: {tmp}")
    elif tmp:
        shutil.rmtree(tmp, ignore_errors=True)


def medida_falsa(archivo, rangos):
    """Una voz «medida» sin llamar a ffmpeg: una toma a −30 LUFS y otra tan baja que la ganancia llega al tope."""
    return -30.0 if "fuerte" in str(archivo) else -40.0


def datos_de_prueba(total, cortes, velocidad=1.0, principal=None):
    """Palabras cada 0,32 s de habla, con una coma cada cinco, un punto y una pausa cada diez. Cortes inventados.

    Con `velocidad`, todo va en tiempo final: las palabras se dicen más rápido y cada corte usa más fuente
    de la que dura en la línea de tiempo, como lo deja transcribir_linea.py.
    """
    palabras, t, n = [], 0.0, 0
    while t + 0.3 / velocidad < total - 0.4:
        n += 1
        texto = f"palabra{n}" if n % 7 else "emprendimiento"
        if n % 10 == 0:
            texto += "."
        elif n % 5 == 0:
            texto += ","
        palabras.append({"desde": round(t, 2), "hasta": round(t + 0.26 / velocidad, 2), "palabra": texto})
        t += (0.32 + (0.5 if n % 10 == 0 else 0)) / velocidad
    datos = {"borrador": "prueba", "linea": "única", "duracion": total, "palabras": palabras,
             "cortes": [{"desde": a, "hasta": b, "archivo": str(M["medios"] / archivo), "fuente_desde": 0.5,
                         "fuente_dura": round(min((b - a) * velocidad, 15.0), 3), "velocidad": velocidad,
                         "volumen": 1.0} for a, b, archivo in cortes]}
    if principal is not None:
        datos["principal"] = principal
    return datos


def tipo_de(texto):
    """«sub» para los subtítulos de cualquiera de los dos modos; si no, el nombre de la pista."""
    return "sub" if texto["pista"].startswith("sub") else texto["pista"]


def grandes_de(plan):
    return sorted((t for t in plan["textos"] if t["pista"] == "palabras"), key=lambda t: t["desde"])


def clics_de(plan):
    """Los sonidos de la familia de los clics, en orden: (golpe, nombre del archivo)."""
    return sorted((ap.golpe_de(s), Path(s["archivo"]).stem) for s in plan["sonidos"]
                  if Path(s["archivo"]).stem in ap.CLICS)


def banco_grande():
    """36 planos de 1,6 s sacados de tres clips; algunos con tema, ventana o sonido."""
    banco = []
    for i in range(36):
        plano = {"archivo": ("broll_a.mp4", "broll_b.mp4", "broll_c.mp4")[i % 3], "desde": round(0.2 + (i // 3) * 0.9, 2)}
        plano["hasta"] = round(plano["desde"] + 1.6, 2)
        if i % 9 == 0:
            plano["sonido"] = "producto"
        if i == 5:
            plano.update(tema="emprendimiento")
        if i == 7:
            plano.update(cuando=[30.0, 33.0])
        banco.append(plano)
    return banco


def guia_de_prueba(banco, gancho=4.0, **extra):
    palabras = M["datos"]["palabras"] if "datos" in M else []
    en = lambda n: palabras[n]["desde"] if palabras else 0
    guia = {
        "titulo": {"texto": "¿Qué regalar\nen NAVIDAD? 🎄", "hasta": gancho, "efecto": "glow", "resaltar": "NAVIDAD"},
        "gancho_hasta": gancho,
        "claves": [{"palabra": "palabra13", "en": en(12)}, {"palabra": "palabra24", "en": en(23), "palabras": 2},
                   {"palabra": "emprendimiento", "en": en(48), "texto": "EMPRENDIMIENTO 🎁"},
                   {"palabra": "palabra66", "en": en(65)}, {"palabra": "palabra67", "en": en(66)},
                   {"palabra": "palabra90", "en": en(89), "texto": "REGALOS MARCA"}],
        "principal": [{"desde": 0, "hasta": 2.0}, {"desde": 18.0, "hasta": 20.5}, {"desde": 33.0, "hasta": 36.0}],
        "broll": banco,
        "cta": {"texto": "HAZ CLIC ACÁ 👇", "desde": 33.0, "hasta": 36.0, "campana": True},
        "musica": {"archivo": str(M["medios"] / "cancion.wav"), "volumen": 0.17},
        "voz": {"objetivo_lufs": -16, "tope": 8.0},
        "zooms_cara": [{"en": 1.0}, 34.0],
    }
    guia.update(extra)
    return guia


def golpes(plan):
    return sorted(ap.golpe_de(s) for s in plan["sonidos"] if Path(s["archivo"]).stem != "gancho-riser")


class Broll(unittest.TestCase):
    def test_los_planos_duran_poco_y_no_pisan_las_ventanas_principales(self):
        capas, ventanas = M["plan"]["capas"], M["informe"]["broll"]["ventanas"]
        self.assertGreater(len(capas), 15)
        for capa in capas:
            self.assertLess(capa["hasta"] - capa["desde"], 1.5)
            self.assertGreaterEqual(capa["hasta"] - capa["desde"], 1.0 - 1e-6)
            self.assertEqual((capa["ajuste"], capa["pista"]), ("cubrir", "broll"))
            self.assertGreater(capa["escala_hasta"], capa["escala"])
            for a, b in ventanas:
                self.assertFalse(capa["desde"] < b - 1e-6 and a < capa["hasta"] - 1e-6,
                                 f"el plano de {capa['desde']} s pisa la ventana {a}–{b}")
        for anterior, siguiente in zip(capas, capas[1:]):
            self.assertLessEqual(anterior["hasta"], siguiente["desde"] + 1e-6)

    def test_el_reparto_queda_cerca_del_objetivo_cuando_el_banco_alcanza(self):
        informe = M["informe"]
        logrado = sum(c["hasta"] - c["desde"] for c in M["plan"]["capas"]) / informe["total"]
        self.assertAlmostEqual(logrado, 0.70, delta=0.05)
        self.assertAlmostEqual(informe["broll"]["logrado"] / informe["total"], logrado, places=6)
        self.assertEqual(informe["broll"]["falta"], 0)
        self.assertEqual(informe["broll"]["repetidos"], 0)   # no repite mientras queden planos sin usar
        usados = [(c["archivo"], c["inicio_fuente"]) for c in M["plan"]["capas"]]
        self.assertEqual(len(usados), len(set(usados)))
        self.assertFalse([a for a in informe["avisos"] if "banco no alcanza" in a])

    def test_otro_objetivo_tambien_se_respeta(self):
        plan, informe = ap.armar(M["datos"], guia_de_prueba(banco_grande(), objetivo_broll=0.5), M["medios"],
                                 medir=medida_falsa)
        self.assertAlmostEqual(informe["broll"]["logrado"] / informe["total"], 0.5, delta=0.05)

    def test_un_banco_chico_dice_cuanto_falta_y_no_repite_mas_de_dos_veces(self):
        plan, informe = ap.armar(M["datos"], guia_de_prueba(banco_grande()[:4]), M["medios"], medir=medida_falsa)
        self.assertEqual(len(plan["capas"]), 8)                    # 4 planos, dos veces cada uno
        self.assertGreater(informe["broll"]["falta"], 10)
        self.assertAlmostEqual(informe["broll"]["falta"] + informe["broll"]["logrado"], 0.70 * 40, delta=2.0)
        aviso = next(a for a in informe["avisos"] if "banco no alcanza" in a)
        self.assertIn(ap.es(informe["broll"]["falta"], 1) + " s", aviso)
        self.assertIn("Al banco le faltan", ap.escribir_informe(informe, plan))

    def test_un_tramo_que_no_se_llena_con_planos_de_medida_se_acorta_en_vez_de_llevar_planos_cortos(self):
        self.assertEqual([ap.cantidad_de_planos(l) for l in (0.9, 1.0, 1.4, 1.8, 2.0, 2.9, 2.95, 3.0, 4.2)],
                         [0, 1, 1, 0, 2, 0, 0, 3, 3])
        guia = guia_de_prueba(banco_grande(), objetivo_broll=0.95)
        # Huecos de 1,8 s, 0,7 s, 2,95 s y 3,3 s entre ventanas.
        guia["principal"] = [{"desde": 0, "hasta": 10.0}, {"desde": 11.8, "hasta": 20.0}, {"desde": 20.7, "hasta": 24.0},
                             {"desde": 26.95, "hasta": 30.0}, {"desde": 33.3, "hasta": 40.0}]
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        largos = [round(c["hasta"] - c["desde"], 3) for c in plan["capas"]]
        self.assertTrue(all(1.0 - 1e-6 <= l < 1.5 for l in largos), largos)
        self.assertEqual([(c["desde"], round(c["hasta"], 3)) for c in plan["capas"]][:1], [(10.0, 11.433)])
        self.assertFalse([c for c in plan["capas"] if 20.0 <= c["desde"] < 20.7])        # 0,7 s: sin B-roll
        self.assertEqual(sum(1 for c in plan["capas"] if 24.0 <= c["desde"] < 26.95), 2)  # 2,95 s: dos de 1,43
        self.assertEqual(sum(1 for c in plan["capas"] if 30.0 <= c["desde"] < 33.3), 3)   # 3,3 s: tres de 1,1

    def test_prefiere_el_plano_cuya_ventana_o_tema_coincide(self):
        elegidos = {p["plano_del_banco"]: p for p in M["informe"]["planos"]}
        self.assertIn(7, elegidos)
        self.assertTrue(30.0 <= (elegidos[7]["desde"] + elegidos[7]["hasta"]) / 2 < 33.0)
        plano = elegidos[5]
        dichas = [p["palabra"] for p in M["datos"]["palabras"]
                  if p["desde"] < plano["hasta"] + 0.3 and p["hasta"] > plano["desde"] - 0.3]
        self.assertTrue(any("emprendimiento" in d for d in dichas))

    def test_un_archivo_que_falta_se_avisa_y_no_entra(self):
        banco = banco_grande() + [{"archivo": "no-existe.mp4", "desde": 0}]
        plan, informe = ap.armar(M["datos"], guia_de_prueba(banco), M["medios"], medir=medida_falsa)
        self.assertTrue(any("no-existe.mp4" in a for a in informe["avisos"]))
        self.assertFalse(any("no-existe" in c["archivo"] for c in plan["capas"]))


class Sonido(unittest.TestCase):
    def test_no_hay_dos_efectos_a_menos_de_un_cuarto_de_segundo(self):
        tiempos = golpes(M["plan"])
        self.assertGreater(len(tiempos), 10)
        for a, b in zip(tiempos, tiempos[1:]):
            self.assertGreaterEqual(b - a, 0.25, f"efectos en {a:.3f} y {b:.3f} s")

    def test_con_clics_normales_a_lo_sumo_seis_efectos_cada_diez_segundos(self):
        tiempos = golpes(M["plan_d"])
        self.assertGreater(len(tiempos), 10)
        for a, b in zip(tiempos, tiempos[1:]):
            self.assertGreaterEqual(b - a, 0.25)
        for i in range(len(tiempos) - ap.SFX_MAX_POR_10S):
            self.assertGreaterEqual(tiempos[i + ap.SFX_MAX_POR_10S] - tiempos[i], 10 - 2 * CUADRO)

    def test_estructura_del_gancho_y_subida_que_termina_en_el_gancho(self):
        for gancho in (4.0, 6.5):   # más corto y más largo que la subida (4,88 s)
            plan, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), gancho=gancho), M["medios"], medir=medida_falsa)
            por_nombre = {}
            for sonido in sorted(plan["sonidos"], key=ap.golpe_de):      # el primero de cada archivo
                por_nombre.setdefault(Path(sonido["archivo"]).stem, sonido)
            subida = por_nombre["gancho-riser"]
            largo = ap.sondear(subida["archivo"])["duracion"] - subida.get("desde_fuente", 0)
            self.assertAlmostEqual(subida["en"] + min(largo, subida.get("duracion", largo)), gancho, delta=CUADRO)
            self.assertAlmostEqual(ap.golpe_de(por_nombre["gancho-clic"]), 0.0, delta=CUADRO)
            self.assertAlmostEqual(ap.golpe_de(por_nombre["gancho-whoosh"]), gancho, delta=CUADRO)
            self.assertIn("navidad-campana", por_nombre)
            self.assertLess(por_nombre["navidad-campana"]["en"], 0.5)

    def test_clic_del_llamado_a_la_accion_y_volumenes_del_kit(self):
        del_cta = [s for s in M["plan"]["sonidos"] if Path(s["archivo"]).stem == "cta-clic"
                   and abs(ap.golpe_de(s) - 33.0) <= CUADRO]
        self.assertEqual(len(del_cta), 1)
        self.assertEqual(del_cta[0]["nota"], "clic del llamado a la acción")
        for sonido in M["plan"]["sonidos"]:
            nombre = Path(sonido["archivo"]).stem
            self.assertTrue(Path(sonido["archivo"]).is_file(), nombre)
            self.assertEqual(sonido["volumen"], ap.SONIDOS[nombre][1])
            self.assertGreaterEqual(sonido["en"], 0)

    def test_el_mismo_archivo_no_suena_dos_veces_seguidas_y_hay_obturador_en_los_planos_de_producto(self):
        nombres = [Path(s["archivo"]).stem for s in sorted(M["plan"]["sonidos"], key=ap.golpe_de)
                   if Path(s["archivo"]).stem != "gancho-riser"]
        soplidos = [n for n in nombres if n.startswith(("entrada-broll", "transicion", "gancho-whoosh"))]
        for a, b in zip(soplidos, soplidos[1:]):
            self.assertNotEqual(a, b)
        self.assertTrue(any(n.startswith("producto-obturador") for n in nombres))
        self.assertGreaterEqual(len(set(soplidos)), 3)

    def test_ningun_efecto_cae_encima_del_arranque_de_un_pop(self):
        sonidos = [(ap.golpe_de(s), Path(s["archivo"]).stem) for s in M["plan"]["sonidos"]]
        pops = [t for t, n in sonidos if n.startswith("palabra-grande")]
        self.assertTrue(pops)
        for pop in pops:
            for t, nombre in sonidos:
                if nombre != "gancho-riser" and t != pop:
                    self.assertFalse(pop <= t < pop + 0.3, f"{nombre} en {t:.2f} s sobre el pop de {pop:.2f} s")

    def test_las_pistas_de_sonido_no_tienen_elementos_pisados(self):
        por_pista = {}
        for s in M["plan"]["sonidos"]:
            nombre = Path(s["archivo"]).stem
            fin = s["en"] + min(s.get("duracion", 99), ap.SONIDOS[nombre][2] - s.get("desde_fuente", 0))
            por_pista.setdefault(s["pista"], []).append((s["en"], fin))
        for pista, tramos in por_pista.items():
            tramos.sort()
            for (_, fin), (inicio, _) in zip(tramos, tramos[1:]):
                self.assertLessEqual(fin, inicio + CUADRO, pista)


class Textos(unittest.TestCase):
    def test_dispersos_cada_palabra_aparece_una_vez_cuando_se_dice(self):
        palabras, textos = M["datos"]["palabras"], M["plan_d"]["textos"]
        chicas = {}
        for t in textos:
            if t["pista"].startswith("sub"):
                indice = int(t["nota"].rsplit(" ", 1)[1])
                self.assertNotIn(indice, chicas, "una palabra dibujada dos veces")
                chicas[indice] = t
        grandes = sorted((t for t in textos if t["pista"] == "palabras"), key=lambda t: t["desde"])
        cubiertas = {}
        for clave in M["informe_d"]["claves_puestas"]:
            for indice in range(clave["primera"], clave["ultima"] + 1):
                cubiertas[indice] = clave["desde"]
        self.assertEqual(len(grandes), len(M["informe_d"]["claves_puestas"]))
        for indice, palabra in enumerate(palabras):
            self.assertNotEqual(indice in chicas, indice in cubiertas, f"palabra {indice}: ni una vez, o dos")
            if indice in chicas:
                texto = chicas[indice]
                self.assertAlmostEqual(texto["desde"], palabra["desde"], delta=CUADRO)
                self.assertIn(texto["texto"], palabra["palabra"])
                self.assertGreater(texto["hasta"], texto["desde"])
            else:
                self.assertLessEqual(cubiertas[indice], palabra["desde"] + CUADRO)
        for clave in M["informe_d"]["claves_puestas"]:
            self.assertAlmostEqual(clave["desde"], palabras[clave["primera"]]["desde"], delta=CUADRO)

    def test_todos_los_textos_quedan_en_la_zona_segura(self):
        zona = ap.zona_segura()
        for t in M["plan"]["textos"] + M["plan_d"]["textos"]:
            r = ap.rect_de_texto(t)
            self.assertTrue(r[0] >= zona[0] - 0.5 and r[1] >= zona[1] - 0.5 and r[2] <= zona[2] + 0.5
                            and r[3] <= zona[3] + 0.5, f"«{t['texto']}» ({t['pista']}) se sale: {r}")

    def test_nunca_hay_dos_palabras_grandes_a_la_vez(self):
        grandes = sorted((t for t in M["plan"]["textos"] if t["pista"] == "palabras"), key=lambda t: t["desde"])
        self.assertGreaterEqual(len(grandes), 5)
        for a, b in zip(grandes, grandes[1:]):
            self.assertLessEqual(a["hasta"], b["desde"] + 1e-6, f"«{a['texto']}» y «{b['texto']}» se enciman")

    def test_dispersos_los_bloques_cambian_de_lugar_y_de_animacion_y_esquivan_la_cara(self):
        bloques = {}
        for t in M["plan_d"]["textos"]:
            if t["pista"].startswith("sub"):
                bloques.setdefault(t["nota"].split(" · ")[0], []).append(t)
        self.assertGreater(len(bloques), 10)
        centros, entradas = [], []
        for textos in bloques.values():
            self.assertLessEqual(len(textos), ap.SUB_MAX_PALABRAS)
            self.assertLessEqual(len({round(t["y"], 1) for t in textos}), ap.SUB_MAX_LINEAS + 1)
            centros.append((sum(t["x"] for t in textos) / len(textos), sum(t["y"] for t in textos) / len(textos)))
            entradas.append(textos[0]["entrada"]["nombre"])
        for (ax, ay), (bx, by) in zip(centros, centros[1:]):
            self.assertGreater(abs(ax - bx) + abs(ay - by), 0.08, "dos bloques seguidos en el mismo lugar")
        self.assertGreaterEqual(len(set(entradas)), 4)
        for a, b in zip(entradas, entradas[1:]):
            self.assertNotEqual(a, b)
        cara = (ap.ANCHO * ap.ZONA_CARA["x0"], ap.ALTO * ap.ZONA_CARA["y0"],
                ap.ANCHO * ap.ZONA_CARA["x1"], ap.ALTO * ap.ZONA_CARA["y1"])
        planos = [(c["desde"], c["hasta"]) for c in M["plan_d"]["capas"]]
        visible = ap.complemento(planos, M["informe_d"]["total"])
        for t in M["plan_d"]["textos"] + M["plan"]["textos"]:
            if ap.se_cruzan(visible, t["desde"], t["hasta"]) and t["pista"] != "titulo":
                self.assertFalse(ap.se_pisan(ap.rect_de_texto(t), cara), f"«{t['texto']}» tapa la cara")

    def test_titulo_con_brillo_desde_el_segundo_cero_y_llamado_a_la_accion(self):
        titulo = next(t for t in M["plan"]["textos"] if t["pista"] == "titulo")
        self.assertEqual((titulo["desde"], titulo["hasta"], titulo["efecto"]), (0, 4.0, "glow"))
        self.assertNotIn("entrada", titulo)
        self.assertEqual(titulo["resaltar"][0]["palabra"], "NAVIDAD")
        cta = next(t for t in M["plan"]["textos"] if t["pista"] == "cta")
        self.assertEqual((cta["desde"], cta["hasta"], cta["texto"]), (33.0, 36.0, "HAZ CLIC ACÁ 👇"))
        self.assertTrue(cta["caja"])

    def test_una_clave_que_no_esta_y_un_texto_achicado_van_a_los_avisos(self):
        guia = guia_de_prueba(banco_grande())
        guia["claves"].append({"palabra": "inexistente", "en": 5.0})
        guia["titulo"]["texto"] = "¿Qué regalarle a tu\nhijo esta NAVIDAD? 🎄"      # líneas largas para Mattone
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        self.assertTrue(any("inexistente" in a and "no está" in a for a in informe["avisos"]))
        self.assertTrue(any(a.startswith("Título") and "achicarlo" in a for a in informe["avisos"]))
        textos = [t["texto"] for t in plan["textos"]]
        self.assertFalse([t for t in textos if "inexistente" in t.lower()])
        zona = ap.zona_segura()
        for t in plan["textos"]:
            r = ap.rect_de_texto(t)
            self.assertTrue(r[0] >= zona[0] - 0.5 and r[2] <= zona[2] + 0.5, t["texto"])


class SubtitulosAbajo(unittest.TestCase):
    """El modo por defecto: grupos cortos, quietos, abajo, uno reemplaza al otro."""

    def subtitulos(self, plan=None):
        return sorted((t for t in (plan or M["plan"])["textos"] if t["pista"] == "subtitulos"),
                      key=lambda t: t["desde"])

    def test_es_el_modo_por_defecto_y_el_disperso_sigue_disponible(self):
        self.assertGreater(len(self.subtitulos()), 20)
        self.assertFalse([t for t in M["plan"]["textos"] if t["pista"].startswith("sub ")])
        self.assertEqual(M["informe"]["modo_sub"], "abajo")
        self.assertFalse(self.subtitulos(M["plan_d"]))
        self.assertGreater(len([t for t in M["plan_d"]["textos"] if t["pista"].startswith("sub ")]), 50)
        explicito, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), subtitulos="abajo"), M["medios"],
                                medir=medida_falsa)
        self.assertEqual(json.dumps(explicito, sort_keys=True), json.dumps(M["plan"], sort_keys=True))
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), subtitulos="arriba"), M["medios"], medir=medida_falsa)

    def test_siempre_en_el_mismo_lugar_abajo_centrados_y_sin_animacion(self):
        subtitulos, zona = self.subtitulos(), ap.zona_segura()
        self.assertEqual({(t["x"], t["y"], t["tamano"]) for t in subtitulos},
                         {(subtitulos[0]["x"], subtitulos[0]["y"], subtitulos[0]["tamano"])})
        self.assertEqual(subtitulos[0]["x"], 0)
        for t in subtitulos:
            self.assertNotIn("entrada", t)
            self.assertNotIn("efecto", t)
            self.assertEqual(Path(t["fuente"]).name, "ApfelGrotezk-Fett.otf")
            self.assertEqual((t["color"], t["contorno"]["color"]), ("#FFFFFF", "#000000"))
            self.assertLessEqual(t["contorno"]["ancho"], 0.08)
            self.assertTrue(t["sombra"])
            r = ap.rect_de_texto(t)
            self.assertLessEqual(r[3], zona[3] + 0.5)              # por encima del 18 % de abajo
            self.assertGreaterEqual(r[1], 0.70 * ap.ALTO)          # en la franja baja
            self.assertTrue(r[0] >= zona[0] and r[2] <= zona[2])

    def test_grupos_de_una_a_tres_palabras_que_no_se_acumulan(self):
        subtitulos = self.subtitulos()
        for t in subtitulos:
            self.assertTrue(1 <= len(t["texto"].split(" ")) <= 3, t["texto"])
            self.assertNotIn("\n", t["texto"])
            self.assertGreater(t["hasta"], t["desde"])
        for a, b in zip(subtitulos, subtitulos[1:]):
            self.assertLessEqual(a["hasta"], b["desde"] + 1e-6, f"«{a['texto']}» sigue cuando entra «{b['texto']}»")

    def test_cada_palabra_va_una_sola_vez_en_el_grupo_que_empieza_cuando_se_dice(self):
        palabras, vistas = M["datos"]["palabras"], {}
        for t in self.subtitulos():
            primera, ultima = (int(n) for n in t["nota"].replace("palabras ", "").split(" a "))
            self.assertAlmostEqual(t["desde"], palabras[primera]["desde"], delta=CUADRO)
            self.assertEqual(t["texto"], " ".join(ap.palabra_visible(palabras[i]["palabra"])
                                                  for i in range(primera, ultima + 1)))
            self.assertLess(palabras[ultima]["desde"], t["hasta"])       # la última se dice con el grupo en pantalla
            if ultima > primera:                                         # no cruza una pausa ni un signo
                for i in range(primera, ultima):
                    self.assertFalse(palabras[i]["palabra"].endswith((",", ".")))
                    self.assertLessEqual(palabras[i + 1]["desde"] - palabras[i]["hasta"], ap.SUB_PAUSA)
            for i in range(primera, ultima + 1):
                self.assertNotIn(i, vistas)
                vistas[i] = t
        en_grande = {i for c in M["informe"]["claves_puestas"] for i in range(c["primera"], c["ultima"] + 1)}
        self.assertFalse(set(vistas) & en_grande)
        self.assertEqual(set(vistas) | en_grande, set(range(len(palabras))))
        self.assertEqual(M["informe"]["chicos"], len(vistas))

    def test_el_tamano_parte_de_12_y_baja_solo_si_el_grupo_mas_ancho_pasa_del_80_por_ciento(self):
        zona = ap.zona_segura()
        ancho_seguro = zona[2] - zona[0]
        subtitulos = self.subtitulos()
        mas_ancho = max(ap.rect_de_texto(t)[2] - ap.rect_de_texto(t)[0] for t in subtitulos)
        self.assertLessEqual(mas_ancho, 0.80 * ancho_seguro + 0.5)
        self.assertLessEqual(subtitulos[0]["tamano"], 12)
        if subtitulos[0]["tamano"] < 12:        # si bajó, es porque a 12 no entraba, y bajó lo justo
            self.assertGreater(mas_ancho, 0.77 * ancho_seguro)
            self.assertTrue(any(a.startswith("Subtítulos: se achicaron") for a in M["informe"]["avisos"]))
        cortas = dict(M["datos"], palabras=[dict(p, palabra="sí" + p["palabra"][-1:].strip("0123456789otpalbrmedin"))
                                            for p in M["datos"]["palabras"]])
        guia = guia_de_prueba(banco_grande())
        guia["claves"] = []
        plan, informe = ap.armar(cortas, guia, M["medios"], medir=medida_falsa)
        self.assertEqual({t["tamano"] for t in self.subtitulos(plan)}, {12.0})
        self.assertFalse([a for a in informe["avisos"] if a.startswith("Subtítulos")])

    def test_las_palabras_grandes_no_se_enciman_con_la_franja_de_subtitulos(self):
        todo_principal = guia_de_prueba(banco_grande())
        todo_principal["principal"] = [{"desde": 0, "hasta": 39.0}]      # las grandes van bajo la cara: lo más bajo
        plan_bajo, _ = ap.armar(M["datos"], todo_principal, M["medios"], medir=medida_falsa)
        for plan in (M["plan"], plan_bajo):
            franjas = [ap.rect_de_texto(t) for t in self.subtitulos(plan)]
            arriba = min(r[1] for r in franjas)
            self.assertTrue(grandes_de(plan))
            for grande in grandes_de(plan):
                self.assertLessEqual(ap.rect_de_texto(grande)[3], arriba + 0.5, grande["texto"])
            cta = next(t for t in plan["textos"] if t["pista"] == "cta")
            self.assertLessEqual(ap.rect_de_texto(cta)[3], arriba + 0.5)


class Clics(unittest.TestCase):
    def armar(self, **extra):
        return ap.armar(M["datos"], guia_de_prueba(banco_grande(), **extra), M["medios"], medir=medida_falsa)

    def test_muchos_es_el_valor_por_defecto(self):
        explicito, _ = self.armar(clics="muchos")
        self.assertEqual(explicito["sonidos"], M["plan"]["sonidos"])
        self.assertEqual(M["informe"]["clics"], "muchos")
        with self.assertRaises(ap.ErrorGuia):
            self.armar(clics="demasiados")

    def test_con_muchos_cada_cambio_de_plano_y_cada_palabra_grande_tiene_su_sonido(self):
        tiempos = golpes(M["plan"])
        planos = M["informe"]["planos"]
        con_sonido = [p for p in planos if any(abs(g - p["desde"]) <= 1.5 * CUADRO for g in tiempos)]
        self.assertGreaterEqual(len(con_sonido), 0.9 * len(planos))
        for plano in planos:      # el que no lo lleva es porque tiene otro sonido pegado (regla de los 0,25 s)
            self.assertLessEqual(min(abs(g - plano["desde"]) for g in tiempos), ap.SFX_SEPARACION + CUADRO)
        for clave in M["informe"]["claves_puestas"]:
            self.assertLessEqual(min(abs(g - clave["desde"]) for g in tiempos), ap.SFX_SEPARACION + CUADRO)
        normal = golpes(M["plan_d"])
        self.assertGreater(len(tiempos), len(normal) + 8)

    def test_con_muchos_se_suman_clics_y_lo_demas_queda_igual(self):
        llave = lambda s: (Path(s["archivo"]).stem, s["en"])
        normales = {llave(s) for s in M["plan_d"]["sonidos"]}
        muchos = {llave(s) for s in M["plan"]["sonidos"]}
        self.assertTrue(normales <= muchos)
        agregados = muchos - normales
        self.assertTrue(agregados)
        self.assertEqual({nombre for nombre, _ in agregados}, set(ap.CLICS))
        for sonido in M["plan"]["sonidos"]:
            if llave(sonido) in agregados:
                self.assertTrue(sonido["nota"].startswith("clic: "))
                self.assertEqual(sonido["volumen"], ap.SONIDOS[Path(sonido["archivo"]).stem][1])

    def test_con_muchos_siguen_los_025_s_y_el_tope_sube_a_doce_cada_diez_segundos(self):
        tiempos = golpes(M["plan"])
        for a, b in zip(tiempos, tiempos[1:]):
            self.assertGreaterEqual(b - a, 0.25, f"sonidos en {a:.3f} y {b:.3f} s")
        for i in range(len(tiempos) - 12):
            self.assertGreaterEqual(tiempos[i + 12] - tiempos[i], 10 - 2 * CUADRO)
        _, maximo = ap.efectos_por_10s(M["plan"]["sonidos"], M["informe"]["total"])
        self.assertGreater(maximo, 6)          # de verdad hay más que antes
        self.assertLessEqual(maximo, 12)

    def test_los_clics_se_turnan_y_no_se_repite_el_mismo_dos_veces_seguidas(self):
        nombres = [nombre for _, nombre in clics_de(M["plan"])]
        self.assertEqual(set(nombres), set(ap.CLICS))
        for a, b in zip(nombres, nombres[1:]):
            self.assertNotEqual(a, b)

    def test_con_normal_solo_estan_el_clic_del_segundo_cero_y_el_del_llamado_a_la_accion(self):
        clics = clics_de(M["plan_d"])
        self.assertEqual([nombre for _, nombre in clics], ["gancho-clic", "cta-clic"])
        self.assertAlmostEqual(clics[0][0], 0.0, delta=CUADRO)
        self.assertAlmostEqual(clics[1][0], 33.0, delta=CUADRO)

    def test_con_no_no_hay_ningun_clic_y_el_informe_lo_marca(self):
        plan, informe = self.armar(clics="no")
        self.assertEqual(clics_de(plan), [])
        self.assertTrue(any(Path(s["archivo"]).stem == "gancho-whoosh" for s in plan["sonidos"]))
        filas = {texto: veredicto for texto, veredicto, _ in ap.lista_de_control(informe)}
        self.assertEqual(filas[ap.CHECKLIST[2]], "no cumple")
        self.assertEqual(filas[ap.CHECKLIST[9]], "no cumple")
        filas = {texto: veredicto for texto, veredicto, _ in ap.lista_de_control(M["informe"])}
        self.assertEqual((filas[ap.CHECKLIST[2]], filas[ap.CHECKLIST[9]]), ("cumple", "cumple"))


class MusicaOpcional(unittest.TestCase):
    def test_sin_musica_en_la_guia_no_hay_musica_y_no_es_una_falta(self):
        con_musica = ap.escribir_informe(M["informe"], M["plan"])
        self.assertIn("musica", M["plan"])
        self.assertIn("- Música: cancion.wav a volumen 0,17.", con_musica)
        for caso in ("sin la clave", "nula"):
            guia = guia_de_prueba(banco_grande())
            if caso == "nula":
                guia["musica"] = None
            else:
                del guia["musica"]
            plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
            self.assertNotIn("musica", plan, caso)
            self.assertIsNone(informe["musica"])
            self.assertFalse([a for a in informe["avisos"] if "úsica" in a], caso)
            texto = ap.escribir_informe(informe, plan)
            self.assertIn("- Música: sin música (la guía no la pide).", texto)
            self.assertEqual([v for _, v, _ in ap.lista_de_control(informe)],
                             [v for _, v, _ in ap.lista_de_control(M["informe"])])
            self.assertEqual(plan["sonidos"], M["plan"]["sonidos"])       # los efectos no dependen de la música

    def test_una_musica_que_no_existe_si_se_avisa(self):
        guia = guia_de_prueba(banco_grande())
        guia["musica"] = {"archivo": "/no/existe/cancion.mp3"}
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        self.assertNotIn("musica", plan)
        self.assertTrue(any("Música" in a and "cancion.mp3" in a for a in informe["avisos"]))


class RecorteYVelocidad(unittest.TestCase):
    """palabras.json trae todo en tiempo final y, si corresponde, un bloque «principal» que se copia al plan."""

    CORTES = [(0, 8, "voz_fuerte.mp4"), (8, 18, "voz_baja.mp4"), (18, 28, "voz_fuerte.mp4")]

    def armar_rapido(self, principal, guia=None, medir=medida_falsa):
        datos = datos_de_prueba(28.0, self.CORTES, velocidad=1.5, principal=principal)
        if guia is None:
            en = lambda n: datos["palabras"][n]["desde"]
            guia = guia_de_prueba(banco_grande(), gancho=3.0)
            guia["claves"] = [{"palabra": datos["palabras"][n]["palabra"], "en": en(n)}
                              for n in (12, 15, 16, 30, 33, 50, 51, 52, 70, 90)]
            guia["principal"] = [{"desde": 0, "hasta": 1.5}, {"desde": 12.0, "hasta": 13.0}, {"desde": 24.0, "hasta": 26.0}]
            guia["cta"] = {"texto": "HAZ CLIC ACÁ 👇", "desde": 24.0, "hasta": 27.0}
            guia["zooms_cara"] = [0.6, 25.0]
        return datos, ap.armar(datos, guia, M["medios"], medir=medir)

    def test_sin_el_bloque_el_plan_no_trae_recorte_ni_velocidad(self):
        self.assertEqual(set(M["plan"]["principal"]), {"volumen", "tramos"})
        self.assertEqual(M["informe"]["recorte"], {})
        self.assertIn("- Pista principal: sin recorte ni cambio de velocidad.", ap.escribir_informe(M["informe"], M["plan"]))

    def test_con_velocidad_el_bloque_se_copia_junto_con_el_volumen(self):
        _, (plan, informe) = self.armar_rapido({"velocidad": 1.5})
        self.assertEqual(plan["principal"]["velocidad"], 1.5)
        self.assertNotIn("desde", plan["principal"])
        self.assertNotIn("hasta", plan["principal"])
        self.assertEqual(plan["principal"]["volumen"], 5.0)
        self.assertEqual(plan["principal"]["tramos"], [{"desde": 8, "hasta": 18, "volumen": 8.0}])   # tiempo final
        self.assertIn("velocidad 1,50", ap.escribir_informe(informe, plan))

    def test_con_recorte_el_bloque_se_copia_tal_cual(self):
        _, (plan, informe) = self.armar_rapido({"desde": 2.0, "hasta": 37.8, "velocidad": 1.5})
        self.assertEqual({k: plan["principal"][k] for k in ("desde", "hasta", "velocidad")},
                         {"desde": 2.0, "hasta": 37.8, "velocidad": 1.5})
        self.assertIn("volumen", plan["principal"])
        _, (plan, _) = self.armar_rapido({"hasta": 37.8, "velocidad": None})         # lo nulo no se copia
        self.assertNotIn("velocidad", plan["principal"])
        self.assertEqual(plan["principal"]["hasta"], 37.8)
        sin_voz = guia_de_prueba(banco_grande(), gancho=3.0)
        del sin_voz["voz"]
        sin_voz["cta"] = {"texto": "HAZ CLIC ACÁ 👇", "desde": 24.0, "hasta": 27.0}
        sin_voz["principal"], sin_voz["zooms_cara"] = [{"desde": 0, "hasta": 1.5}], []
        _, (plan, _) = self.armar_rapido({"desde": 2.0, "hasta": 37.8}, guia=sin_voz)
        self.assertEqual(plan["principal"], {"desde": 2.0, "hasta": 37.8})           # el recorte va aunque no haya voz

    def test_la_voz_se_mide_con_el_rango_de_origen_que_no_depende_de_la_velocidad(self):
        pedidos = []

        def espia(archivo, rangos):
            pedidos.append((Path(archivo).name, tuple(rangos)))
            return medida_falsa(archivo, rangos)

        datos, _ = self.armar_rapido({"velocidad": 1.5}, medir=espia)
        de_cada_clip = [p for p in pedidos if len(p[1]) == 1]
        for corte in datos["cortes"]:
            dura_en_la_linea = corte["hasta"] - corte["desde"]
            self.assertAlmostEqual(corte["fuente_dura"], dura_en_la_linea * 1.5, places=3)
            self.assertIn((Path(corte["archivo"]).name, ((corte["fuente_desde"], corte["fuente_dura"]),)), de_cada_clip)
        de_la_toma = dict(p for p in pedidos if len(p[1]) > 1)
        self.assertEqual(de_la_toma["voz_fuerte.mp4"], ((0.5, 12.0), (0.5, 15.0)))

    def test_a_velocidad_15_los_planos_siguen_entre_1_y_15_s_y_el_reparto_se_cumple(self):
        _, (plan, informe) = self.armar_rapido({"velocidad": 1.5})
        largos = [c["hasta"] - c["desde"] for c in plan["capas"]]
        self.assertGreater(len(largos), 10)
        self.assertLess(max(largos), 1.5)
        self.assertGreaterEqual(min(largos), 1.0 - 1e-6)
        self.assertAlmostEqual(sum(largos) / 28.0, 0.70, delta=0.05)
        for elemento in plan["textos"] + plan["capas"]:
            self.assertLessEqual(elemento["hasta"], 28.0 + 1e-6)

    def test_a_velocidad_15_las_palabras_grandes_no_se_pisan(self):
        datos, (plan, informe) = self.armar_rapido({"velocidad": 1.5})
        grandes = grandes_de(plan)
        self.assertGreaterEqual(len(grandes), 7)
        for a, b in zip(grandes, grandes[1:]):
            self.assertLessEqual(a["hasta"], b["desde"] + 1e-6, f"«{a['texto']}» y «{b['texto']}» se pisan")
        cortadas = [t for t, siguiente in zip(grandes, grandes[1:]) if siguiente["desde"] - t["desde"] < 1.1]
        self.assertTrue(cortadas)                       # hay palabras grandes a menos de 1,1 s: se cortan, no se pisan
        for t in grandes:
            if t not in cortadas:
                self.assertGreaterEqual(t["hasta"] - t["desde"], min(1.1, 28.0 - t["desde"]) - CUADRO)
        self.assertTrue(any("queda solo" in a for a in informe["avisos"]))      # las pegadas se avisan
        subtitulos = sorted((t for t in plan["textos"] if t["pista"] == "subtitulos"), key=lambda t: t["desde"])
        for a, b in zip(subtitulos, subtitulos[1:]):
            self.assertLessEqual(a["hasta"], b["desde"] + 1e-6)
        tiempos = golpes(plan)
        for a, b in zip(tiempos, tiempos[1:]):
            self.assertGreaterEqual(b - a, 0.25)


class PalabrasGrandes(unittest.TestCase):
    def grandes(self, plan=None):
        return sorted((t for t in (plan or M["plan"])["textos"] if t["pista"] == "palabras"), key=lambda t: t["desde"])

    def test_van_derechas_sin_animacion_de_entrada_y_sin_brillo(self):
        self.assertGreaterEqual(len(self.grandes()), 5)
        for t in self.grandes():
            self.assertEqual(t["rotacion"], 0, t["texto"])
            self.assertNotIn("entrada", t)
            self.assertNotIn("efecto", t)
            self.assertEqual(t["x"], 0, "centrada en horizontal")

    def test_el_ancho_queda_entre_el_70_y_el_85_por_ciento_del_ancho_seguro(self):
        zona = ap.zona_segura()
        for t in self.grandes():
            r = ap.rect_de_texto(t)
            parte = (r[2] - r[0]) / (zona[2] - zona[0])
            self.assertLessEqual(parte, 0.85, t["texto"])
            self.assertTrue(parte >= 0.70 or "\n" in t["texto"], f"«{t['texto']}» ocupa {parte:.0%}")
            self.assertLessEqual(r[3] - r[1], ap.CLAVE_ALTO_MAXIMO * ap.ALTO + 1)
        for clave in M["informe"]["claves_puestas"]:
            self.assertTrue(0.70 <= clave["parte"] <= 0.85, clave)

    def test_una_frase_larga_se_parte_en_dos_lineas_antes_que_quedar_chica(self):
        guia = guia_de_prueba(banco_grande(), claves_estilo="voces")      # con Mattone, la voz A, no cabe en una
        guia["claves"] = [{"palabra": "palabra13", "en": M["datos"]["palabras"][12]["desde"], "palabras": 2,
                           "texto": "VIDA SALUDABLE"}]
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        (texto,), (clave,) = self.grandes(plan), informe["claves_puestas"]
        self.assertEqual(texto["texto"], "VIDA\nSALUDABLE")
        en_una, _ = ap.medida("VIDA SALUDABLE", 1.0, fuente=texto["fuente"])
        self.assertGreater(texto["tamano"], 0.85 * 875 / en_una)     # más grande que lo que cabría en una línea
        self.assertTrue(0.70 <= clave["parte"] <= 0.85)

    def test_las_tres_voces_aparecen_y_no_se_repite_la_misma_dos_veces_seguidas(self):
        # Desde el 2026-12-04 las tres voces van solo con «claves_estilo»: «voces» (el defecto es el resaltador).
        plan, informe = ap.armar(M["datos"], guia_de_prueba(banco_grande(), claves_estilo="voces"), M["medios"],
                                 medir=medida_falsa)
        voces = [c["voz"] for c in informe["claves_puestas"]]
        self.assertEqual(set(voces), {"A", "B", "C"})
        for a, b in zip(voces, voces[1:]):
            self.assertNotEqual(a, b)
        por_voz = {c["voz"]: t for c, t in zip(informe["claves_puestas"], self.grandes(plan))}
        self.assertEqual(Path(por_voz["A"]["fuente"]).name, "Mattone-Black.ttf")
        self.assertEqual(Path(por_voz["B"]["fuente"]).name, "Anton-Regular.ttf")
        self.assertEqual(Path(por_voz["C"]["fuente"]).name, "MaziusDisplay-ExtraItalicBold.otf")
        self.assertTrue(por_voz["A"]["contorno"] and por_voz["A"]["sombra"])
        self.assertEqual(por_voz["A"]["texto"], por_voz["A"]["texto"].upper())
        self.assertTrue(por_voz["B"]["caja"])
        self.assertEqual(por_voz["C"]["texto"], por_voz["C"]["texto"].lower())
        self.assertTrue(por_voz["C"]["sombra"])
        cajas = [t["caja"]["color"] for t in self.grandes(plan) if t.get("caja")]
        for a, b in zip(cajas, cajas[1:]):
            self.assertNotEqual(a, b)

    def test_la_voz_elegante_va_en_minusculas_con_la_inicial_como_viene(self):
        self.assertEqual(ap.escribir_con_voz("REGALOS MARCA 🎁", "C", ["regalos", "Marca."]), "regalos Marca 🎁")
        self.assertEqual(ap.escribir_con_voz("¿NAVIDAD?", "C", ["Navidad,"]), "¿Navidad?")
        self.assertEqual(ap.escribir_con_voz("catálogo", "A", ["catálogo"]), "CATÁLOGO")

    def test_duran_al_menos_un_segundo_y_una_decima_salvo_que_venga_otra(self):
        grandes = self.grandes()
        for t, siguiente in zip(grandes, grandes[1:] + [None]):
            if siguiente is None or siguiente["desde"] - t["desde"] >= 1.1:
                self.assertGreaterEqual(t["hasta"] - t["desde"], 1.1 - CUADRO, t["texto"])

    def test_van_en_la_franja_central_sobre_el_broll_y_bajo_la_cara_sobre_el_video_principal(self):
        fin_de_la_cara = ap.ALTO * ap.ZONA_CARA["y1"]
        sobre = {c["sobre"] for c in M["informe"]["claves_puestas"]}
        self.assertIn("B-roll", sobre)
        for clave, t in zip(M["informe"]["claves_puestas"], self.grandes()):
            r = ap.rect_de_texto(t)
            centro = (r[1] + r[3]) / 2 / ap.ALTO
            if clave["sobre"] == "B-roll":
                self.assertTrue(0.40 <= centro <= 0.60, f"«{t['texto']}» a {centro:.2f} del alto")
            else:
                self.assertGreaterEqual(r[1], fin_de_la_cara)
        guia = guia_de_prueba(banco_grande())
        guia["principal"] = [{"desde": 0, "hasta": 39.0}]         # todo el video con la cara a la vista
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        self.assertEqual({c["sobre"] for c in informe["claves_puestas"]}, {"video principal"})
        for t in self.grandes(plan):
            self.assertGreaterEqual(ap.rect_de_texto(t)[1], fin_de_la_cara)

    def test_entrada_claves_es_opcional_y_se_valida(self):
        plan, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), entrada_claves="Acercamiento"), M["medios"],
                           medir=medida_falsa)
        self.assertTrue(all(t["entrada"] == "Acercamiento" for t in self.grandes(plan)))
        plan, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), entrada_claves="ninguna"), M["medios"],
                           medir=medida_falsa)
        self.assertTrue(all("entrada" not in t for t in self.grandes(plan)))
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), entrada_claves="voltereta"), M["medios"],
                     medir=medida_falsa)

    def test_una_palabra_muy_corta_avisa_que_no_llega_al_ancho(self):
        guia = guia_de_prueba(banco_grande())
        guia["claves"] = [{"palabra": "palabra13", "en": M["datos"]["palabras"][12]["desde"], "texto": "YA"}]
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        self.assertTrue(any("«YA»" in a and "tan corta" in a for a in informe["avisos"]))
        r = ap.rect_de_texto(self.grandes(plan)[0])
        self.assertLessEqual(r[3] - r[1], ap.CLAVE_ALTO_MAXIMO * ap.ALTO + 1)


class Fuentes(unittest.TestCase):
    def test_todos_los_textos_llevan_una_fuente_que_existe(self):
        por_pista = {}
        for t in M["plan"]["textos"] + M["plan_d"]["textos"]:
            self.assertTrue(Path(t["fuente"]).is_file(), t)
            self.assertNotIn("negrita", t)                       # la fuente ya trae su peso
            por_pista.setdefault(tipo_de(t), set()).add(Path(t["fuente"]).name)
        self.assertEqual(por_pista["sub"], {"ApfelGrotezk-Fett.otf"})
        self.assertEqual(por_pista["titulo"], {"Mattone-Black.ttf"})
        self.assertEqual(por_pista["cta"], {"ApfelGrotezk-Satt.otf"})
        self.assertEqual(por_pista["palabras"], {"Anton-Regular.ttf"})     # el resaltador, por defecto

    def test_el_lector_de_anchos_sirve_para_ttf_y_para_otf(self):
        for nombre in ("Mattone-Black.ttf", "Anton-Regular.ttf", "MaziusDisplay-ExtraItalicBold.otf",
                       "ApfelGrotezk-Fett.otf", "ApfelGrotezk-Satt.otf"):
            medidas = ap.leer_fuente(ap.FUENTES / nombre)
            self.assertIsNotNone(medidas, nombre)
            for letra in "aeñáüNÑÉ¿?0 ":
                self.assertIn(letra, medidas["anchos"], f"{nombre}: {letra!r}")
                self.assertTrue(0.1 < medidas["anchos"][letra] < 1.5)
            self.assertTrue(0.9 < medidas["linea"] < 1.8)
        ancha = ap.medida("NAVIDAD", 10, fuente=ap.FUENTES / "Mattone-Black.ttf")[0]
        angosta = ap.medida("NAVIDAD", 10, fuente=ap.FUENTES / "Anton-Regular.ttf")[0]
        self.assertGreater(ancha, 1.8 * angosta)                 # cada fuente con sus propias medidas
        self.assertIsNone(ap.leer_fuente(M["medios"] / "cancion.wav"))
        self.assertIsNone(ap.leer_fuente(M["medios"] / "no-existe.ttf"))

    def test_la_guia_puede_cambiar_las_fuentes(self):
        otra = str(ap.FUENTES / "ArchivoBlack-Regular.ttf")
        guia = guia_de_prueba(banco_grande(), fuentes={"subtitulos": "Poppins-SemiBold.ttf", "titulo": otra,
                                                       "claves": [otra]}, claves_estilo="voces")
        plan, informe = ap.armar(M["datos"], guia, ap.FUENTES, medir=medida_falsa)   # las relativas, desde la guía
        usadas = {}
        for t in plan["textos"]:
            usadas.setdefault(tipo_de(t), set()).add(Path(t["fuente"]).name)
        self.assertEqual(usadas["sub"], {"Poppins-SemiBold.ttf"})
        self.assertEqual(usadas["titulo"], {"ArchivoBlack-Regular.ttf"})
        self.assertEqual(usadas["cta"], {"ApfelGrotezk-Satt.otf"})
        self.assertEqual(usadas["palabras"], {"ArchivoBlack-Regular.ttf", "Anton-Regular.ttf",
                                              "MaziusDisplay-ExtraItalicBold.otf"})
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), fuentes={"cuerpo": otra}), M["medios"],
                     medir=medida_falsa)

    def test_una_fuente_que_no_existe_se_avisa_y_va_la_de_capcut(self):
        guia = guia_de_prueba(banco_grande(), fuentes={"subtitulos": "/no/existe/Fuente.otf",
                                                       "claves": ["/no/existe/Otra.ttf"]}, claves_estilo="voces")
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        self.assertTrue(any("Fuente.otf" in a and "fuente de CapCut" in a for a in informe["avisos"]))
        self.assertTrue(any("Otra.ttf" in a and "voz A" in a for a in informe["avisos"]))
        zona = ap.zona_segura()
        for t in plan["textos"]:
            if t["pista"].startswith("sub"):
                self.assertNotIn("fuente", t)
            elif "fuente" in t:
                self.assertTrue(Path(t["fuente"]).is_file())
            r = ap.rect_de_texto(t)
            self.assertTrue(r[0] >= zona[0] - 0.5 and r[2] <= zona[2] + 0.5, t["texto"])
        sin_fuente = [t for t in plan["textos"] if t["pista"] == "palabras" and "fuente" not in t]
        self.assertTrue(sin_fuente)
        self.assertTrue(all(t["negrita"] for t in sin_fuente))

    def test_el_informe_pone_las_fuentes_primero_en_que_mirar(self):
        texto = ap.escribir_informe(M["informe"], M["plan"])
        seccion = texto.split("## Qué mirar primero al abrir la copia")[1].split("## ")[0]
        self.assertTrue(seccion.strip().startswith("1. **Las fuentes propias"))
        for esperado in ("assets/capas/", "font_path", "nunca estuvo en una copia abierta en CapCut"):
            self.assertIn(esperado, seccion)
        self.assertIn("## Palabras grandes", texto)
        self.assertIn("| Del ancho seguro |", texto)


class VozYZooms(unittest.TestCase):
    def test_ganancia_por_toma_con_tope_y_tramos_en_los_limites_de_los_clips(self):
        principal, voz = M["plan"]["principal"], M["informe"]["voz"]
        self.assertEqual([f["ganancia"] for f in voz], [5.0, 8.0, 5.0])     # −30 → ×5,0; −40 → ×15,8, topada en 8
        self.assertEqual(principal["volumen"], 5.0)
        self.assertEqual(principal["tramos"], [{"desde": 10, "hasta": 25, "volumen": 8.0}])
        self.assertTrue(voz[1]["topada"])
        self.assertTrue(any("tope" in a for a in M["informe"]["avisos"]))

    def test_la_voz_se_mide_de_verdad_con_ffmpeg(self):
        fuerte = ap.medir_lufs(M["medios"] / "voz_fuerte.mp4", [(0.5, 8.0)])
        baja = ap.medir_lufs(M["medios"] / "voz_baja.mp4", [(0.5, 4.0), (6.0, 4.0)])
        self.assertIsNotNone(fuerte)
        self.assertIsNotNone(baja)
        self.assertAlmostEqual(fuerte - baja, 20.0, delta=1.0)     # diez veces menos amplitud
        self.assertIsNone(ap.medir_lufs(M["medios"] / "no-existe.mp4", [(0, 1)]))

    def test_los_zooms_van_sobre_el_clip_entero_que_contiene_el_momento(self):
        zooms = M["plan"]["zooms"]
        self.assertEqual(len(zooms), 2)
        for zoom, (a, b) in zip(zooms, ((0, 10), (25, 40))):
            self.assertAlmostEqual(zoom["desde"], a + CUADRO, delta=1e-3)
            self.assertAlmostEqual(zoom["hasta"], b - CUADRO, delta=1e-3)
            self.assertEqual((zoom["escala_desde"], zoom["escala_hasta"]), (1.0, ap.ZOOM_ESCALA))
        texto = ap.escribir_informe(M["informe"], M["plan"])
        self.assertIn("Pedido en 34,0 s → clip de 25,00 a 40,00 s", texto)


class Flashes(unittest.TestCase):
    def tramos(self, plan):
        tramos = []
        for capa in plan["capas"]:
            if tramos and abs(tramos[-1][1] - capa["desde"]) < 1e-6:
                tramos[-1][1] = capa["hasta"]
            else:
                tramos.append([capa["desde"], capa["hasta"]])
        return tramos

    def test_en_auto_no_hay_dos_flashes_a_menos_de_tres_segundos(self):
        flashes = M["plan"]["flashes"]
        self.assertGreaterEqual(len(flashes), 4)
        momentos = [f["en"] for f in flashes]
        self.assertEqual(momentos, sorted(momentos))
        for a, b in zip(momentos, momentos[1:]):
            self.assertGreaterEqual(b - a, 3.0, f"flashes en {a} y {b} s")

    def test_en_auto_van_al_entrar_y_al_salir_del_broll_y_se_quedan_las_entradas_mas_largas(self):
        tramos = self.tramos(M["plan"])
        entradas, salidas = {a for a, _ in tramos}, {b for _, b in tramos}
        for flash in M["plan"]["flashes"]:
            self.assertIn(flash["en"], entradas | salidas)
            self.assertEqual(flash["modo"], "capa")              # de un lado hay B-roll: no sirve la transición
            self.assertEqual(flash["pista"], "flashes")
        mas_largo = max(tramos, key=lambda t: t[1] - t[0])
        self.assertIn(mas_largo[0], [f["en"] for f in M["plan"]["flashes"]])
        self.assertTrue(any(f["en"] in salidas for f in M["plan"]["flashes"]) or len(tramos) < 2)

    def test_el_flash_de_entrada_cae_en_el_mismo_instante_que_su_soplido_y_no_agrega_sonidos(self):
        sin_flashes, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), flashes="no"), M["medios"],
                                  medir=medida_falsa)
        self.assertEqual(sin_flashes["sonidos"], M["plan"]["sonidos"])
        golpes_del_plan = golpes(M["plan"])
        con_sonido = [f for f in M["informe"]["flashes"] if f["con_sonido"]]
        self.assertTrue(con_sonido)
        for flash in con_sonido:
            self.assertLessEqual(min(abs(g - flash["en"]) for g in golpes_del_plan), 1.5 * CUADRO)

    def test_con_no_no_hay_ninguno(self):
        plan, informe = ap.armar(M["datos"], guia_de_prueba(banco_grande(), flashes="no"), M["medios"],
                                 medir=medida_falsa)
        self.assertEqual(plan["flashes"], [])
        self.assertEqual(informe["flashes"], [])
        self.assertIn("- Flashes: 0 ", ap.escribir_informe(informe, plan))

    def test_una_lista_se_respeta_tal_cual(self):
        pedidos = [1.0, 1.5, 10.0, 12.3, 99.0]      # dos muy juntos, uno en un corte, uno fuera del video
        guia = guia_de_prueba(banco_grande(), flashes=pedidos)
        guia["principal"] = [{"desde": 0, "hasta": 2.0}, {"desde": 6.0, "hasta": 14.0}, {"desde": 33.0, "hasta": 36.0}]
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        self.assertEqual([f["en"] for f in plan["flashes"]], [1.0, 1.5, 10.0, 12.3])
        modos = {f["en"]: f["modo"] for f in plan["flashes"]}
        self.assertEqual(modos[10.0], "transicion")              # ahí hay un corte de la pista principal a la vista
        self.assertEqual((modos[1.0], modos[1.5], modos[12.3]), ("capa", "capa", "capa"))
        self.assertTrue(any("99" in a and "fuera del video" in a for a in informe["avisos"]))

    def test_en_auto_un_cambio_de_toma_a_la_vista_lleva_transicion(self):
        guia = guia_de_prueba(banco_grande())
        guia["principal"] = [{"desde": 0, "hasta": 2.0}, {"desde": 6.0, "hasta": 14.0}, {"desde": 33.0, "hasta": 36.0}]
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        corte = next(f for f in plan["flashes"] if f["en"] == 10)
        self.assertEqual(corte["modo"], "transicion")
        self.assertNotIn("pista", corte)
        momentos = [f["en"] for f in plan["flashes"]]
        for a, b in zip(momentos, momentos[1:]):
            self.assertGreaterEqual(b - a, 3.0)
        # El corte de 25 s (también cambia la toma) queda bajo el B-roll: ahí no va.
        self.assertFalse(any(f["modo"] == "transicion" and f["en"] == 25 for f in plan["flashes"]))

    def test_un_valor_raro_es_un_error_y_el_informe_trae_la_advertencia(self):
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), flashes="muchos"), M["medios"], medir=medida_falsa)
        texto = ap.escribir_informe(M["informe"], M["plan"])
        self.assertIn("el flash como tarjeta blanca no salió de un proyecto hecho en CapCut: es lo primero que hay "
                      "que mirar", texto)
        self.assertIn("por encima del B-roll", texto)
        self.assertEqual(texto.count("| tarjeta blanca |") + texto.count("| transición |"), len(M["plan"]["flashes"]))


class GuiaEInforme(unittest.TestCase):
    def test_el_resultado_es_el_mismo_cada_vez(self):
        otra_vez, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande()), M["medios"], medir=medida_falsa)
        self.assertEqual(json.dumps(otra_vez, sort_keys=True), json.dumps(M["plan"], sort_keys=True))

    def test_una_clave_desconocida_de_la_guia_es_un_error(self):
        with self.assertRaises(ap.ErrorGuia) as error:
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), ganchos=3), M["medios"], medir=medida_falsa)
        self.assertIn("ganchos", str(error.exception))
        guia = guia_de_prueba(banco_grande())
        guia["broll"][0]["sonido"] = "bombo"
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)

    def test_el_informe_trae_las_cifras_los_doce_puntos_y_los_avisos(self):
        texto = ap.escribir_informe(M["informe"], M["plan"])
        filas = [l for l in texto.splitlines() if l.startswith("| ") and l.split("|")[1].strip().isdigit()]
        self.assertEqual(len(filas), 12)
        for fila in filas:
            self.assertRegex(fila, r"\*\*(cumple|no cumple|a revisar a mano)\*\*")
        for esperado in ("B-roll:", "video principal:", "Planos de B-roll:", "cada 10 s", "## Avisos", "## Voz",
                         "mejora de voz de CapCut"):
            self.assertIn(esperado, texto)

    def test_la_linea_de_comandos_escribe_el_plan_y_el_informe(self):
        carpeta = M["tmp"] / "cli"
        carpeta.mkdir(exist_ok=True)
        (carpeta / "palabras.json").write_text(json.dumps(M["datos"]), encoding="utf-8")
        guia = guia_de_prueba([dict(p, archivo=str(M["medios"] / p["archivo"])) for p in banco_grande()])
        (carpeta / "guia.json").write_text(json.dumps(guia, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", str(AQUI / "armar_plan.py"), str(carpeta / "palabras.json"),
                            str(carpeta / "guia.json"), str(carpeta / "plan.json"), "--informe",
                            str(carpeta / "informe.md")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads((carpeta / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual(set(plan), {"nota", "principal", "textos", "capas", "flashes", "sonidos", "musica", "zooms"})
        self.assertIn("Lista de control del brief", (carpeta / "informe.md").read_text(encoding="utf-8"))
        (carpeta / "mala.json").write_text('{"titulo": {"texto": "x"}}', encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", str(AQUI / "armar_plan.py"), str(carpeta / "palabras.json"),
                            str(carpeta / "mala.json"), str(carpeta / "no.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("falta «hasta»", r.stderr)
        self.assertFalse((carpeta / "no.json").exists())



# =====================================================================================================
# Lote del 2026-12-04: resaltador único, llamado a la acción abajo, velocidad por clip,
# trazos rojos, color, «movimiento»: «mucho» y modo calmo.
# =====================================================================================================
def medios_extra():
    """Clips largos para el modo calmo, una voz en off y los trazos de prueba (no los reales de «overlays»)."""
    if "extra" in M:
        return M["extra"]
    medios = M["medios"]
    lavfi = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    for n, color in enumerate(("orange", "purple", "yellow", "white", "pink", "cyan")):
        subprocess.run(lavfi + [f"color=c={color}:s=180x320:r=30:d=12", "-pix_fmt", "yuv420p",
                                str(medios / f"largo_{n}.mp4")], check=True)
    subprocess.run(lavfi + ["sine=frequency=330:duration=60", str(medios / "voz_en_off_fuerte.wav")], check=True)
    overlays = M["tmp"] / "overlays"
    overlays.mkdir(exist_ok=True)
    for nombre in ap.TRAZOS.values():
        subprocess.run(lavfi + ["color=c=red:s=108x192:r=30:d=1.6", "-pix_fmt", "yuv420p", str(overlays / nombre)],
                       check=True)
    M["extra"] = {"overlays": overlays}
    return M["extra"]


def banco_largo(notas=None):
    """18 planos de 3,8 s sacados de seis clips de 12 s, con temas que se turnan."""
    banco = []
    for i in range(18):
        plano = {"archivo": f"largo_{i % 6}.mp4", "desde": round(0.2 + (i // 6) * 3.9, 2),
                 "tema": ("fabrica", "pedidos", "fotos")[i % 3]}
        plano["hasta"] = round(plano["desde"] + 3.8, 2)
        if notas and i in notas:
            plano["nota"] = notas[i]
        banco.append(plano)
    return banco


class ResaltadorUnico(unittest.TestCase):
    def test_todas_las_palabras_grandes_llevan_el_mismo_resaltador_por_defecto(self):
        grandes = grandes_de(M["plan"])
        self.assertGreaterEqual(len(grandes), 5)
        self.assertEqual({c["voz"] for c in M["informe"]["claves_puestas"]}, {"R"})
        for t in grandes:
            self.assertEqual(Path(t["fuente"]).name, "Anton-Regular.ttf")
            self.assertEqual((t["color"], t["caja"]["color"], t["caja"]["alfa"]), ("#000000", "#FFFFFF", 1.0))
            self.assertLessEqual(t["caja"]["radio"], 0.1)
            self.assertEqual(t["texto"], t["texto"].upper())
            self.assertEqual((t["rotacion"], t["x"]), (0, 0))
            self.assertNotIn("entrada", t)
            self.assertNotIn("contorno", t)
        explicito, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), claves_estilo="resaltador"), M["medios"],
                                medir=medida_falsa)
        self.assertEqual(explicito["textos"], M["plan"]["textos"])

    def test_la_guia_cambia_fuente_y_colores_del_resaltador(self):
        guia = guia_de_prueba(banco_grande(), resaltador={"fuente": str(ap.FUENTES / "Mattone-Black.ttf"),
                                                          "color_texto": "#FFFFFF", "color_caja": "#D7263D"})
        plan, informe = ap.armar(M["datos"], guia, M["medios"], medir=medida_falsa)
        estilos = {(Path(t["fuente"]).name, t["color"], t["caja"]["color"]) for t in grandes_de(plan)}
        self.assertEqual(estilos, {("Mattone-Black.ttf", "#FFFFFF", "#D7263D")})
        for t in grandes_de(plan):
            r = ap.rect_de_texto(t)
            self.assertLessEqual((r[2] - r[0]) / (ap.zona_segura()[2] - ap.zona_segura()[0]), 0.85 + 1e-6)
        for malo in ({"color_caja": "rojo"}, {"borde": 1}):
            with self.assertRaises(ap.ErrorGuia):
                ap.armar(M["datos"], guia_de_prueba(banco_grande(), resaltador=malo), M["medios"], medir=medida_falsa)
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), claves_estilo="neon"), M["medios"], medir=medida_falsa)


class LlamadoALaAccionAbajo(unittest.TestCase):
    def test_va_en_caja_roja_abajo_justo_sobre_los_subtitulos_y_con_su_clic(self):
        plan = M["plan"]
        cta = next(t for t in plan["textos"] if t["pista"] == "cta")
        self.assertEqual((cta["caja"]["color"], cta["color"]), ("#D7263D", "#FFFFFF"))
        r = ap.rect_de_texto(cta)
        subtitulos = [t for t in plan["textos"] if t["pista"] == "subtitulos"]
        arriba = min(ap.rect_de_texto(t)[1] for t in subtitulos)
        self.assertLessEqual(r[3], arriba + 0.5)
        self.assertGreater(arriba - r[3], 0)
        self.assertLess(arriba - r[3], 40)                       # justo encima de la franja
        self.assertGreater((r[1] + r[3]) / 2, 0.65 * ap.ALTO)    # abajo
        for t in subtitulos:
            if t["desde"] < cta["hasta"] and cta["desde"] < t["hasta"]:
                self.assertFalse(ap.se_pisan(ap.rect_de_texto(t), r), t["texto"])
        clic = [s for s in plan["sonidos"] if Path(s["archivo"]).stem == "cta-clic"
                and abs(ap.golpe_de(s) - cta["desde"]) <= CUADRO]
        self.assertEqual(len(clic), 1)

    def test_un_grupo_que_chocaria_con_el_llamado_a_la_accion_no_se_pone(self):
        palabras = M["datos"]["palabras"]
        lienzo = ap.Lienzo(ap.ZONA_CARA, [])
        fuente = str(ap.FUENTE_SUBTITULOS)
        franja = ap.franja_de_subtitulos(lienzo, fuente)
        avisos = []
        evitar = {"desde": 10.0, "hasta": 20.0, "rect": franja}
        textos, grupos, cuantas = ap.poner_subtitulos_abajo(palabras, set(), lienzo, 40.0, fuente, avisos,
                                                            evitar=evitar)
        self.assertTrue(textos)
        for t in textos:
            self.assertFalse(t["desde"] < 20.0 and 10.0 < t["hasta"], t["texto"])
        self.assertLess(cuantas, len(palabras))
        self.assertTrue(any("chocaban con el llamado a la acción" in a for a in avisos))


class VelocidadPorClip(unittest.TestCase):
    CORTES = [(0, 8, "voz_fuerte.mp4"), (8, 18, "voz_baja.mp4"), (18, 28, "voz_fuerte.mp4")]

    def guia(self):
        guia = guia_de_prueba(banco_grande(), gancho=3.0)
        guia["claves"], guia["zooms_cara"] = [], []
        guia["principal"] = [{"desde": 0, "hasta": 1.5}]
        guia["cta"] = {"texto": "HAZ CLIC ACÁ 👇", "desde": 24.0, "hasta": 27.0}
        return guia

    def test_las_velocidades_de_palabras_json_se_copian_con_el_volumen_y_la_voz_se_mide_por_clip(self):
        pedidos = []

        def espia(archivo, rangos):
            pedidos.append((Path(archivo).name, tuple(rangos)))
            return medida_falsa(archivo, rangos)

        datos = datos_de_prueba(28.0, self.CORTES, principal={"velocidades": [1.0, 1.05, 1.1]})
        plan, informe = ap.armar(datos, self.guia(), M["medios"], medir=espia)
        self.assertEqual(plan["principal"]["velocidades"], [1.0, 1.05, 1.1])
        self.assertNotIn("velocidad", plan["principal"])
        self.assertEqual(plan["principal"]["volumen"], 5.0)
        for corte in datos["cortes"]:
            self.assertIn((Path(corte["archivo"]).name, ((corte["fuente_desde"], corte["fuente_dura"]),)), pedidos)
        self.assertIn("velocidades 1,00 / 1,05 / 1,10", ap.escribir_informe(informe, plan))

    def test_una_lista_que_no_tiene_una_por_clip_es_un_error(self):
        for malas in ([1.0, 1.1], [1.0, "rápido", 1.1]):
            datos = datos_de_prueba(28.0, self.CORTES, principal={"velocidades": malas})
            with self.assertRaises(ap.ErrorGuia):
                ap.armar(datos, self.guia(), M["medios"], medir=medida_falsa)


class Trazos(unittest.TestCase):
    def setUp(self):
        self.antes = ap.OVERLAYS
        ap.OVERLAYS = medios_extra()["overlays"]

    def tearDown(self):
        ap.OVERLAYS = self.antes

    def armar(self, trazos, banco=None):
        return ap.armar(M["datos"], guia_de_prueba(banco or banco_grande(), trazos=trazos), M["medios"],
                        medir=medida_falsa)

    def capas(self, plan):
        return [c for c in plan["capas"] if c["pista"] == "trazos"]

    def test_una_lista_respeta_el_tope_la_separacion_y_la_cara(self):
        # Momentos en el medio de planos de B-roll, a 5 s o más entre sí y lejos de la ventana de 18 a 20,5 s.
        # El trazo dura 1,6 s: todo ese rato tiene que haber B-roll encima.
        visible = ap.complemento([(c["desde"], c["hasta"]) for c in M["plan"]["capas"]], 40.0)
        buenos = []
        for c in M["plan"]["capas"]:
            medio = ap.cuadro((c["desde"] + c["hasta"]) / 2)
            dibujo = (medio - ap.SONIDOS[ap.TRAZO_SONIDO][0], medio - ap.SONIDOS[ap.TRAZO_SONIDO][0] + 1.6)
            if not ap.se_cruzan(visible, *dibujo) and all(abs(medio - x) >= 5.5 for x in buenos + [19.0]):
                buenos.append(medio)
        self.assertGreaterEqual(len(buenos), 4)
        a, b, c, d = buenos[:4]
        pedidos = [{"en": a, "tipo": "circulo", "x": 0.4, "y": 0.6, "escala": 0.8},
                   {"en": a + 3.0, "tipo": "subrayado"},             # a 3 s del anterior
                   {"en": 19.0, "tipo": "circulo"},                  # ventana de «principal»: se ve la cara
                   {"en": b, "tipo": "subrayado"}, {"en": c, "tipo": "circulo"},
                   {"en": d, "tipo": "circulo"}]                     # el cuarto: pasa del tope
        plan, informe = self.armar(pedidos)
        capas = self.capas(plan)
        self.assertEqual([t["en"] for t in informe["trazos"]], [a, b, c])
        self.assertEqual([Path(c["archivo"]).name for c in capas],
                         ["circulo-rojo.mov", "subrayado-rojo.mov", "circulo-rojo.mov"])
        self.assertEqual((capas[0]["x"], capas[0]["y"], capas[0]["escala"]), (*ap.a_capcut(0.4 * 1080, 0.6 * 1920), 0.8))
        visible = ap.complemento([(c["desde"], c["hasta"]) for c in plan["capas"] if c["pista"] == "broll"], 40.0)
        for c in capas:
            self.assertEqual((c["ajuste"], c["volumen"]), ("encajar", 0))
            self.assertFalse(ap.se_cruzan(visible, c["desde"], c["hasta"]), c)
        en = [t["en"] for t in informe["trazos"]]
        for a, b in zip(en, en[1:]):
            self.assertGreaterEqual(b - a, 5.0)
        clics = [ap.golpe_de(s) for s in plan["sonidos"] if Path(s["archivo"]).stem == "trazo-clic-multiple"]
        for momento in en:
            self.assertTrue(any(abs(g - momento) <= CUADRO for g in clics), momento)
        for motivo in ("a menos de 5 s", "se ve la cara", "ya hay 3 trazos"):
            self.assertTrue(any(motivo in a for a in informe["avisos"]), motivo)
        nombres = [c["pista"] for c in plan["capas"]]
        self.assertLess(nombres.index("broll"), nombres.index("trazos"))   # la pista de trazos queda encima
        self.assertIn("- Trazos rojos: 3 (", ap.escribir_informe(informe, plan))

    def test_auto_pone_un_circulo_centrado_sobre_los_planos_de_logo_o_detalle(self):
        banco = banco_grande()
        for i, nota in ((0, "logo bordado"), (5, "detalle de la costura"), (12, "otro logo"), (20, "un detalle")):
            banco[i]["nota"] = nota
        plan, informe = self.armar("auto", banco)
        capas = self.capas(plan)
        self.assertTrue(2 <= len(capas) <= 3, informe["trazos"])
        planos = {p["plano_del_banco"]: p for p in informe["planos"]}
        for c, t in zip(capas, informe["trazos"]):
            self.assertEqual((c["x"], c["y"], Path(c["archivo"]).name), (0, 0, "circulo-rojo.mov"))
            dueno = [p for p in planos.values() if p["desde"] <= t["en"] < p["hasta"]]
            self.assertTrue(dueno and ap.TRAZO_AUTO.search(dueno[0]["busqueda"]), t)

    def test_un_tipo_raro_es_un_error_y_un_archivo_que_falta_se_avisa(self):
        with self.assertRaises(ap.ErrorGuia):
            self.armar([{"en": 5.0, "tipo": "estrella"}])
        ap.OVERLAYS = M["tmp"] / "sin-overlays"
        plan, informe = self.armar([{"en": 5.0, "tipo": "circulo"}])
        self.assertFalse(self.capas(plan))
        self.assertTrue(any("no está el archivo" in a for a in informe["avisos"]))


class ColorYTextosQueSeQuitan(unittest.TestCase):
    def test_normal_calido_y_sin_color(self):
        self.assertNotIn("color", M["plan"])
        self.assertNotIn("quitar_textos", M["plan"])
        for nombre in ("normal", "calido"):
            plan, informe = ap.armar(M["datos"], guia_de_prueba(banco_grande(), color=nombre), M["medios"],
                                     medir=medida_falsa)
            self.assertEqual(plan["color"], {"look": ap.COLOR_LOOKS[nombre], "compensar": True,
                                             "pistas": ["principal", "broll"]})
            self.assertIn(f"- Color: «{nombre}»", ap.escribir_informe(informe, plan))
        self.assertEqual(ap.COLOR_LOOKS["normal"], {"contrast": 0.175, "saturation": 0.13, "highlight": -0.08,
                                                    "shadow": 0.04, "white": 0.03, "black": -0.04, "sharpen": 0.025,
                                                    "light_sensation": 0.085})
        self.assertEqual(ap.COLOR_LOOKS["calido"], {"contrast": 0.08, "saturation": 0.06, "temperature": 0.12,
                                                    "fade": 0.06, "highlight": -0.1, "shadow": 0.06,
                                                    "light_sensation": 0.06})
        for valor in ("sepia", 3):
            with self.assertRaises(ap.ErrorGuia):
                ap.armar(M["datos"], guia_de_prueba(banco_grande(), color=valor), M["medios"], medir=medida_falsa)

    def test_quitar_textos_pasa_tal_cual(self):
        plan, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), quitar_textos=["voz-en-off", "Texto 2"]),
                           M["medios"], medir=medida_falsa)
        self.assertEqual(plan["quitar_textos"], ["voz-en-off", "Texto 2"])
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), quitar_textos="voz-en-off"), M["medios"],
                     medir=medida_falsa)


class MovimientoMucho(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cortes = [(i * 2.5, (i + 1) * 2.5, ("voz_fuerte.mp4", "voz_baja.mp4")[i % 2]) for i in range(16)]
        cortes[5] = (12.5, 13.3, "voz_fuerte.mp4")          # uno de menos de 1 s, dentro de una ventana
        cortes.insert(6, (13.3, 15.0, "voz_baja.mp4"))
        cls.datos = datos_de_prueba(40.0, cortes)
        cls.guia = guia_de_prueba(banco_grande(), movimiento="mucho", zooms_cara=[])
        cls.guia["principal"] = [{"desde": 0, "hasta": 3.0}, {"desde": 12.0, "hasta": 16.0},
                                 {"desde": 30.0, "hasta": 36.0}]
        cls.plan, cls.informe = ap.armar(cls.datos, cls.guia, M["medios"], medir=medida_falsa)

    def test_un_zoom_en_cada_clip_que_se_ve_alternando_adentro_y_afuera(self):
        zooms, ventanas = self.plan["zooms"], self.informe["broll"]["ventanas"]
        tapado = [(c["desde"], c["hasta"]) for c in self.plan["capas"] if c["pista"] == "broll"]
        esperados = [c for c in self.datos["cortes"] if c["hasta"] - c["desde"] >= 1.0
                     and ap.se_cruzan(ventanas, c["desde"], c["hasta"])
                     and ap.se_cruzan(ap.complemento(tapado, c["hasta"]), c["desde"], c["hasta"])]
        self.assertGreaterEqual(len(esperados), 5)
        self.assertEqual([(round(z["desde"] - CUADRO, 3)) for z in zooms], [round(c["desde"], 3) for c in esperados])
        self.assertFalse([z for z in zooms if abs(z["desde"] - 12.5 - CUADRO) < 1e-3])   # el clip de 0,8 s no
        for n, z in enumerate(zooms):
            if n % 2 == 0:
                self.assertEqual(z["escala_desde"], 1.0)
                self.assertTrue(1.12 <= z["escala_hasta"] <= 1.18)
            else:
                self.assertEqual((z["escala_desde"], z["escala_hasta"]), (1.15, 1.0))
        self.assertGreater(len({z["escala_hasta"] for z in zooms[::2]}), 1)

    def test_cada_zoom_empieza_con_un_clic_y_siguen_los_025_s(self):
        tiempos = golpes(self.plan)
        for z in self.plan["zooms"]:
            self.assertLessEqual(min(abs(g - z["desde"]) for g in tiempos), ap.SFX_SEPARACION + CUADRO)
        de_zoom = [s for s in self.plan["sonidos"] if s["nota"] == "clic: zoom"]
        self.assertGreaterEqual(len(de_zoom), len(self.plan["zooms"]) // 2)
        self.assertTrue({Path(s["archivo"]).stem for s in de_zoom} <= set(ap.CLICS))
        for a, b in zip(tiempos, tiempos[1:]):
            self.assertGreaterEqual(b - a, 0.25)

    def test_cada_plano_se_mueve_distinto_que_el_anterior_y_el_reparto_sigue_en_70(self):
        capas = [c for c in self.plan["capas"] if c["pista"] == "broll"]
        movimientos = [(c["escala"], c["escala_hasta"]) for c in capas]
        self.assertEqual(set(movimientos), {(1.0, 1.08), (1.08, 1.0)})
        for a, b in zip(movimientos, movimientos[1:]):
            self.assertNotEqual(a, b)
        for c in capas:
            self.assertNotIn("x_hasta", c)
        self.assertAlmostEqual(self.informe["broll"]["logrado"] / 40.0, 0.70, delta=0.05)
        texto = ap.escribir_informe(self.informe, self.plan)
        for esperado in ("## Movimiento", f"Zooms sobre quien habla: {len(self.plan['zooms'])}", "«acercar»",
                         "«alejar»", "Clics:"):
            self.assertIn(esperado, texto)

    def test_normal_es_el_valor_por_defecto_y_un_valor_raro_es_un_error(self):
        explicito, _ = ap.armar(M["datos"], guia_de_prueba(banco_grande(), movimiento="normal"), M["medios"],
                                medir=medida_falsa)
        self.assertEqual(json.dumps(explicito, sort_keys=True), json.dumps(M["plan"], sort_keys=True))
        with self.assertRaises(ap.ErrorGuia):
            ap.armar(M["datos"], guia_de_prueba(banco_grande(), movimiento="loco"), M["medios"], medir=medida_falsa)


def medida_calma(archivo, rangos):
    """Voz en off a −30 LUFS (con volumen 10 queda en −10), canción a −20 LUFS."""
    nombre = str(archivo)
    return -20.0 if "cancion" in nombre else -30.0 if "fuerte" in nombre else -40.0


class ModoCalmo(unittest.TestCase):
    """«voz en off»: un clip de quien habla (0 a 3,7 s) y el resto voz en off en una pista de audio."""

    @classmethod
    def setUpClass(cls):
        medios_extra()
        datos = datos_de_prueba(40.0, [(0, 3.7, "voz_fuerte.mp4")])
        datos["cortes"][0]["volumen"] = 10.0
        voz = str(M["medios"] / "voz_en_off_fuerte.wav")
        datos["audios"] = [
            {"desde": 0.0, "hasta": 2.1, "archivo": voz, "fuente_desde": 0.8, "fuente_dura": 2.1, "velocidad": 1.0,
             "volumen": 0.001, "pista": 2},
            {"desde": 3.5, "hasta": 20.0, "archivo": voz, "fuente_desde": 4.0, "fuente_dura": 16.5, "velocidad": 1.0,
             "volumen": 10.0, "pista": 2},
            {"desde": 20.0, "hasta": 39.6, "archivo": voz, "fuente_desde": 25.0, "fuente_dura": 19.6,
             "velocidad": 1.0, "volumen": 10.0, "pista": 2}]
        datos["voz_en_audio"] = True
        palabras = datos["palabras"]
        cls.datos = datos
        cls.guia = {
            "estilo": "calmo",
            "claves": [{"palabra": "palabra13", "en": palabras[12]["desde"]},
                       {"palabra": "emprendimiento", "en": palabras[48]["desde"]},
                       {"palabra": "palabra90", "en": palabras[89]["desde"]}],
            "broll": banco_largo(),
            "temas": [{"desde": 10.0, "hasta": 14.0, "tema": "fabrica"}, {"desde": 14.0, "hasta": 25.0, "tema": "pedidos"},
                      {"desde": 25.0, "hasta": 40.0, "tema": "fotos"}],
            "musica": {"archivo": str(M["medios"] / "cancion.wav"), "desde_fuente": 5.0},
            "campana_final": "navidad-campana-golpe",
        }
        cls.plan, cls.informe = ap.armar(datos, cls.guia, M["medios"], medir=medida_calma)

    def planos(self):
        return sorted((c for c in self.plan["capas"] if c["pista"].startswith("broll")), key=lambda c: c["desde"])

    def test_los_planos_duran_de_2_a_35_s_no_se_repiten_y_se_acercan_lento(self):
        planos = self.planos()
        self.assertGreater(len(planos), 10)
        for c in planos:
            self.assertTrue(2.0 - 1e-6 <= c["hasta"] - c["desde"] <= 3.5 + 1e-6, c)
            self.assertEqual((c["ajuste"], c["escala"], c["escala_hasta"], c["volumen"]), ("cubrir", 1.0, 1.06, 0))
        usados = [(c["archivo"], c["inicio_fuente"]) for c in planos]
        self.assertEqual(len(usados), len(set(usados)))
        self.assertEqual({c["pista"] for c in planos}, {"broll", "broll 2"})

    def test_cada_par_seguido_se_monta_04_s_con_el_fundido_en_la_pista_de_arriba(self):
        planos = self.planos()
        # entra fundido sobre quien habla: empieza un fundido antes de que termine su clip (no desde negro)
        self.assertAlmostEqual(planos[0]["desde"], 3.7 - 0.4, delta=CUADRO)
        self.assertEqual(planos[0]["fundido_entrada"], 0.4)
        for a, b in zip(planos, planos[1:]):
            self.assertAlmostEqual(a["hasta"] - b["desde"], 0.4, delta=1e-3)
            self.assertNotEqual(a["pista"], b["pista"])
            if b["pista"] == "broll 2":
                self.assertEqual(b["fundido_entrada"], 0.4)
            else:
                self.assertEqual(a["fundido_salida"], 0.4)
                self.assertNotIn("fundido_entrada", b)

    def test_el_broll_cubre_todo_lo_que_no_es_quien_habla(self):
        planos = self.planos()
        cubierto = ap.unir([(c["desde"], c["hasta"]) for c in planos])
        self.assertEqual(len(cubierto), 1)
        self.assertAlmostEqual(cubierto[0][0], 3.7 - 0.4, delta=CUADRO)     # el fundido de entrada pisa a quien habla
        self.assertAlmostEqual(cubierto[0][1], 40.0, delta=CUADRO)
        self.assertAlmostEqual(self.informe["broll"]["logrado"], 36.7, delta=2 * CUADRO)
        self.assertRegex(ap.escribir_informe(self.informe, self.plan), r"Cobertura: B-roll en el 91,[78] %")

    def test_los_fundidos_caen_en_inicios_de_palabra_o_finales_de_frase(self):
        momentos = ap.momentos_de_corte(self.datos["palabras"])
        medios = [round((c["desde"] + 0.2) * ap.FPS) for c in self.planos()[1:]]
        en_palabra = [m for m in medios if any(abs(m - x) <= 1 for x in momentos)]
        self.assertGreaterEqual(len(en_palabra), 0.8 * len(medios))

    def test_sin_clics_pops_flashes_ni_subidas_y_a_lo_sumo_un_efecto_cada_10_s(self):
        nombres = [Path(s["archivo"]).stem for s in self.plan["sonidos"]]
        self.assertTrue(set(nombres) <= {"entrada-broll-1", "navidad-campana-golpe", "campana-ding"}, nombres)
        self.assertIn("navidad-campana-golpe", nombres)
        self.assertEqual(self.plan["flashes"], [])
        promedio, _ = ap.efectos_por_10s(self.plan["sonidos"], 40.0)
        self.assertLessEqual(promedio, 1.0)
        soplidos = sorted(ap.golpe_de(s) for s in self.plan["sonidos"] if "entrada-broll" in s["archivo"])
        self.assertEqual(len(soplidos), 2)                 # el cambio de 14 s queda a menos de 8 s del de 10 s
        for a, b in zip(soplidos, soplidos[1:]):
            self.assertGreaterEqual(b - a, 8.0)
        campana = next(s for s in self.plan["sonidos"] if "campana" in s["archivo"])
        self.assertLess(campana["volumen"], ap.SONIDOS["navidad-campana-golpe"][1])
        self.assertGreater(ap.golpe_de(campana), 38.0)

    def test_subtitulos_en_serif_chicos_en_minusculas_con_aparicion_progresiva(self):
        subtitulos = [t for t in self.plan["textos"] if t["pista"] == "subtitulos"]
        self.assertGreater(len(subtitulos), 20)
        self.assertEqual(len({(t["x"], t["y"], t["tamano"]) for t in subtitulos}), 1)
        for t in subtitulos:
            self.assertEqual(Path(t["fuente"]).name, "InstrumentSerif-Italic.ttf")
            self.assertEqual(t["entrada"], {"nombre": "Aparición progresiva", "duracion": 0.3})
            self.assertTrue(1 <= len(t["texto"].split(" ")) <= 4)
            self.assertEqual(t["texto"], t["texto"].lower())
            self.assertNotIn("contorno", t)
            self.assertTrue(t["sombra"])
            self.assertLessEqual(t["tamano"], 9.0)
            self.assertGreaterEqual(ap.rect_de_texto(t)[1], 0.70 * ap.ALTO)

    def test_a_lo_sumo_dos_palabras_grandes_en_mazius_sin_caja_ni_entrada(self):
        grandes = grandes_de(self.plan)
        self.assertEqual(len(grandes), 2)
        for t in grandes:
            self.assertEqual(Path(t["fuente"]).name, "MaziusDisplay-ExtraItalicBold.otf")
            self.assertEqual(t["color"], "#FFFFFF")
            self.assertTrue(t["sombra"])
            for clave in ("caja", "entrada", "efecto", "contorno"):
                self.assertNotIn(clave, t)
        self.assertTrue(any("a lo sumo 2" in a and "palabra90" in a for a in self.informe["avisos"]))

    def test_musica_14_db_bajo_la_voz_con_fundidos_de_2_y_3_s(self):
        musica = self.plan["musica"]
        self.assertEqual((musica["fundido_entrada"], musica["fundido_salida"], musica["desde_fuente"]), (2.0, 3.0, 5.0))
        # voz −30 LUFS con volumen 10 → −10; la música va a −24: 10^((−24 + 20) / 20) = 0,631
        self.assertAlmostEqual(musica["volumen"], 0.631, delta=0.001)
        self.assertAlmostEqual(self.informe["musica_calma"]["bajo_la_voz"], 14.0, delta=0.1)
        self.assertAlmostEqual(self.informe["musica_calma"]["voz"], -10.0, delta=0.01)
        con_volumen, _ = ap.armar(self.datos, dict(self.guia, musica=dict(self.guia["musica"], volumen=0.2)),
                                  M["medios"], medir=medida_calma)
        self.assertEqual(con_volumen["musica"]["volumen"], 0.2)

    def test_color_calido_por_defecto_y_el_informe_tiene_su_seccion(self):
        self.assertEqual(self.plan["color"]["look"], ap.COLOR_LOOKS["calido"])
        texto = ap.escribir_informe(self.informe, self.plan)
        for esperado in ("## Modo calmo", "Fundidos encadenados:", "cada 10 s en promedio", "Nivel: voz −10,0"[:11],
                         "no puede subir la música hacia el final", "**no aplica: modo calmo**", "Planos: "):
            self.assertIn(esperado, texto)
        filas = {texto: veredicto for texto, veredicto, _ in ap.lista_de_control(self.informe)}
        self.assertEqual(sum(1 for v in filas.values() if v == "no aplica: modo calmo"), len(ap.CALMO_NO_APLICA))
        self.assertEqual(filas[ap.CHECKLIST[0]], "cumple")
        self.assertEqual(json.dumps(ap.armar(self.datos, self.guia, M["medios"], medir=medida_calma)[0],
                                    sort_keys=True), json.dumps(self.plan, sort_keys=True))
        self.assertFalse([t for t in self.plan["textos"] if t["pista"] in ("cta", "titulo")])

    def test_con_una_ventana_en_el_medio_vuelve_a_quien_habla_y_el_siguiente_entra_fundido(self):
        datos = json.loads(json.dumps(self.datos))
        datos["cortes"].append({**datos["cortes"][0], "desde": 18.0, "hasta": 21.0})
        guia = dict(self.guia, principal=[{"desde": 0, "hasta": 3.7}, {"desde": 18.0, "hasta": 21.0}])
        plan, informe = ap.armar(datos, guia, M["medios"], medir=medida_calma)
        planos = sorted((c for c in plan["capas"] if c["pista"].startswith("broll")), key=lambda c: c["desde"])
        # la ventana se ve entera salvo el último fundido, donde el plano siguiente ya entra encima
        self.assertFalse([c for c in planos if ap.se_cruzan([(18.0, 21.0 - 0.4 - 1e-3)], c["desde"], c["hasta"])])
        despues = next(c for c in planos if c["desde"] >= 21.0 - 0.4 - 1e-6)
        self.assertEqual(despues["fundido_entrada"], 0.4)
        for c in planos:
            self.assertTrue(2.0 - 1e-6 <= c["hasta"] - c["desde"] <= 3.5 + 1e-6)


@unittest.skipUnless((ORIGEN_REAL / "draft_info.json").is_file(), f"no existe el borrador de muestra {ORIGEN_REAL}")
class ContraCapasCapcut(unittest.TestCase):
    """El plan se aplica de verdad, con --probar, sobre una foto del borrador de muestra."""

    def test_capas_capcut_acepta_el_plan(self):
        tmp = M["tmp"]
        origen = tmp / "origen" / ORIGEN_REAL.name
        try:
            shutil.copytree(ORIGEN_REAL, origen, ignore=shutil.ignore_patterns(".locked"))
            proyecto = json.loads((origen / "Timelines/project.json").read_text())
        except (shutil.Error, ValueError, OSError) as error:
            self.skipTest(f"{ORIGEN_REAL} no se puede leer ahora: {error}")
        lineas = [t for t in proyecto["timelines"] if not t.get("is_marked_delete")]
        linea = next((t for t in lineas if t.get("name") == LINEA), None) \
            or next(t for t in lineas if t["id"] == proyecto["main_timeline_id"])
        base = json.loads((origen / "Timelines" / linea["id"] / "draft_info.json").read_text())
        segmentos = next(t for t in base["tracks"] if t["type"] == "video" and t["segments"])["segments"]
        total = base["duration"] / 1e6
        cortes = [(s["target_timerange"]["start"] / 1e6,
                   (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / 1e6,
                   ("voz_fuerte.mp4", "voz_baja.mp4")[n % 2]) for n, s in enumerate(segmentos)]
        datos = datos_de_prueba(total, cortes)
        palabras = datos["palabras"]
        claves = [{"palabra": palabras[n]["palabra"], "en": palabras[n]["desde"]}
                  for n in range(8, len(palabras) - 2, 17)]
        self.assertEqual(sorted(p.name for p in DRAFTS.glob("ZZ prueba armar plan*")), [])
        for modo, clics, con_musica in (("abajo", "muchos", False), ("dispersos", "normal", True)):
            guia = guia_de_prueba(banco_grande(), gancho=min(4.0, total / 3), subtitulos=modo, clics=clics)
            guia["claves"] = claves
            guia["principal"] = [{"desde": 0, "hasta": 2.0}, {"desde": total - 3.0, "hasta": total}]
            guia["cta"].update(desde=total - 3.0, hasta=total - 0.2)
            guia["zooms_cara"] = [{"en": 1.0}, {"en": total - 1.0}]
            if not con_musica:
                del guia["musica"]
            plan, informe = ap.armar(datos, guia, M["medios"])           # la voz se mide de verdad
            self.assertTrue(plan["principal"].get("tramos"))             # los clips alternan dos niveles
            archivo = tmp / f"plan-capcut-{modo}.json"
            archivo.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            nombre = f"ZZ prueba armar plan {modo} (test)"
            r = subprocess.run([sys.executable, "-B", str(AQUI / "capas_capcut.py"), "--origen", str(origen),
                                "--linea", linea["name"], "--plan", str(archivo), "--nombre", nombre, "--probar",
                                str(tmp / "copias")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            copia = json.loads((tmp / "copias" / nombre / "draft_info.json").read_text())
            pistas = {t["name"]: len(t["segments"]) for t in copia["tracks"] if t.get("name")}
            self.assertEqual(pistas.get("broll"), len(plan["capas"]))
            self.assertEqual(pistas.get("titulo"), 1)
            self.assertEqual(pistas.get("cta"), 1)
            self.assertEqual(pistas.get("palabras"), sum(1 for t in plan["textos"] if t["pista"] == "palabras"))
            de_subtitulos = sum(1 for t in plan["textos"] if t["pista"].startswith("sub"))
            self.assertGreater(de_subtitulos, 20)
            if modo == "abajo":
                self.assertEqual(pistas.get("subtitulos"), de_subtitulos)       # una sola pista: no se acumulan
            else:
                self.assertEqual(sum(n for pista, n in pistas.items() if pista.startswith("sub ")), de_subtitulos)
            self.assertEqual(sum(n for pista, n in pistas.items() if pista.startswith("sfx")), len(plan["sonidos"]))
            self.assertEqual(pistas.get("musica"), 1 if con_musica else None)
            # Las fuentes propias quedan copiadas dentro de la copia y enlazadas desde cada texto.
            carpeta_de_medios = tmp / "copias" / nombre / "assets" / "capas"
            rutas = {m["font_path"] for m in copia["materials"]["texts"]}
            self.assertGreaterEqual(len(rutas), 4)      # subtítulos, título, llamado a la acción y resaltador
            for ruta in rutas:
                self.assertTrue(Path(ruta).is_file(), ruta)
                self.assertEqual(Path(ruta).parent, carpeta_de_medios)
            # La tarjeta del flash queda por encima del B-roll: su pista viene después y se dibuja después.
            tarjetas = [f for f in plan["flashes"] if f["modo"] == "capa"]
            self.assertTrue(tarjetas)
            self.assertEqual(pistas.get("flashes"), len(tarjetas))
            nombres = [t.get("name") for t in copia["tracks"]]
            self.assertGreater(nombres.index("flashes"), nombres.index("broll"))
            orden = {t["name"]: {seg["render_index"] for seg in t["segments"]} for t in copia["tracks"]
                     if t.get("name") in ("broll", "flashes")}
            self.assertGreater(min(orden["flashes"]), max(orden["broll"]))
            # Ningún elemento tuvo que cambiar de pista: el plan ya los reparte sin que se pisen.
            self.assertNotIn("se pisaban", r.stdout + r.stderr)
            self.assertFalse(any("_2" in pista for pista in pistas), pistas)
            self.assertFalse((DRAFTS / nombre).exists())


class SubtitulosQueNoEntran(unittest.TestCase):
    """Un grupo demasiado ancho se parte en dos en vez de achicar todos los subtítulos del video."""

    def test_el_grupo_ancho_se_parte_y_el_tamano_no_baja(self):
        datos = datos_de_prueba(40.0, [(0, 10, "voz_fuerte.mp4"), (10, 25, "voz_baja.mp4"), (25, 40, "voz_fuerte.mp4")])
        largas = {3: "estadounidense", 4: "internacional", 5: "proporcionado,"}
        for n, texto in largas.items():
            datos["palabras"][n]["palabra"] = texto
        plan, _ = ap.armar(datos, guia_de_prueba(banco_grande()), M["medios"], medir=medida_falsa)
        subs = [x for x in plan["textos"] if x["pista"] == "subtitulos"]
        self.assertEqual({x["tamano"] for x in subs}, {ap.SUB_ABAJO_TAMANO})
        # las tres palabras largas ya no comparten un mismo subtítulo, y todas siguen en pantalla
        juntas = [x["texto"] for x in subs if sum(w.rstrip(",") in x["texto"] for w in largas.values()) > 1]
        self.assertEqual(juntas, [])
        for w in largas.values():
            self.assertTrue(any(w.rstrip(",") in x["texto"] for x in subs), w)


class LooksDeColor(unittest.TestCase):
    """«vivo» y «frio» (2026-12-04) y un look propio pasan al bloque «color» del plan; un valor fuera de rango no."""

    def test_vivo_frio_y_propio(self):
        self.assertGreater(ap.color_de({"color": "vivo"}, False)["look"]["saturation"], ap.COLOR_LOOKS["normal"]["saturation"])
        self.assertLess(ap.color_de({"color": "frio"}, False)["look"]["temperature"], 0)
        propio = ap.color_de({"color": {"look": {"contrast": 0.3}, "compensar": False}}, False)
        self.assertEqual(propio, {"look": {"contrast": 0.3}, "compensar": False, "pistas": ["principal", "broll"]})
        with self.assertRaises(ap.ErrorGuia):
            ap.color_de({"color": {"look": {"contrast": 3}}}, False)
        with self.assertRaises(ap.ErrorGuia):
            ap.color_de({"color": "sepia"}, False)


class VariedadDeArchivos(unittest.TestCase):
    """2026-12-04: un archivo de B-roll aparece a lo sumo «usos_por_archivo» veces por video, aunque el banco
    tenga muchos pedazos de él; si hay otros archivos, se prefieren."""

    def setUp(self):
        import tempfile
        self.dir = Path(tempfile.mkdtemp())
        self.archivos = []
        for nombre in ("a.mov", "b.mov", "c.mov"):
            (self.dir / nombre).write_bytes(b"x")
            self.archivos.append(str(self.dir / nombre))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.dir)

    def planificar(self, extra=None):
        # five pieces of a.mov that match the moment, one piece each of b and c that do not
        banco = [{"archivo": self.archivos[0], "desde": 2.0 * k, "hasta": 2.0 * k + 1.5, "cuando": [0, 20]} for k in range(5)]
        banco += [{"archivo": self.archivos[1], "desde": 0, "hasta": 1.5}, {"archivo": self.archivos[2], "desde": 0, "hasta": 1.5}]
        guia = {"broll": banco, "objetivo_broll": 1.0, **(extra or {})}
        palabras = [{"palabra": f"p{i}", "desde": i * 0.5, "hasta": i * 0.5 + 0.4} for i in range(16)]
        sonda = lambda ruta: {"ancho": 1080, "alto": 1920, "duracion": 20.0}
        planos, cifras = ap.planificar_broll(guia, palabras, 8.0, self.dir, [], sonda=sonda)
        return [p["archivo"] for p in planos]

    def test_tope_por_archivo(self):
        usados = self.planificar({"usos_por_archivo": 2})
        self.assertLessEqual(usados.count(self.archivos[0]), 2)
        self.assertIn(self.archivos[1], usados)
        self.assertIn(self.archivos[2], usados)

    def test_la_guia_cambia_el_tope(self):
        # with only three files, the first three shots are the three files; then repeats fill the gaps
        self.assertEqual(set(self.planificar({"usos_por_archivo": 1})[:3]), set(self.archivos))
        self.assertGreater(self.planificar().count(self.archivos[0]), 2)     # without the key, as before
        with self.assertRaises(ap.ErrorGuia):
            self.planificar({"usos_por_archivo": 0})

if __name__ == "__main__":
    unittest.main()
