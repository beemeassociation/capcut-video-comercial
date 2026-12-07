"""Pruebas de transcribir_linea.py. Correr con:  python3 -m unittest -v test_transcribir_linea   (desde esta carpeta)

Arman un borrador mínimo de CapCut (un draft_info.json) con clips generados por ffmpeg en una carpeta temporal
y reemplazan el modelo de transcripción por uno falso: no hace falta mlx-whisper. Nunca tocan la carpeta de
borradores de CapCut.
"""
import contextlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from array import array
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(AQUI))
import transcribir_linea as tl  # noqa: E402

M = {}
F = tl.FRECUENCIA


def setUpModule():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise unittest.SkipTest("hace falta ffmpeg para generar los medios de prueba")
    tmp = Path(tempfile.mkdtemp(prefix="transcribir-linea-test-")).resolve()
    M["tmp"] = tmp
    lavfi = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    # Quien habla, a cámara: un clip con un tono de 440 Hz. La voz en off: otro archivo, con un tono de 660 Hz.
    subprocess.run(lavfi + ["color=c=gray:s=64x112:r=30:d=12", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=12,volume=0.25", "-shortest", "-pix_fmt", "yuv420p",
                            str(tmp / "camara.mp4")], check=True)
    subprocess.run(lavfi + ["sine=frequency=660:duration=20,volume=0.25", str(tmp / "voz_en_off.wav")], check=True)
    falso = types.ModuleType("mlx_whisper")
    falso.transcribe = lambda ruta, **_: {"segments": [{
        "start": 0.1, "end": 1.0, "text": " hola", "no_speech_prob": 0.0,
        "words": [{"start": 0.1, "end": 0.5, "word": " hola"}]}]}
    M["antes"] = sys.modules.get("mlx_whisper")
    sys.modules["mlx_whisper"] = falso


def tearDownModule():
    if M.get("antes") is not None:
        sys.modules["mlx_whisper"] = M["antes"]
    else:
        sys.modules.pop("mlx_whisper", None)
    if M.get("tmp") and not os.environ.get("TRANSCRIBIR_CONSERVAR"):
        shutil.rmtree(M["tmp"], ignore_errors=True)


def us(segundos):
    return int(round(segundos * 1e6))


def segmento(material, desde, dura, fuente, volumen=1.0, velocidad=1.0):
    return {"material_id": material, "target_timerange": {"start": us(desde), "duration": us(dura / velocidad)},
            "source_timerange": {"start": us(fuente), "duration": us(dura)}, "speed": velocidad, "volume": volumen}


def borrador(nombre, videos, audios=()):
    """Una carpeta de borrador con draft_info.json. `videos` y `audios`: [(desde, dura, fuente, volumen, velocidad)]."""
    carpeta = M["tmp"] / nombre
    carpeta.mkdir(exist_ok=True)
    pistas = [{"type": "video", "segments": [segmento("v", *s) for s in videos]}]
    if audios:
        pistas.append({"type": "text", "segments": []})
        pistas.append({"type": "audio", "segments": [segmento("a", *s) for s in audios]})
    d = {"duration": 0, "tracks": pistas,
         "materials": {"videos": [{"id": "v", "path": str(M["tmp"] / "camara.mp4")}],
                       "audios": [{"id": "a", "path": str(M["tmp"] / "voz_en_off.wav"), "type": "extract_music"}]}}
    (carpeta / "draft_info.json").write_text(json.dumps(d), encoding="utf-8")
    return carpeta, d


def transcribir(carpeta, *extra):
    salida = M["tmp"] / f"salida-{carpeta.name}-{len(list(M['tmp'].iterdir()))}"
    with contextlib.redirect_stdout(io.StringIO()):
        tl.main(["--origen", str(carpeta), "--salida", str(salida), *extra])
    return salida, json.loads((salida / "palabras.json").read_text(encoding="utf-8"))


def muestras(ruta):
    with wave.open(str(ruta)) as w:
        self_datos = array("h")
        self_datos.frombytes(w.readframes(w.getnframes()))
    if sys.byteorder == "big":
        self_datos.byteswap()
    return self_datos


def rms(datos, desde, hasta):
    tramo = datos[int((desde + 0.05) * F):int((hasta - 0.05) * F)]
    return math.sqrt(sum(x * x for x in tramo) / max(1, len(tramo)))


class VozEnPistasDeAudio(unittest.TestCase):
    """Como «voz en off»: un clip a cámara y el resto voz en off en una pista de audio."""

    @classmethod
    def setUpClass(cls):
        cls.carpeta, _ = borrador("voz-en-off", videos=[(0.0, 3.0, 0.5, 1.0, 1.0)],
                                  audios=[(0.0, 2.0, 0.0, 0.0, 1.0),       # silenciado (volumen 0)
                                          (3.0, 3.0, 2.0, 2.0, 1.0),       # volumen 2
                                          (6.0, 2.0, 5.0, 0.0, 1.0),       # silenciado
                                          (8.0, 2.0, 9.0, 1.0, 1.0)])      # volumen 1
        cls.salida, cls.datos = transcribir(cls.carpeta)
        cls.audio = muestras(cls.salida / "audio.wav")

    def test_palabras_json_marca_la_voz_en_audio_con_sus_elementos_y_el_nivel_de_cada_clip(self):
        datos = self.datos
        self.assertIs(datos["voz_en_audio"], True)
        self.assertAlmostEqual(datos["duracion"], 10.0, places=3)       # la línea dura lo que la última voz
        self.assertEqual([(a["desde"], a["hasta"], a["volumen"]) for a in datos["audios"]],
                         [(0.0, 2.0, 0.0), (3.0, 6.0, 2.0), (6.0, 8.0, 0.0), (8.0, 10.0, 1.0)])
        for a in datos["audios"]:
            self.assertEqual(Path(a["archivo"]).name, "voz_en_off.wav")
            self.assertIn("nivel_lufs", a)
        (corte,) = datos["cortes"]
        self.assertIsInstance(corte["nivel_lufs"], float)
        self.assertLess(corte["nivel_lufs"], -5)
        self.assertNotIn("principal", datos)
        guion = (self.salida / "guion.md").read_text(encoding="utf-8")
        self.assertIn("## Pistas de audio (la voz va acá)", guion)

    def test_la_mezcla_respeta_el_volumen_de_cada_elemento_y_el_cero_silencia(self):
        audio = self.audio
        self.assertEqual(len(audio), 10 * F)
        a_camara, doble, simple = rms(audio, 0, 3), rms(audio, 3, 6), rms(audio, 8, 10)
        self.assertGreater(a_camara, 300)                      # el clip a cámara suena (la voz silenciada no)
        self.assertLess(rms(audio, 6, 8), 5)                   # volumen 0: silencio
        self.assertAlmostEqual(doble / simple, 2.0, delta=0.05)  # volumen 2 contra volumen 1, mismo archivo

    def test_una_mezcla_que_se_pasa_del_maximo_se_baja_entera_sin_recortar(self):
        carpeta, _ = borrador("voz-a-10", videos=[(0.0, 2.0, 0.5, 1.0, 1.0)],
                              audios=[(2.0, 2.0, 0.0, 10.0, 1.0)])       # como en «voz en off»: volumen 10
        salida, _ = transcribir(carpeta)
        audio = muestras(salida / "audio.wav")
        self.assertLessEqual(max(abs(x) for x in audio), 32767)
        self.assertLess(sum(1 for x in audio if abs(x) >= 32766), 5)      # no quedó cuadrada
        self.assertAlmostEqual(rms(audio, 2, 4) / rms(audio, 0, 2), 10.0, delta=0.5)


class SinPistasDeAudio(unittest.TestCase):
    """Lo de antes sigue igual: solo la pista principal."""

    def test_el_audio_es_el_del_clip_tal_cual_y_no_hay_bloque_de_audios(self):
        carpeta, _ = borrador("solo-video", videos=[(0.0, 2.0, 0.5, 1.0, 1.0), (2.0, 1.5, 6.0, 1.0, 1.0)])
        salida, datos = transcribir(carpeta)
        for clave in ("audios", "voz_en_audio", "principal"):
            self.assertNotIn(clave, datos)
        esperado = b"".join(tl.audio_del_corte({"archivo": str(M["tmp"] / "camara.mp4"), "fuente_desde": a,
                                                 "fuente_dura": b, "velocidad": 1.0})[:int(b * F) * 2]
                            for a, b in ((0.5, 2.0), (6.0, 1.5)))
        with wave.open(str(salida / "audio.wav")) as w:
            self.assertEqual(w.readframes(w.getnframes()), esperado)

    def test_velocidad_unica_como_antes(self):
        carpeta, _ = borrador("velocidad-unica", videos=[(0.0, 2.0, 0.5, 1.0, 1.0), (2.0, 3.0, 4.0, 1.0, 1.0)])
        _, datos = transcribir(carpeta, "--velocidad", "1.25")
        self.assertEqual(datos["principal"], {"velocidad": 1.25})
        self.assertEqual([(c["desde"], c["hasta"]) for c in datos["cortes"]], [(0.0, 1.6), (1.6, 4.0)])


class VelocidadPorClip(unittest.TestCase):
    CLIPS = [(0.0, 3.0, 0.5, 1.0, 1.0), (3.0, 2.0, 4.0, 1.0, 1.0), (5.0, 4.0, 7.0, 1.0, 2.0)]   # el último ya a 2×

    def test_cada_clip_dura_su_fuente_sobre_las_dos_velocidades_y_quedan_seguidos(self):
        carpeta, _ = borrador("velocidades", videos=self.CLIPS)
        salida, datos = transcribir(carpeta, "--velocidades", "1,1.1,1.05")
        self.assertEqual(datos["principal"], {"velocidades": [1.0, 1.1, 1.05]})
        largos = [3.0 / 1.0, 2.0 / 1.1, 4.0 / (2.0 * 1.05)]
        cursor = 0.0
        for corte, largo in zip(datos["cortes"], largos):
            self.assertAlmostEqual(corte["desde"], cursor, places=3)
            self.assertAlmostEqual(corte["hasta"] - corte["desde"], largo, places=3)
            cursor += largo
        self.assertEqual([c["velocidad"] for c in datos["cortes"]], [1.0, 1.1, 2.1])
        self.assertAlmostEqual(datos["duracion"], sum(largos), places=3)
        with wave.open(str(salida / "audio.wav")) as w:
            self.assertEqual(w.getnframes(), int(sum(largos) * F))

    def test_van_despues_del_recorte_una_por_clip(self):
        nuevos, principal = tl.recortar_y_acelerar(tl.cortes_de_la_linea(borrador("recorte", self.CLIPS)[1]),
                                                   3.0, None, velocidades=[1.1, 1.0])
        self.assertEqual(principal, {"desde": 3.0, "velocidades": [1.1, 1.0]})
        self.assertAlmostEqual(nuevos[0]["hasta"], 2.0 / 1.1, places=6)
        with self.assertRaises(tl.ErrorCapas) as error:
            tl.recortar_y_acelerar(tl.cortes_de_la_linea(borrador("recorte", self.CLIPS)[1]), 3.0, None,
                                   velocidades=[1.1, 1.0, 1.0])
        self.assertIn("uno por clip", str(error.exception))
        todas_1, principal = tl.recortar_y_acelerar(tl.cortes_de_la_linea(borrador("recorte", self.CLIPS)[1]),
                                                    None, None, velocidades=[1, 1, 1])
        self.assertEqual(principal, {})

    def test_no_se_puede_junto_con_velocidad_ni_con_valores_raros(self):
        carpeta, _ = borrador("excluyentes", videos=self.CLIPS)
        with self.assertRaises(SystemExit):
            with open(os.devnull, "w") as nada:
                antes, sys.stderr = sys.stderr, nada
                try:
                    transcribir(carpeta, "--velocidad", "1.1", "--velocidades", "1,1,1")
                finally:
                    sys.stderr = antes
        for malo in ("1;1;1", "rápido", "1,9,1"):
            with self.assertRaises(tl.ErrorCapas):
                transcribir(carpeta, "--velocidades", malo)

    def test_con_pistas_de_audio_y_velocidad_distinta_de_1_es_un_error_claro(self):
        carpeta, _ = borrador("audio-y-velocidad", videos=self.CLIPS, audios=[(0.0, 2.0, 0.0, 1.0, 1.0)])
        for extra in (["--velocidades", "1,1.1,1"], ["--velocidad", "1.1"]):
            with self.assertRaises(tl.ErrorCapas) as error:
                transcribir(carpeta, *extra)
            self.assertIn("pistas de audio propias", str(error.exception))
        _, datos = transcribir(carpeta, "--velocidades", "1,1,1")              # todas en 1: se puede
        self.assertEqual(len(datos["audios"]), 1)


class RecorteConPistasDeAudio(unittest.TestCase):
    def test_el_recorte_corre_los_audios_y_uno_que_lo_cruza_es_un_error(self):
        clips = [(0.0, 3.0, 0.5, 1.0, 1.0), (3.0, 4.0, 4.0, 1.0, 1.0)]
        carpeta, _ = borrador("recorte-audio", videos=clips, audios=[(1.0, 1.5, 0.0, 1.0, 1.0),
                                                                     (4.0, 2.0, 3.0, 1.0, 1.0)])
        _, datos = transcribir(carpeta, "--desde", "3")
        self.assertEqual([(a["desde"], a["hasta"]) for a in datos["audios"]], [(1.0, 3.0)])
        self.assertEqual(datos["principal"], {"desde": 3.0})
        carpeta, _ = borrador("recorte-cruza", videos=clips, audios=[(2.0, 2.0, 0.0, 1.0, 1.0)])
        with self.assertRaises(tl.ErrorCapas) as error:
            transcribir(carpeta, "--desde", "3")
        self.assertIn("cruza el recorte", str(error.exception))



class CompactadoSeAnota(unittest.TestCase):
    """Si los clips se mueven (huecos cerrados, primer clip en 0) aunque la velocidad sea 1, el bloque
    «principal» lo dice, para que capas_capcut.py compacte igual; un recorte solo no hace falta anotarlo."""

    CORTES = [{"desde": 0.067, "hasta": 2.0, "archivo": "a.mov", "fuente_desde": 0.0, "fuente_dura": 1.933, "velocidad": 1.0},
              {"desde": 2.1, "hasta": 4.0, "archivo": "a.mov", "fuente_desde": 3.0, "fuente_dura": 1.9, "velocidad": 1.0}]

    def test_con_huecos_y_velocidad_1_se_anota(self):
        nuevos, principal = tl.recortar_y_acelerar(json.loads(json.dumps(self.CORTES)), None, None, 1.0, [1.0, 1.0])
        self.assertEqual(principal, {"velocidades": [1.0, 1.0]})
        self.assertEqual(nuevos[0]["desde"], 0.0)
        self.assertAlmostEqual(nuevos[1]["desde"], nuevos[0]["hasta"])
        _, principal = tl.recortar_y_acelerar(json.loads(json.dumps(self.CORTES)), None, None, 1.0)
        self.assertEqual(principal, {"velocidad": 1.0})

    def test_sin_huecos_ni_velocidad_no_se_anota(self):
        cortes = [{**c, "desde": round(c["desde"] - 0.067, 3)} for c in self.CORTES]
        cortes[1]["desde"] = cortes[0]["desde"] + cortes[0]["fuente_dura"]
        _, principal = tl.recortar_y_acelerar(cortes, None, None, 1.0)
        self.assertEqual(principal, {})

if __name__ == "__main__":
    unittest.main()
