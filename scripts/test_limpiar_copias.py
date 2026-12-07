"""Pruebas de limpiar_copias.py. Correr con:  python3 -m unittest -v   (desde esta carpeta)

Arman una carpeta de borradores de mentira en una carpeta temporal y reemplazan `pgrep` por uno falso.
La carpeta real de CapCut no se toca.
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
HERRAMIENTA = AQUI / "limpiar_copias.py"
sys.dont_write_bytecode = True


class LimpiarCopias(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="limpiar-copias-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.drafts = self.tmp / "drafts"
        self.drafts.mkdir()
        original = self.borrador("Video")
        for v in ("v1", "v2", "v3"):
            self.borrador(f"Video · capas {v}", origen=original)
        self.borrador("Video · capas hecha a mano")             # coincide con el prefijo pero no tiene marca
        self.borrador("Otro")
        entradas = [{"draft_name": p.name, "draft_fold_path": str(p)} for p in sorted(self.drafts.iterdir())]
        (self.drafts / "root_meta_info.json").write_text(
            json.dumps({"all_draft_store": entradas, "draft_ids": 9, "root_path": str(self.drafts)}))
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.capcut_abierto(False)

    def borrador(self, nombre, origen=None):
        carpeta = self.drafts / nombre
        carpeta.mkdir()
        (carpeta / "draft_info.json").write_text("{}")
        if origen:
            (carpeta / ".generado_capas").write_text(json.dumps({"herramienta": "capas_capcut.py", "origen": str(origen)}))
        return carpeta

    def capcut_abierto(self, abierto):
        pgrep = self.bin / "pgrep"
        pgrep.write_text(f"#!/bin/sh\nexit {0 if abierto else 1}\n")
        pgrep.chmod(0o755)

    def correr(self, *args):
        entorno = {**os.environ, "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}"}
        return subprocess.run([sys.executable, str(HERRAMIENTA), "--carpeta", str(self.drafts), *args],
                              capture_output=True, text=True, env=entorno)

    def nombres(self, carpeta):
        return sorted(p.name for p in carpeta.iterdir() if p.is_dir() and not p.name.startswith("."))

    def meta(self):
        return [e["draft_name"] for e in json.loads((self.drafts / "root_meta_info.json").read_text())["all_draft_store"]]

    def test_probar_no_mueve_nada(self):
        antes = self.nombres(self.drafts)
        corrida = self.correr("--prefijo", "Video · capas", "--probar")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertIn("Iría a la papelera: «Video · capas v1»", corrida.stdout)
        self.assertEqual(self.nombres(self.drafts), antes)
        self.assertFalse((self.drafts / ".recycle_bin").exists())

    def test_prefijo_mueve_solo_las_copias_marcadas_y_respeta_excepto(self):
        corrida = self.correr("--prefijo", "Video · capas", "--excepto", "Video · capas v3")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertEqual(self.nombres(self.drafts), ["Otro", "Video", "Video · capas hecha a mano", "Video · capas v3"])
        self.assertEqual(self.nombres(self.drafts / ".recycle_bin"), ["Video · capas v1", "Video · capas v2"])
        self.assertNotIn("Video · capas v1", self.meta())
        self.assertIn("Video · capas v3", self.meta())
        self.assertIn("no la creó capas_capcut.py", corrida.stdout)
        respaldos = list(self.drafts.glob("root_meta_info.respaldo-*.json"))
        self.assertEqual(len(respaldos), 1)
        self.assertEqual(len(json.loads(respaldos[0].read_text())["all_draft_store"]), 6)

    def test_nunca_mueve_el_original(self):
        corrida = self.correr("Video", "Video · capas v1")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertTrue((self.drafts / "Video").is_dir())
        self.assertIn("Se deja: «Video» (es el origen de una copia)", corrida.stdout)
        self.assertTrue((self.drafts / ".recycle_bin" / "Video · capas v1").is_dir())

    def test_se_niega_con_capcut_abierto(self):
        self.capcut_abierto(True)
        corrida = self.correr("Video · capas v1")
        self.assertEqual(corrida.returncode, 2)
        self.assertIn("CapCut está abierto", corrida.stderr)
        self.assertTrue((self.drafts / "Video · capas v1").is_dir())

    def test_nombre_repetido_en_la_papelera(self):
        (self.drafts / ".recycle_bin" / "Video · capas v1").mkdir(parents=True)
        corrida = self.correr("Video · capas v1")
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertTrue((self.drafts / ".recycle_bin" / "Video · capas v1 (2)").is_dir())

    def test_sin_nombres_ni_prefijo_es_un_error(self):
        self.assertEqual(self.correr().returncode, 2)
        self.assertEqual(self.correr("--prefijo", " ").returncode, 2)


if __name__ == "__main__":
    unittest.main()
