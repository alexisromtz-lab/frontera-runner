"""Un recibo que dice `INSTRUMENTO_AUSENTE` y se detiene deja al lector en un callejon.

Este paquete se publica en el indice; ninguno de los cuatro instrumentos esta ahi -- medido el
28-Nov-2026, `pypi.org/pypi/<instrumento>/json` responde `404` para los cuatro. Asi que el nombre
del instrumento que falta no basta para repararlo: sin la rueda exacta, el lector tendria que
adivinar de que repositorio bajarla y en que etiqueta. `remedio` es esa rueda, escrita.

Lo que se mide aqui es la derivacion, no el texto: cada instrumento declara la suya, la fila la
hereda, y un instrumento sin rueda publicada no la inventa.
"""

from __future__ import annotations

import os
import pathlib
import re
import shlex
import sys
import tempfile
import unittest
import urllib.error
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import frontera_runner  # noqa: E402
from frontera_runner import instrumentos as inst  # noqa: E402
from frontera_runner import recibo  # noqa: E402
from frontera_runner import render  # noqa: E402
from frontera_runner import runner  # noqa: E402

#: La forma de un activo de release, no de una promesa: repositorio, etiqueta y nombre PEP 427.
ACTIVO = re.compile(
    r"^https://github\.com/alexisromtz-lab/(?P<repo>[a-z0-9-]+)/releases/download/"
    r"(?P<etiqueta>v(?P<version>\d+\.\d+\.\d+))/"
    r"(?P<rueda>(?P<paquete>[a-z0-9_]+)-(?P=version)-py3-none-any\.whl)$"
)


def _sujeto_con_python(caja: str) -> str:
    """Un sujeto que el triaje admite: sin superficie no hay ausencia que remediar."""
    sujeto = os.path.join(caja, "sujeto")
    os.makedirs(os.path.join(sujeto, "paquete"), exist_ok=True)
    pathlib.Path(sujeto, "paquete", "__init__.py").write_text("X = 1\n", encoding="utf-8")
    pathlib.Path(sujeto, "test_algo.py").write_text(
        "def test_uno():\n    assert True\n", encoding="utf-8")
    pathlib.Path(sujeto, "pyproject.toml").write_text(
        '[project]\nname = "sujeto"\nversion = "0.0.1"\n', encoding="utf-8")
    return sujeto


class TestLaRuedaDeclarada(unittest.TestCase):
    """Cada instrumento apunta a su propio repositorio, en la etiqueta de su version."""

    def test_los_cuatro_declaran_activo_de_su_propio_repositorio(self):
        for instrumento in inst.INSTRUMENTOS:
            with self.subTest(instrumento=instrumento.nombre):
                hallado = ACTIVO.match(instrumento.rueda)
                self.assertIsNotNone(hallado, "no es un activo de release: %r" % instrumento.rueda)
                self.assertEqual(hallado.group("repo"), instrumento.nombre)
                # `fiber-ast-lint` se instala como `fiber_ast_lint`: el guion es del repositorio,
                # el guion bajo es del wheel, y confundirlos da un 404 que solo se ve al bajar.
                self.assertEqual(hallado.group("paquete"), instrumento.nombre.replace("-", "_"))

    def test_la_etiqueta_del_activo_es_la_version_de_la_rueda(self):
        for instrumento in inst.INSTRUMENTOS:
            with self.subTest(instrumento=instrumento.nombre):
                hallado = ACTIVO.match(instrumento.rueda)
                self.assertEqual(hallado.group("etiqueta"), "v" + hallado.group("version"))

    def test_el_remedio_nombra_el_activo_publicado_del_generador(self):
        """El primer termino del remedio tambien tiene que existir fuera del arbol.

        Medido el 28-Nov-2026: la forma de indice (`frontera-runner==0.2.3`) contesto
        `No solution found` porque el indice solo servia 0.2.0. Un remedio cuyos cinco terminos
        son activos de Release no depende de que el indice este al dia.
        """
        hallado = ACTIVO.match(inst.URL_DEL_GENERADOR.format(version=frontera_runner.__version__))
        self.assertIsNotNone(hallado, "el generador no se nombra por activo de release: %r"
                             % (inst.URL_DEL_GENERADOR,))
        self.assertEqual(hallado.group("repo"), "frontera-runner")
        self.assertEqual(hallado.group("paquete"), "frontera_runner")
        self.assertEqual(hallado.group("version"), frontera_runner.__version__,
                         "la rueda tiene que ser la de la version que firma el recibo")


class TestElRemedioSeDeriva(unittest.TestCase):
    """La fila hereda lo declarado; nada se estampa de oficio."""

    def setUp(self):
        self.caja = tempfile.mkdtemp(prefix="frontera-remedio-")
        self.sujeto = _sujeto_con_python(self.caja)
        # Una raiz vacia: el instrumento esta prometido y no esta, que es el caso a remediar.
        self.raiz = os.path.join(self.caja, "herramientas")
        os.makedirs(self.raiz, exist_ok=True)

    def tearDown(self):
        import shutil

        shutil.rmtree(self.caja, ignore_errors=True)

    def test_un_instrumento_ausente_publica_la_linea_que_lo_instala(self):
        cuerpo = runner.correr(self.sujeto, raiz=self.raiz, tiempo_limite=30)
        ausentes = {n: r for n, r in cuerpo["ejecutores"].items()
                    if r["estado"] == runner.NO_EJECUTADO}
        self.assertTrue(ausentes, "el sujeto de prueba no produjo ninguna ausencia que remediar")
        for nombre, registro in ausentes.items():
            with self.subTest(instrumento=nombre):
                self.assertEqual(registro["razon"], "INSTRUMENTO_AUSENTE")
                self.assertIn("remedio", registro)
                self.assertIn(inst.URL_DEL_GENERADOR.format(
                    version=frontera_runner.__version__), registro["remedio"])
                self.assertNotIn("frontera-runner==", registro["remedio"],
                                 "un remedio contra el indice nombra una version que el indice "
                                 "no sirve: medido el 28-Nov-2026, `uvx` contesto `No solution "
                                 "found` para 0.2.3 antes de que esta linea fuera por activo")
                self.assertIn(inst.POR_NOMBRE[nombre].rueda, registro["remedio"])

    def test_la_linea_se_puede_pegar_tal_cual(self):
        """Un remedio que `uvx` no sabe partir no es una linea, es una cita."""
        instrumento = inst.INSTRUMENTOS[0]
        piezas = shlex.split(instrumento.remedio("sujeto"))
        self.assertEqual(piezas[:2], ["uvx", "--from"],
                         "la primera pieza tiene que ser el runner, no el instrumento")
        self.assertEqual(piezas[2], inst.URL_DEL_GENERADOR.format(
            version=frontera_runner.__version__),
            "el runner viaja como su propio activo de Release: el indice no sirve esta version")
        self.assertIn("--with", piezas)
        self.assertEqual(piezas[piezas.index("--with") + 1], instrumento.rueda,
                         "la rueda tiene que ir sola detras de `--with`, sin comillas")
        self.assertEqual(piezas[-3:], ["frontera-runner", "sujeto", "--json"],
                         "el sujeto va al ejecutable del runner, y `--json` cierra la linea")
        self.assertIn("--with", piezas)
        self.assertEqual(piezas[piezas.index("--with") + 1], instrumento.rueda)

    def test_el_remedio_llega_al_comentario_del_pr(self):
        """El recibo JSON no basta: el revisor lee el markdown del check."""
        sellado = recibo.construir(self.sujeto, raiz=self.raiz, tiempo_limite=30)
        texto = render.markdown(sellado)
        ausentes = [r for r in sellado["ejecutores"].values()
                    if r["estado"] == runner.NO_EJECUTADO]
        self.assertEqual(texto.count("- remedio, sin clonar:"), len(ausentes))

    def test_un_instrumento_sin_rueda_no_inventa_remedio(self):
        sin_rueda = inst.Instrumento(
            nombre="sin-publicar", modulo="sin_publicar", paquete="sin_publicar",
            argumentos=(".",), rc_contrato={0: ("SIN_HALLAZGOS", "nada")},
            denominador=lambda s: {}, hallazgos=lambda s: None, identidades=lambda s: None)
        registro = runner._sin_ejecutar(sin_rueda, runner.NO_EJECUTADO, "INSTRUMENTO_AUSENTE")
        self.assertNotIn("remedio", registro)

    def test_una_decision_no_es_una_ausencia_y_no_lleva_remedio(self):
        registro = runner._sin_ejecutar(inst.INSTRUMENTOS[0], runner.NO_APLICABLE,
                                        "SIN_SUPERFICIE_TYPESCRIPT")
        self.assertNotIn("remedio", registro)


class TestElActivoResponde(unittest.TestCase):
    """Opt-in: `FRONTERA_VERIFICAR_EXTERNO=1` baja cada rueda. Sin red, no vota."""

    def test_las_cinco_piezas_del_remedio_se_descargan(self):
        if os.environ.get("FRONTERA_VERIFICAR_EXTERNO") != "1":
            self.skipTest("sin FRONTERA_VERIFICAR_EXTERNO=1: un test con HTTP cambia de veredicto "
                          "fuera del arbol y enrojece en un `env -i` sin red")
        piezas = [(i.nombre, i.rueda) for i in inst.INSTRUMENTOS]
        piezas.append(("frontera-runner", inst.URL_DEL_GENERADOR.format(
            version=frontera_runner.__version__)))
        for nombre, rueda in piezas:
            with self.subTest(instrumento=nombre):
                try:
                    with urllib.request.urlopen(rueda, timeout=60) as respuesta:
                        self.assertEqual(respuesta.status, 200)
                        self.assertGreater(int(respuesta.headers.get("Content-Length") or 0), 0)
                except urllib.error.HTTPError as error:
                    self.fail("el remedio de %s no se descarga: HTTP %d" % (nombre, error.code))


if __name__ == "__main__":
    unittest.main()
