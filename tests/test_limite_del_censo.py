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

from frontera_runner.ampliacion import medir  # noqa: E402
from frontera_runner.ampliacion import salida as salida_ampliacion  # noqa: E402
from frontera_runner.ceros import censar, salida  # noqa: E402
from frontera_runner.cli import RC_HUECO, RC_OK  # noqa: E402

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
    return _censo_y_medida_de_los_moldes()[0]


def _censo_y_medida_de_los_moldes() -> tuple:
    """El censo y el recuento de lo que el censo no mira, sobre los mismos once archivos."""
    with tempfile.TemporaryDirectory() as carpetas:
        raiz = pathlib.Path(carpetas)
        for nombre, (fuente, _) in MOLDES.items():
            (raiz / (nombre + ".py")).write_text(fuente, encoding="utf-8")
        return censar(str(raiz)), medir(str(raiz))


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


class ElDenominadorDelLimiteTest(unittest.TestCase):
    """Cuanto queda fuera del alcance, contado sobre el mismo dominio que el censo recorre.

    El README publica que seis formas quedan fuera por alcance. Un alcance sin denominador se lee
    como un cero, y por eso hay un recuento: estos asertos lo atan a las once formas de este archivo
    para que el numero del README no pueda crecer sin que alguien lo escriba.
    """

    def test_las_seis_formas_mudas_cuentan_una_vez_cada_una_y_no_son_hallazgos(self):
        censo, medida = _censo_y_medida_de_los_moldes()
        mudas = [n for n, (_, forma) in MOLDES.items() if not forma and n != EXCLUIDA_POR_CONTRATO]
        self.assertEqual(len(mudas), 6, "la tabla declara seis formas fuera de alcance")
        self.assertEqual({k: v for k, v in medida["por_forma"].items() if v},
                         {"SETDEFAULT": 1, "TERNARIO_CERO": 1, "GUARDA_CERO": 1,
                          "DEFAULTDICT_CERO": 1, "CONTADOR_VACIO": 1, "CERO_POR_NOMBRE": 1})
        self.assertEqual(medida["sitios_mudos"], 6)
        self.assertEqual(len(censo["hallazgos"]), 4,
                         "las seis formas mudas no pueden colarse como hallazgos del censo")

    def test_lo_que_el_censo_si_ve_se_cuenta_como_visto_y_no_como_mudo(self):
        """Las dos cuentas no se solapan: un `get(k, 0)` es un hallazgo, no un sitio fuera de alcance."""
        censo, medida = _censo_y_medida_de_los_moldes()
        self.assertEqual({k: v for k, v in medida["vistas"].items() if v}, {"GET": 1, "OR": 3})
        self.assertEqual(medida["sitios_vistos"], len(censo["hallazgos"]))

    def test_el_denominador_recorre_el_mismo_dominio_que_el_censo(self):
        """Si las podas divergen, los dos numeros no se pueden restar y el cociente es falso."""
        censo, medida = _censo_y_medida_de_los_moldes()
        self.assertEqual(medida["archivos"], censo["archivos"])
        self.assertEqual(medida["archivos"], len(MOLDES))
        self.assertEqual(medida["ilegibles"], len(censo["ilegibles"]))

    def test_el_marcador_de_control_no_mueve_el_denominador_segun_como_se_materialice(self):
        """El denominador de `ampliacion` no puede depender de cómo se materializó el árbol."""
        with tempfile.TemporaryDirectory() as carpetas:
            raiz = pathlib.Path(carpetas)
            como_fichero = raiz / "worktree"
            como_directorio = raiz / "checkout"
            (como_directorio / ".git" / "objects").mkdir(parents=True)
            como_fichero.mkdir()
            (como_fichero / ".git").write_text("gitdir: /otro/.git/worktrees/arbol\n",
                                               encoding="utf-8")
            for lado in (como_fichero, como_directorio):
                (lado / "lector.py").write_text("a = r.get('nuevos', 0)\n", encoding="utf-8")
            en_worktree = medir(str(como_fichero))
            en_checkout = medir(str(como_directorio))
        self.assertEqual(en_worktree["podados"], 0)
        self.assertEqual(en_checkout["podados"], 0)
        self.assertEqual(en_worktree["archivos"], en_checkout["archivos"])

    def test_un_arbol_sin_archivos_legibles_no_mide_cero_sitios(self):
        with tempfile.TemporaryDirectory() as carpetas:
            raiz = pathlib.Path(carpetas)
            (raiz / "roto.py").write_text("def f(:\n", encoding="utf-8")
            medida = medir(str(raiz))
        self.assertEqual(medida["archivos"], 0)
        self.assertEqual(medida["sitios_mudos"], 0)
        self.assertEqual(salida_ampliacion(medida)[0], RC_HUECO,
                         "sin superficie, `0 sitios fuera de alcance` es un hueco, no una medida")


if __name__ == "__main__":
    unittest.main()
