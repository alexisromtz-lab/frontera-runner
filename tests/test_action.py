"""El `action.yml` de la raíz, leído por un test y no por la confianza.

Una superficie publicada sin lector envejece en silencio: es el mismo defecto que se cerró en el
manifiesto del release, un nivel más arriba. Aquí se lee cinco veces.

1. Es una acción compuesta y cada paso declara su `shell`: sin él, un runner no sabe con qué
   ejecutar el script y el error aparece en el sitio equivocado.
2. Todo `input` es una bandera que el binario acepta de verdad. Un input que nada implementa es una
   promesa que el llamador puede escribir y nadie cumple.
3. Toda variable `${IN_*}` que usa el script está declarada en `env:` — una variable vacía por no
   estar declarada es un censo silencioso, no un error.
4. El paso falla con el código del binario. La vía peligrosa es el falso verde: un `|| true`, un
   `exit 0` o un `continue-on-error` que convierten la compuerta en adorno.
5. La salida del paso es **byte a byte** la del binario sobre el mismo árbol. Un paso que recompone
   el censo por su cuenta publicaría un objeto que el ejecutable nunca produjo.
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ACCION = RAIZ / "action.yml"
CEROS = RAIZ / "frontera_runner" / "ceros.py"
REUTILIZABLE = RAIZ / ".github" / "workflows" / "reusable-ceros.yml"

SHELL = re.compile(r"^[ \t]+shell:[ \t]*(?P<shell>\S+)[ \t]*$", re.M)
PASO = re.compile(r"^[ \t]*-[ \t]+(?:name|id):[ \t]*(?P<nombre>.+)$", re.M)
ENTRADA = re.compile(r"^[ \t]{2}(?P<nombre>[a-z][a-z0-9_-]*):[ \t]*$", re.M)
ENTRADA_DE_FLUJO = re.compile(r"^[ \t]{6}(?P<nombre>[a-z][a-z0-9_-]*):[ \t]*$", re.M)
BANDERA = re.compile(r'add_argument\(\s*"(?P<bandera>--[a-z-]+)"')
USADA = re.compile(r"\$\{?(?P<var>IN_[A-Z_]+)")
DECLARADA = re.compile(r"^[ \t]+(?P<var>IN_[A-Z_]+):", re.M)


def leer(ruta=ACCION):
    return pathlib.Path(ruta).read_text(encoding="utf-8")


def bloque_de(texto, clave):
    """El cuerpo de un bloque literal `clave: |`, por sangría, sin un lector de YAML.

    El repositorio no tiene PyYAML a propósito —cero dependencias— así que las superficies se leen
    con la misma herramienta que el resto: una expresión regular sobre el texto exacto.
    """
    lineas = texto.splitlines()
    for indice, linea in enumerate(lineas):
        if linea.strip() == clave + ": |":
            sangria = len(linea) - len(linea.lstrip())
            cuerpo = []
            for siguiente in lineas[indice + 1:]:
                if siguiente.strip() and len(siguiente) - len(siguiente.lstrip()) <= sangria:
                    break
                cuerpo.append(siguiente)
            return "\n".join(cuerpo)
    raise AssertionError("no hay bloque `%s: |` en action.yml" % clave)


def entradas(texto):
    """Los nombres bajo `inputs:` — el bloque termina en `outputs:` o en `runs:`."""
    dentro = texto.split("\ninputs:\n", 1)
    if len(dentro) != 2:
        raise AssertionError("action.yml no declara `inputs:`")
    cuerpo = re.split(r"^outputs:|^runs:", dentro[1], maxsplit=1, flags=re.M)[0]
    return [hallado.group("nombre") for hallado in ENTRADA.finditer("".join(
        linea + "\n" for linea in cuerpo.splitlines()))]


def banderas_del_binario():
    return {hallado.group("bandera") for hallado in BANDERA.finditer(leer(CEROS))}


class FormaDeLaAccion(unittest.TestCase):
    def test_00_es_compuesta_y_cada_paso_declara_shell(self):
        texto = leer()
        self.assertIn("using: composite", texto, "la raíz publica un paso, así que es compuesta")
        pasos = PASO.findall(texto)
        self.assertTrue(pasos, "una acción compuesta sin pasos no hace nada")
        self.assertEqual(
            len(SHELL.findall(texto)), len(pasos),
            "hay %d pasos y %d `shell:`, uno por paso"
            % (len(pasos), len(SHELL.findall(texto))),
        )

    def test_01_cada_input_es_una_bandera_que_el_binario_acepta(self):
        banderas = banderas_del_binario()
        self.assertTrue(banderas, "no se leyó ni una bandera de ceros.py")
        for nombre in entradas(leer()):
            if nombre == "raiz":
                # `raiz` es posicional en el parser: no tiene bandera que citar.
                self.assertIn('parser.add_argument("raiz"', leer(CEROS))
                continue
            self.assertIn(
                "--" + nombre, banderas,
                "el input `%s` se anuncia y ceros.py no tiene `--%s`" % (nombre, nombre),
            )

    def test_02_toda_variable_del_script_esta_declarada(self):
        texto = leer()
        declaradas = set(DECLARADA.findall(texto))
        usadas = set(USADA.findall(bloque_de(texto, "run")))
        huerfanas = usadas - declaradas
        self.assertEqual(
            huerfanas, set(),
            "el script usa %s y `env:` no las declara: llegarían vacías" % sorted(huerfanas),
        )

    def test_03_el_paso_falla_con_el_codigo_del_binario(self):
        script = bloque_de(leer(), "run")
        self.assertIn('exit "${rc}"', script, "el código del binario tiene que salir del paso")
        for evasion in ("|| true", "continue-on-error", "exit 0\nfi\n        exit 0"):
            self.assertNotIn(evasion, script, "`%s` convierte la compuerta en adorno" % evasion)

    def test_04_no_instala_nada_ni_resuelve_por_red(self):
        # Los comentarios del archivo *nombran* `pip install` para decir que no lo usa: se mira lo
        # que el runner ejecuta, no lo que la prosa cita.
        texto = "\n".join(
            linea for linea in leer().splitlines() if not linea.lstrip().startswith("#")
        )
        self.assertNotIn("pip install", texto, "la acción corre desde su propio árbol")
        self.assertNotIn("pip3 install", texto)
        self.assertIn("PYTHONPATH: ${{ github.action_path }}", texto)


class SalidaIdenticaAlBinario(unittest.TestCase):
    """El punto donde una acción deja de ser un anuncio y empieza a ser un instrumento."""

    ARBOL = (
        "def lee(d, k):\n"
        "    return d.get(k, 0)\n"
        "\n"
        "def total(xs):\n"
        "    contador = 0\n"
        "    for x in xs:\n"
        "        contador += x\n"
        "    return contador\n"
    )

    def _entorno(self, destino, salida):
        entorno = dict(os.environ)
        entorno["PATH"] = os.path.dirname(sys.executable) + os.pathsep + entorno.get("PATH", "")
        entorno["PYTHONPATH"] = str(RAIZ)
        entorno["RUNNER_TEMP"] = destino
        entorno["GITHUB_OUTPUT"] = salida
        entorno["IN_RAIZ"] = os.path.join(destino, "sujeto")
        entorno["IN_BASE"] = ""
        entorno["IN_EXCLUIR"] = ""
        entorno["IN_PERMITIDOS"] = ""
        entorno["IN_PERMITIR"] = ""
        return entorno

    def test_05_el_paso_publica_el_mismo_censo_que_el_binario(self):
        with tempfile.TemporaryDirectory() as destino:
            sujeto = pathlib.Path(destino) / "sujeto"
            sujeto.mkdir()
            (sujeto / "app.py").write_text(self.ARBOL, encoding="utf-8")
            salida = pathlib.Path(destino) / "salida.txt"

            paso = subprocess.run(
                ["bash", "-c", bloque_de(leer(), "run")],
                env=self._entorno(destino, str(salida)),
                capture_output=True, text=True, cwd=destino,
            )
            # El sujeto tiene un `.get(k, 0)`; sin base no hay delta, así que el binario sale 1.
            self.assertEqual(paso.returncode, 1, paso.stderr)
            censo = pathlib.Path(destino) / "ceros.json"
            self.assertTrue(censo.is_file(), "el paso no dejó el censo en RUNNER_TEMP")

            directo = subprocess.run(
                [sys.executable, "-m", "frontera_runner.ceros", "--json", str(sujeto)],
                env=self._entorno(destino, str(salida)), capture_output=True, text=True,
            )
            self.assertEqual(directo.returncode, 1, directo.stderr)
            self.assertEqual(directo.stdout, censo.read_text(encoding="utf-8"))

            publicado = salida.read_text(encoding="utf-8")
            self.assertIn("rc=1", publicado)
            self.assertIn("censo=%s" % censo, publicado)


class LasDosSuperficies(unittest.TestCase):
    """El paso y el flujo reutilizable ofrecen los mismos nombres, o el corpus tiene dos idiomas."""

    def test_06_todo_input_del_flujo_existe_en_el_paso(self):
        flujo = leer(REUTILIZABLE)
        del_flujo = flujo.split("workflow_call:", 1)[1].split("jobs:", 1)[0]
        # Bajo `workflow_call:` los inputs viven a seis espacios: dos más que sus `description:`.
        nombres = {hallado.group("nombre") for hallado in ENTRADA_DE_FLUJO.finditer(del_flujo)}
        del_paso = set(entradas(leer()))
        # `version` y `python` son del acto de instalar, que este paso no hace: no instala nada.
        # La contención va en un solo sentido a propósito: el paso admite `raiz`, que el flujo no
        # ofrece porque asume la raíz del workspace. Un nombre que el flujo ofrece y el paso no
        # existe es el defecto que este test cobra: dos superficies con dos idiomas.
        propios_de_instalar = {"version", "python"}
        self.assertEqual(
            (nombres - propios_de_instalar) - del_paso, set(),
            "el flujo ofrece %s y el paso sólo %s"
            % (sorted(nombres - propios_de_instalar), sorted(del_paso)),
        )


if __name__ == "__main__":
    unittest.main()
