"""Las once formas de escribir un cero que no se midio: cuatro las ve el censo, siete no.

`ceros.py` decide con dos predicados y nada mas: un `get` cuyo segundo argumento es un cero
literal, y un `or` con un cero entre sus valores. Ese es el limite del instrumento, y un limite sin
publicar se lee como un cero: un arbol lleno de `setdefault(k, 0)` censa limpio, y el conteo limpio
se lee como "no hay ceros". Este archivo fija las once formas.

El numero que el README publica se coteja aqui contra estas formas, para que la tabla del README y
el instrumento no puedan divergir en silencio: si alguien ensancha las reglas, este archivo cambia
a proposito y el README lo tiene que decir.

De las siete que no se ven, una esta fuera por contrato —`False` no es un numero aqui, y eso lo
declara `es_cero`— y seis estan fuera porque ninguna de las dos reglas las mira. No son un defecto
pendiente: son la superficie declarada. Anadir `setdefault` o `defaultdict` es una decision con su
propia medida —cuantas apariciones hay en arboles ajenos y cuanto ruido mete— no una ampliacion
gratuita del alcance.
"""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from frontera_runner.ceros import censar, salida  # noqa: E402
from frontera_runner.cli import RC_OK  # noqa: E402

#: forma -> (fuente, forma que el censo publica, o None si no la ve). Una forma por archivo, una
#: sola aparicion por archivo: asi el veredicto es del molde y no del vecindario.
MOLDES = {
    "01_get_constante": ('def f(d):\n    return d.get("k", 0)\n', "GET"),
    "02_or_entero": ('def f(x):\n    return x or 0\n', "OR"),
    "03_or_flotante": ('def f(x):\n    return x or 0.0\n', "OR"),
    "04_get_sin_default_y_or": ('def f(d):\n    return d.get("k") or 0\n', "OR"),
    "05_setdefault": ('def f(d):\n    d.setdefault("k", 0)\n    return d["k"]\n', None),
    "06_condicional": ("def f(d, k):\n    return 0 if k not in d else d[k]\n", None),
    "07_si_no_esta": ("def f(d, k):\n    if k not in d:\n        d[k] = 0\n    return d[k]\n", None),
    "08_defaultdict": (
        "import collections\n\n\ndef f():\n    d = collections.defaultdict(int)\n"
        '    return d["k"]\n',
        None,
    ),
    "09_contador": (
        "import collections\n\n\ndef f():\n    c = collections.Counter()\n"
        '    return c["k"]\n',
        None,
    ),
    "10_cero_por_nombre": ('CERO = 0\n\n\ndef f(d):\n    return d.get("k", CERO)\n', None),
    "11_falso_no_es_cero": ('def f(d):\n    return d.get("k", False)\n', None),
}

#: La unica que no se ve por contrato y no por alcance.
EXCLUIDA_POR_CONTRATO = "11_falso_no_es_cero"


def _censo_de_los_moldes() -> dict:
    with tempfile.TemporaryDirectory() as carpetas:
        raiz = pathlib.Path(carpetas)
        for nombre, (fuente, _) in MOLDES.items():
            (raiz / (nombre + ".py")).write_text(fuente, encoding="utf-8")
        return censar(str(raiz))


class ElLimiteDelCensoTest(unittest.TestCase):
    def test_cada_forma_da_exactamente_la_forma_que_la_tabla_declara(self):
        censo = _censo_de_los_moldes()
        vistas = {}
        for hallazgo in censo["hallazgos"]:
            vistas.setdefault(hallazgo["archivo"], []).append(hallazgo["forma"])
        declarado = {nombre + ".py": ([forma] if forma else []) for nombre, (_, forma) in MOLDES.items()}
        self.assertEqual(
            vistas, {k: v for k, v in declarado.items() if v},
            "el censo ve %d formas y la tabla declara %d: la regla cambio y el limite publicado "
            "tambien tiene que cambiar" % (len(vistas), sum(1 for v in declarado.values() if v)),
        )
        self.assertEqual(censo["archivos"], len(MOLDES))
        self.assertEqual(censo["ilegibles"], [])

    def test_el_recuento_que_publica_el_readme_es_el_que_este_archivo_mide(self):
        vistos = sum(1 for _, forma in MOLDES.values() if forma)
        total = len(MOLDES)
        texto = (RAIZ / "README.md").read_text(encoding="utf-8")
        self.assertIn(
            "%d of %d" % (vistos, total), texto,
            "README.md tiene que publicar %d of %d formas vistas: un limite sin recuento se lee "
            "como un cero" % (vistos, total),
        )

    def test_un_arbol_de_formas_mudas_sale_limpio_por_el_limite_y_no_por_el_sujeto(self):
        """El modo de fallo completo, en un solo aserto: RC 0 con los ceros delante.

        Un arbol escrito entero con las seis formas que ninguna regla mira censa `0` hallazgos y
        sale `0`. No es un defecto del codigo sino del alcance, y por eso el limite se publica con
        recuento: un `0` sin la superficie al lado se lee como "este arbol no escribe ceros".
        """
        mudas = {n: f for n, (f, forma) in MOLDES.items() if not forma and n != EXCLUIDA_POR_CONTRATO}
        with tempfile.TemporaryDirectory() as carpetas:
            raiz = pathlib.Path(carpetas)
            for nombre, fuente in mudas.items():
                (raiz / (nombre + ".py")).write_text(fuente, encoding="utf-8")
            censo = censar(str(raiz))
        self.assertEqual(censo["archivos"], len(mudas))
        self.assertEqual(censo["hallazgos"], [])
        self.assertEqual(salida(censo)[0], RC_OK, "el arbol mudo tiene que salir limpio: es el modo de fallo")


if __name__ == "__main__":
    unittest.main()
