"""Dos ruedas del mismo paquete: el veredicto se toma por miembro, y se falsifica en las dos vías.

La vía peligrosa es el falso rojo: dos ruedas con los mismos miembros y contenedores distintos, que
un `sha256sum -c` sobre el archivo exterior declararía distintas. La otra es el falso verde: un byte
mutado dentro de un miembro, que un lector de contadores no vería. Las dos tienen que fallar aquí.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import warnings
import tempfile
import unittest
import zipfile

from frontera_runner import cli
from frontera_runner.paridad import comparar, leer, main, texto

MIEMBROS = {
    "paquete/__init__.py": b"__version__ = '0.1.0'\n",
    "paquete/nucleo.py": b"def suma(a, b):\n    return a + b\n",
    "paquete-0.1.0.dist-info/METADATA": b"Name: paquete\nVersion: 0.1.0\n",
}


def _rueda(carpeta, nombre, miembros, sello=0):
    """Una rueda escrita a mano. `sello` mueve la fecha de cada entrada: mismo contenido, otro ZIP."""
    ruta = os.path.join(carpeta, nombre)
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as paquete:
        for interno, cuerpo in miembros.items():
            info = zipfile.ZipInfo(interno, date_time=(1982, 1, 1, 0, 0, sello))
            info.compress_type = zipfile.ZIP_DEFLATED
            paquete.writestr(info, cuerpo)
    return ruta


class ParidadDeMiembros(unittest.TestCase):
    def setUp(self):
        self._caja = tempfile.TemporaryDirectory()
        self.caja = self._caja.name

    def tearDown(self):
        self._caja.cleanup()

    def test_dos_ruedas_con_los_mismos_miembros_y_distinto_contenedor_son_mismo_codigo(self):
        """El falso rojo que motiva la herramienta: el archivo exterior miente, los miembros no."""
        izquierda = _rueda(self.caja, "indice.whl", MIEMBROS, sello=0)
        derecha = _rueda(self.caja, "release.whl", MIEMBROS, sello=30)
        paridad = comparar(leer(izquierda), leer(derecha))
        self.assertNotEqual(
            paridad["izquierda"]["contenedor"],
            paridad["derecha"]["contenedor"],
            "la fixture no movio el contenedor: la prueba no estaria midiendo el reempaquetado",
        )
        self.assertEqual(paridad["veredicto"], "MISMO_CODIGO")
        self.assertEqual(paridad["rc"], 0)
        self.assertEqual(paridad["iguales"], len(MIEMBROS))
        self.assertEqual(paridad["alterados"], [])
        self.assertIn("MISMO_CODIGO", texto(paridad))

    def test_un_byte_mutado_diverge_y_nombra_ese_miembro(self):
        """El falso verde: un miembro cambia y el veredicto tiene que decir cual."""
        mutados = dict(MIEMBROS, **{"paquete/nucleo.py": b"def suma(a, b):\n    return a - b\n"})
        paridad = comparar(
            leer(_rueda(self.caja, "indice.whl", MIEMBROS)),
            leer(_rueda(self.caja, "release.whl", mutados, sello=30)),
        )
        self.assertEqual(paridad["veredicto"], "DIVERGE")
        self.assertEqual(paridad["rc"], 1)
        self.assertEqual([fila["miembro"] for fila in paridad["alterados"]],
                         ["paquete/nucleo.py"])
        self.assertEqual(paridad["iguales"], len(MIEMBROS) - 1)

    def test_un_miembro_que_solo_vive_en_un_lado_diverge_y_nombra_el_lado(self):
        izquierda = _rueda(self.caja, "indice.whl", MIEMBROS)
        derecha = _rueda(self.caja, "release.whl",
                         dict(MIEMBROS, **{"paquete/extra.py": b"X = 1\n"}), sello=30)
        paridad = comparar(leer(izquierda), leer(derecha))
        self.assertEqual((paridad["rc"], paridad["veredicto"]), (1, "DIVERGE"))
        self.assertEqual(paridad["solo_derecha"], ["paquete/extra.py"])
        self.assertEqual(paridad["solo_izquierda"], [])

    def test_un_archivo_que_no_es_zip_es_un_hueco_y_no_un_veredicto(self):
        ajeno = os.path.join(self.caja, "roto.whl")
        with open(ajeno, "wb") as fichero:
            fichero.write(b"esto no es un ZIP\n")
        paridad = comparar(leer(ajeno), leer(_rueda(self.caja, "release.whl", MIEMBROS)))
        self.assertEqual((paridad["rc"], paridad["veredicto"]),
                         (2, "NO_ES_RUEDA_EN_LA_IZQUIERDA"))
        self.assertEqual(paridad["izquierda"]["miembros"], 0)

    def test_una_rueda_sin_miembros_no_se_lee_como_codigo_igual(self):
        vacia = _rueda(self.caja, "vacia.whl", {})
        paridad = comparar(leer(vacia), leer(_rueda(self.caja, "otra.whl", {})))
        self.assertEqual((paridad["rc"], paridad["veredicto"]),
                         (2, "SIN_MIEMBROS_EN_LA_IZQUIERDA"))

    def test_un_nombre_repetido_es_ambiguo(self):
        """Dos entradas con el mismo nombre: que sirve la rueda depende de como se descomprima."""
        ruta = os.path.join(self.caja, "repetida.whl")
        with zipfile.ZipFile(ruta, "w") as paquete, warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # el nombre repetido es el sujeto
            paquete.writestr(zipfile.ZipInfo("paquete/__init__.py"), b"A = 1\n")
            paquete.writestr(zipfile.ZipInfo("paquete/__init__.py"), b"A = 2\n")
        paridad = comparar(leer(ruta), leer(_rueda(self.caja, "release.whl", MIEMBROS)))
        self.assertEqual((paridad["rc"], paridad["veredicto"]),
                         (2, "MIEMBRO_REPETIDO_EN_LA_IZQUIERDA"))
        self.assertEqual(paridad["izquierda"]["repetidos"], ["paquete/__init__.py"])

    def test_el_hueco_vence_a_la_diferencia(self):
        """Un lado sin medir y otro distinto no es `DIVERGE`: la diferencia puede ser el hueco."""
        ajeno = os.path.join(self.caja, "roto.whl")
        with open(ajeno, "wb") as fichero:
            fichero.write(b"tampoco es un ZIP\n")
        derecha = _rueda(self.caja, "release.whl",
                         dict(MIEMBROS, **{"paquete/extra.py": b"X = 1\n"}))
        paridad = comparar(leer(ajeno), leer(derecha))
        self.assertEqual(paridad["rc"], 2)
        self.assertNotEqual(paridad["veredicto"], "DIVERGE")
        self.assertEqual(paridad["solo_derecha"], sorted(["paquete/extra.py", *MIEMBROS]))

    def test_el_comando_paridad_devuelve_el_rc_del_veredicto(self):
        izquierda = _rueda(self.caja, "indice.whl", MIEMBROS)
        derecha = _rueda(self.caja, "release.whl", MIEMBROS, sello=30)
        mutada = _rueda(self.caja, "mutada.whl",
                        dict(MIEMBROS, **{"paquete/__init__.py": b"__version__ = '0.1.1'\n"}))
        with contextlib.redirect_stdout(io.StringIO()):
            iguales = main([izquierda, derecha])
            distintas = main([izquierda, mutada])
            por_el_frente = cli.main(["paridad", izquierda, derecha])
        self.assertEqual((iguales, distintas, por_el_frente), (0, 1, 0))

    def test_el_comando_paridad_sin_archivo_es_aridad(self):
        izquierda = _rueda(self.caja, "indice.whl", MIEMBROS)
        salida, errores = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
            rc = main([izquierda, os.path.join(self.caja, "no-existe.whl")])
        self.assertEqual(rc, 20)
        self.assertIn("no es un archivo", errores.getvalue())
        self.assertEqual(salida.getvalue(), "")

    def test_una_sola_rueda_es_aridad_y_no_un_hueco(self):
        """`2` ya significa «no medido»: un typo no puede publicarse como si el sujeto fallara."""
        izquierda = _rueda(self.caja, "indice.whl", MIEMBROS)
        errores = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errores):
            con_una = main([izquierda])
            sin_ninguna = main([])
        self.assertEqual((con_una, sin_ninguna), (20, 20))
        self.assertIn("hacen falta dos ruedas", errores.getvalue())

    def test_el_json_publica_los_dos_contenedores_y_el_veredicto(self):
        izquierda = _rueda(self.caja, "indice.whl", MIEMBROS)
        derecha = _rueda(self.caja, "release.whl", MIEMBROS, sello=30)
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            main([izquierda, derecha, "--json"])
        paridad = json.loads(salida.getvalue())
        self.assertEqual(paridad["veredicto"], "MISMO_CODIGO")
        self.assertEqual(paridad["rc"], 0)
        self.assertNotEqual(paridad["izquierda"]["contenedor"],
                            paridad["derecha"]["contenedor"])
        self.assertEqual(paridad["izquierda"]["miembros"], len(MIEMBROS))


if __name__ == "__main__":
    unittest.main()
