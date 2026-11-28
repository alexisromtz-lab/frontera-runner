"""La guardia del indice contesta cuatro casos, y ninguno de ellos es "sube y veras"."""

import importlib.util
import io
import unittest
import urllib.error
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
RUTA = RAIZ / ".github" / "scripts" / "guardia_indice.py"

ESPECIFICACION = importlib.util.spec_from_file_location("guardia_indice", RUTA)
guardia = importlib.util.module_from_spec(ESPECIFICACION)
ESPECIFICACION.loader.exec_module(guardia)


def abrir_con(cuerpo=None, error=None):
    def abrir(url, timeout=None):
        if error is not None:
            raise error
        return io.BytesIO(cuerpo)

    return abrir


class LaGuardiaDelIndiceTest(unittest.TestCase):
    def test_una_version_que_el_indice_ya_sirve_no_se_republica_y_no_es_un_rojo(self):
        rc, mensaje = guardia.decidir("0.2.8", abrir_con(b'{"info": {"version": "0.2.8"}}'))
        self.assertEqual(rc, 0)
        self.assertIn("YA_SERVIDA", mensaje)

    def test_una_version_que_el_indice_no_sirve_se_publica(self):
        rc, mensaje = guardia.decidir("0.2.9", abrir_con(b'{"info": {"version": "0.2.8"}}'))
        self.assertEqual(rc, 0)
        self.assertIn("0.2.8", mensaje)
        self.assertIn("0.2.9", mensaje)

    def test_un_proyecto_que_no_existe_es_la_primera_version(self):
        rc, mensaje = guardia.decidir(
            "0.1.0", abrir_con(error=urllib.error.HTTPError("u", 404, "no", {}, None))
        )
        self.assertEqual(rc, 0)
        self.assertIn("primera version", mensaje)

    def test_un_indice_que_no_contesta_no_autoriza_a_subir(self):
        for error in (
            urllib.error.HTTPError("u", 500, "roto", {}, None),
            urllib.error.URLError("sin red"),
        ):
            with self.subTest(error=type(error).__name__):
                rc, mensaje = guardia.decidir("0.2.9", abrir_con(error=error))
                self.assertEqual(rc, 2)
                self.assertIn("NO_MEDIDO", mensaje)


if __name__ == "__main__":
    unittest.main()
