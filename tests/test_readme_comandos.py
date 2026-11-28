"""El README es lo unico que un prospecto lee antes de instalar: aqui tiene lector.

Hasta hoy no lo tenia. El 28-Nov-2026 este archivo mandaba `uvx --from frontera-runner==0.2.2` y el
indice respondia `versiones: ['0.2.0']`: el comando publicado no resolvia en ningun lado, y nada lo
noto porque ninguna prueba leia el README.

Dos capas, a proposito:

* **Offline, en cada corrida.** Toda etiqueta, todo wheel y todo ejecutable citados se cotejan
  contra `pyproject.toml`, contra `frontera_runner.__version__` y contra las etiquetas del
  repositorio. Y ninguna invocacion que resuelva por el indice se permite sin un ancla fechada
  —`<!-- INDICE: ... -->`— que declare que version se midio alli, cuando y donde.
* **Remota, opt-in.** Con `FRONTERA_VERIFICAR_EXTERNO=1` se re-verifica el ancla contra GitHub
  Releases y contra `pypi.org`. No corre por defecto: un test con HTTP en cada corrida cambia de
  veredicto fuera del arbol y enrojece en un `env -i` sin red, que es justo el entorno en el que
  este paquete se mide.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
import urllib.request
import zipfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import frontera_runner  # noqa: E402

# El ancla que convierte una promesa de indice en una medicion fechada.
ANCLA = re.compile(
    r"<!--\s*INDICE:\s*(?P<nombre>[A-Za-z0-9._-]+)\s*"
    r"·\s*publicado\s+(?P<version>\d+\.\d+\.\d+)\s*"
    r"·\s*medido\s+(?P<fecha>\d{4}-\d{2}-\d{2})\s*"
    r"·\s*(?P<url>https?://[^\s>]+)\s*-->"
)

# Una invocacion que resuelve por el indice: el nombre desnudo, sin `git+`, sin URL y sin ruta.
INDICE = re.compile(
    r"(?:pip3?\s+install|uv\s+pip\s+install|uv\s+add|uvx\s+--from)"
    r"\s+\"?(?P<requisito>frontera[-_]runner(?P<pin>==\d+\.\d+\.\d+)?)\"?"
)

ETIQUETA = re.compile(r"(?<![\w.])v(?P<version>\d+\.\d+\.\d+)(?![\w.])")

# Un nombre con guion que empieza como el paquete es un ejecutable, y los ejecutables los declara
# el manifiesto: `ceros-implicitos`, no `ceros-implicitos-lint`.
EJECUTABLE = re.compile(r"(?<![\w./-])(?P<nombre>(?:frontera|ceros)(?:-[a-z0-9]+)+)(?![\w/])")

WHEEL = re.compile(r"\S+\.whl")

# Un pin ejecutable dentro de un flujo: `uses: ...@vX.Y.Z` o el `default:` de un input. La prosa
# que nombra una release pasada (un comentario, una `description:`) no es un pin y no entra aqui:
# es la misma distincion que el lector del README ya tuvo que aprender.
PIN_DE_FLUJO = re.compile(
    r"^[ \t]*(?:uses:[ \t]*\S+@|default:[ \t]*[\"']?)(?P<ref>v\d+\.\d+\.\d+)[\"']?[ \t]*$", re.M
)

WHEELS_DE_RELEASE = re.compile(
    r"https://github\.com/alexisromtz-lab/frontera-runner/releases/download/\S+?\.whl"
)

# La base del acto, con sus tres eventos en el orden del fallback. `pull_request.base.sha` solo
# existe en `pull_request`: invocado desde `push` la expresion llega vacia y `git worktree add
# --detach /tmp/base ""` muere con un error de git que no nombra la causa.
BASE_DEL_EVENTO = re.compile(
    r"^[ \t]*BASE:[ \t]*\$\{\{[ \t]*inputs\.base[ \t]*\|\|[ \t]*"
    r"github\.event\.pull_request\.base\.sha[ \t]*\|\|[ \t]*github\.event\.before[ \t]*\}\}[ \t]*$",
    re.M,
)
GUARDA_DE_BASE = re.compile(r"sin base[^\n]*workflow_dispatch")

UNIDADES = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
DECENAS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}


def leer_readme():
    return (RAIZ / "README.md").read_text(encoding="utf-8")


def leer_manifiesto():
    datos = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    return datos["project"]


def linea_de(texto, posicion):
    return texto.count("\n", 0, posicion) + 1


def ancla_de_indice(texto):
    encontradas = list(ANCLA.finditer(texto))
    if len(encontradas) > 1:
        raise AssertionError(
            "el ancla de indice aparece %d veces en README.md: una sola, o ninguna"
            % len(encontradas)
        )
    return encontradas[0].groupdict() if encontradas else None


def violaciones_de_indice(texto):
    """Ninguna invocacion por indice sin ancla fechada, y la version citada es la del ancla."""
    ancla = ancla_de_indice(texto)
    problemas = []
    for hallado in INDICE.finditer(texto):
        linea = linea_de(texto, hallado.start())
        requisito = hallado.group("requisito")
        if ancla is None:
            problemas.append(
                "README.md:%d: `%s` resuelve por el indice y no hay ancla INDICE que diga que "
                "version se midio alli" % (linea, requisito)
            )
            continue
        if hallado.group("pin") is None:
            problemas.append(
                "README.md:%d: `%s` sin version: el indice no es un pin, y lo medido es %s"
                % (linea, requisito, ancla["version"])
            )
        elif hallado.group("pin") != "==" + ancla["version"]:
            problemas.append(
                "README.md:%d: cita `%s` y el ancla mide `%s` en el indice"
                % (linea, requisito, ancla["version"])
            )
    return problemas


def violaciones_de_version(texto, version, ejecutables):
    """Lo que el README cita es lo que el manifiesto declara, y el wheel es el nombre PEP 427."""
    # Limite conocido (medido 2026-11-28, dos veces en el mismo dia): esta regla no distingue un
    # pin de una evidencia. Una frase que nombra una release pasada (`v0.2.4` fue la que respondio
    # 404) es historia y se escribe sin el prefijo `v`; aflojar el lector para que pase el acto que
    # lo necesita es como una compuerta deja de medir.
    problemas = []
    for hallado in ETIQUETA.finditer(texto):
        if hallado.group("version") != version:
            problemas.append(
                "README.md:%d: cita la etiqueta `v%s` y el manifiesto declara `%s`"
                % (linea_de(texto, hallado.start()), hallado.group("version"), version)
            )
    for hallado in EJECUTABLE.finditer(texto):
        nombre = hallado.group("nombre")
        if nombre not in ejecutables:
            problemas.append(
                "README.md:%d: `%s` no es un ejecutable del manifiesto (%s)"
                % (linea_de(texto, hallado.start()), nombre, ", ".join(sorted(ejecutables)) or "ninguno")
            )
    esperado = "frontera_runner-%s-py3-none-any.whl" % version
    for hallado in WHEEL.finditer(texto):
        citado = hallado.group(0).rsplit("/", 1)[-1]
        if citado != esperado:
            problemas.append(
                "README.md:%d: cita `%s` y el artefacto del manifiesto se llama `%s`"
                % (linea_de(texto, hallado.start()), citado, esperado)
            )
    citados = {hallado.group("nombre") for hallado in EJECUTABLE.finditer(texto)}
    for nombre in sorted(set(ejecutables) - citados):
        problemas.append(
            "README.md: el manifiesto instala `%s` y el README no lo menciona nunca" % nombre
        )
    return problemas


def violaciones_de_version_en_workflows(version, raiz=None):
    """Un flujo que un ajeno adopta cita la version que el manifiesto declara.

    `reusable-ceros.yml` publica `version: vX.Y.Z` como default, asi que un llamador que no pasa
    `version:` instala el instrumento que el default nombre, no el que acaba de corregirse. Esa
    copia no la leia nadie: medido el 28-Nov-2026, el default decia `v0.2.5` con `v0.2.6` en el
    manifiesto, asi que la poda por archivo del PR #36 y el `interprete` del #37 no llegaban a
    ningun consumidor que no escribiera el pin a mano.
    """
    raiz = raiz if raiz is not None else RAIZ
    problemas = []
    for ruta in sorted((raiz / ".github" / "workflows").glob("*.yml")):
        texto = ruta.read_text(encoding="utf-8")
        for hallado in PIN_DE_FLUJO.finditer(texto):
            if hallado.group("ref") != "v" + version:
                problemas.append(
                    ".github/workflows/%s:%d: fija `%s` y el manifiesto declara `%s`"
                    % (ruta.name, linea_de(texto, hallado.start()), hallado.group("ref"), version)
                )
    return problemas


def violaciones_de_base_en_workflows(raiz=None):
    """El flujo reutilizable nombra la base de todos los eventos que puede recibir.

    Medido el 28-Nov-2026: la base se leia solo de `github.event.pull_request.base.sha`, asi que
    un llamador que invocara el flujo desde `push` —o a mano con `workflow_dispatch`— recibia una
    expresion vacia y un fallo de git que no nombraba la causa. El flujo no declara `permissions`
    ni usa `secrets`: lo que exige a un repositorio ajeno es el token de fabrica, y nada mas.
    """
    raiz = raiz if raiz is not None else RAIZ
    ruta = raiz / ".github" / "workflows" / "reusable-ceros.yml"
    texto = ruta.read_text(encoding="utf-8")
    problemas = []
    if BASE_DEL_EVENTO.search(texto) is None:
        problemas.append(
            ".github/workflows/reusable-ceros.yml: la base no cae a `inputs.base` y "
            "`github.event.before`, asi que en `push` y `workflow_dispatch` llega vacia"
        )
    if GUARDA_DE_BASE.search(texto) is None:
        problemas.append(
            ".github/workflows/reusable-ceros.yml: sin guarda que nombre el evento cuando la "
            "base viene vacia"
        )
    return problemas


def seccion(texto, titulo):
    inicio = re.search(r"^##\s+%s\s*$" % re.escape(titulo), texto, re.M)
    if inicio is None:
        raise AssertionError("README.md no tiene la seccion `## %s`" % titulo)
    resto = texto[inicio.end() :]
    fin = re.search(r"^##\s+", resto, re.M)
    return resto[: fin.start()] if fin else resto


def numero(crudo):
    crudo = crudo.strip().lower()
    if crudo.isdigit():
        return int(crudo)
    decena, _, unidad = crudo.partition("-")
    if unidad:
        if decena not in DECENAS or unidad not in UNIDADES or UNIDADES[unidad] > 9:
            raise ValueError("numero no reconocido: %s" % crudo)
        return DECENAS[decena] + UNIDADES[unidad]
    if crudo in DECENAS:
        return DECENAS[crudo]
    if crudo in UNIDADES:
        return UNIDADES[crudo]
    raise ValueError("numero no reconocido: %s" % crudo)


def numero_declarado_en_tests(texto):
    hallado = re.search(r"\b([a-z]+(?:-[a-z]+)?|\d+)\s+tests\b", seccion(texto, "Tests"), re.I)
    if hallado is None:
        raise AssertionError("la seccion `## Tests` de README.md no publica un conteo de pruebas")
    return numero(hallado.group(1))


def casos_descubiertos():
    return unittest.defaultTestLoader.discover(str(RAIZ / "tests")).countTestCases()


# El sujeto rojo de la sonda externa: un cero implicito en `app.py:6`, escrito entero aqui para
# que el arbol temporal no dependa de ningun archivo del repositorio.
SUJETO_ROJO = (
    "import json\n\n\ndef leer(ruta):\n"
    "    datos = json.loads(open(ruta).read())\n"
    "    return datos.get(\"saldo\", 0)\n"
)


def descargar_wheel_verificado(url, traer):
    """Baja un asset del Release y lo coteja contra el `SHA256SUMS.txt` del mismo Release."""
    nombre = url.rsplit("/", 1)[-1]
    estado, cuerpo = traer(url)
    if estado != 200:
        raise AssertionError("el asset %s responde %s" % (url, estado))
    _, sumas = traer(url.rsplit("/", 1)[0] + "/SHA256SUMS.txt")
    publicado = {}
    for renglon in sumas.decode("utf-8").splitlines():
        partes = renglon.split()
        if len(partes) == 2:
            publicado[partes[1]] = partes[0]
    if nombre not in publicado:
        raise AssertionError("SHA256SUMS.txt no cubre `%s`" % nombre)
    if hashlib.sha256(cuerpo).hexdigest() != publicado[nombre]:
        raise AssertionError("el digesto del asset no coincide con SHA256SUMS.txt")
    return nombre, cuerpo


class ElReadmeNoPrometeLoQueNoCorre(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = leer_readme()
        cls.manifiesto = leer_manifiesto()
        cls.ejecutables = set(cls.manifiesto.get("scripts", {}))

    def test_el_readme_de_hoy_pasa_las_tres_reglas(self):
        self.assertEqual(violaciones_de_indice(self.texto), [])
        self.assertEqual(
            violaciones_de_version(self.texto, self.manifiesto["version"], self.ejecutables), []
        )
        self.assertEqual(
            numero_declarado_en_tests(self.texto), casos_descubiertos()
        )

    def test_el_ancla_de_indice_es_una_medicion_fechada(self):
        ancla = ancla_de_indice(self.texto)
        if ancla is None:
            self.skipTest("NO_MEDIDO: README.md no cita el indice, no hay ancla que verificar")
        self.assertEqual(ancla["nombre"], self.manifiesto["name"])
        self.assertRegex(ancla["fecha"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("/pypi/%s/json" % self.manifiesto["name"], ancla["url"])

    def test_la_version_del_paquete_es_una_sola(self):
        self.assertEqual(
            frontera_runner.__version__,
            self.manifiesto["version"],
            "`frontera_runner/__init__.py` y `pyproject.toml` declaran versiones distintas",
        )
        self.assertEqual(
            violaciones_de_version_en_workflows(self.manifiesto["version"]),
            [],
            "un flujo que un ajeno adopta fija una etiqueta y el manifiesto declara otra",
        )
        # El verde de arriba solo vale si el lector muerde: el mismo flujo, con un pin viejo.
        desfasada = "0.0.1" if self.manifiesto["version"] != "0.0.1" else "0.0.2"
        with tempfile.TemporaryDirectory() as caja:
            flujos = pathlib.Path(caja) / ".github" / "workflows"
            flujos.mkdir(parents=True)
            (flujos / "ajeno.yml").write_text(
                "on:\n  workflow_call:\n    inputs:\n      version:\n"
                '        default: "v%s"\n        type: string\n' % desfasada,
                encoding="utf-8",
            )
            self.assertTrue(
                violaciones_de_version_en_workflows(
                    self.manifiesto["version"], pathlib.Path(caja)
                ),
                "el lector del flujo no ve un default desfasado: no mide",
            )

    def test_cada_etiqueta_citada_existe_en_el_repositorio(self):
        if not (RAIZ / ".git").exists():
            self.skipTest("NO_MEDIDO: no hay `.git` (sdist o export), la etiqueta no se resuelve")
        etiquetas = subprocess.run(
            ["git", "-C", str(RAIZ), "tag", "--list"], capture_output=True, text=True
        )
        if etiquetas.returncode != 0:
            self.skipTest("NO_MEDIDO: git no responde (%s)" % etiquetas.stderr.strip())
        if not etiquetas.stdout.strip():
            self.skipTest("NO_MEDIDO: este clon no trae etiquetas (clon superficial)")
        for version in sorted({m.group("version") for m in ETIQUETA.finditer(self.texto)}):
            resuelta = subprocess.run(
                ["git", "-C", str(RAIZ), "rev-parse", "--verify", "refs/tags/v%s^{commit}" % version],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                resuelta.returncode,
                0,
                "README.md cita la etiqueta `v%s` y el repositorio no la tiene: %s"
                % (version, resuelta.stderr.strip()),
            )

    def test_el_flujo_reutilizable_tiene_base_en_todos_sus_eventos(self):
        self.assertEqual(
            violaciones_de_base_en_workflows(),
            [],
            "el flujo que un ajeno adopta no sabe construir la base fuera de `pull_request`",
        )
        original = (RAIZ / ".github" / "workflows" / "reusable-ceros.yml").read_text(
            encoding="utf-8"
        )
        # El verde de arriba solo vale si el lector muerde: sin el fallback y sin la guarda.
        with tempfile.TemporaryDirectory() as caja:
            flujos = pathlib.Path(caja) / ".github" / "workflows"
            flujos.mkdir(parents=True)
            copia = flujos / "reusable-ceros.yml"
            for mutilado in (
                original.replace(" || github.event.before", ""),
                original.replace("sin base", "error de base", 1),
            ):
                self.assertNotEqual(mutilado, original, "la mutacion no cambio nada: no prueba")
                copia.write_text(mutilado, encoding="utf-8")
                self.assertTrue(
                    violaciones_de_base_en_workflows(pathlib.Path(caja)),
                    "el lector de la base no ve un flujo mutilado: no mide",
                )

    def test_el_lector_muerde(self):
        """Un verde que nunca se pone rojo no ha mostrado que mide: cinco mutaciones, cinco rojos."""
        version = self.manifiesto["version"]
        bueno = self.texto
        # Cada mutacion se construye por insercion o por sustitucion medida, nunca por un literal
        # del README: si el texto cambia de redaccion, la mutacion sigue aplicandose.
        desfasada = "0.0.1" if version != "0.0.1" else "0.0.2"
        celda = "\n```bash\nuvx --from frontera-runner==%s ceros-implicitos .\n```\n" % version
        yaml_desfasado = (
            "\n```yaml\n"
            "      uses: alexisromtz-lab/frontera-runner/.github/workflows/"
            "reusable-ceros.yml@v%s\n"
            "```\n" % desfasada
        )
        wheel_mal_nombrado = (
            "\n```bash\nuvx --from https://example.invalid/frontera-runner-%s-py3-none-any.whl"
            " ceros-implicitos .\n```\n" % version
        )
        cuerpo_tests = seccion(bueno, "Tests")
        inflado = bueno.replace(
            cuerpo_tests,
            re.sub(
                r"\b([a-z]+(?:-[a-z]+)?|\d+)\s+tests\b",
                "%d tests" % (casos_descubiertos() + 1),
                cuerpo_tests,
                count=1,
                flags=re.I,
            ),
        )
        mutaciones = [
            (
                "invocacion por indice sin version",
                bueno + "\n```bash\npip install frontera-runner\n```\n",
                lambda t: violaciones_de_indice(t),
            ),
            (
                "invocacion por indice sin ancla",
                ANCLA.sub("", bueno) + celda,
                lambda t: violaciones_de_indice(t),
            ),
            (
                "etiqueta desfasada",
                bueno + yaml_desfasado,
                lambda t: violaciones_de_version(t, version, self.ejecutables),
            ),
            (
                "wheel que no es el nombre PEP 427",
                bueno + wheel_mal_nombrado,
                lambda t: violaciones_de_version(t, version, self.ejecutables),
            ),
            (
                "conteo de pruebas inflado",
                inflado,
                lambda t: [
                    "conteo"
                ]
                if numero_declarado_en_tests(t) != casos_descubiertos()
                else [],
            ),
        ]
        for nombre, mutado, lector in mutaciones:
            with self.subTest(mutacion=nombre):
                if mutado == bueno:
                    self.fail("la mutacion `%s` no cambio nada" % nombre)
                self.assertNotEqual(lector(mutado), [], "`%s` no puso rojo al lector" % nombre)


@unittest.skipUnless(
    os.environ.get("FRONTERA_VERIFICAR_EXTERNO") == "1",
    "NO_MEDIDO: sonda externa desactivada (FRONTERA_VERIFICAR_EXTERNO=1 la activa)",
)
class ElAnclaSigueSiendoVerdad(unittest.TestCase):
    """Re-verificacion del ancla: solo cuando alguien la pide, porque esto sale a la red."""

    @classmethod
    def setUpClass(cls):
        cls.texto = leer_readme()
        cls.manifiesto = leer_manifiesto()

    @staticmethod
    def traer(url):
        peticion = urllib.request.Request(
            url, headers={"User-Agent": "frontera-runner-readme-gate"}
        )
        with urllib.request.urlopen(peticion, timeout=30) as respuesta:
            return respuesta.status, respuesta.read()

    def test_el_indice_no_supero_el_ancla(self):
        ancla = ancla_de_indice(self.texto)
        self.assertIsNotNone(ancla, "README.md cita el indice sin ancla fechada")
        estado, cuerpo = self.traer(ancla["url"])
        self.assertEqual(estado, 200)
        datos = json.loads(cuerpo)
        servidas = sorted(datos.get("releases", {}))
        self.assertIn(
            ancla["version"],
            servidas,
            "el ancla dice que `%s` esta en el indice y el indice sirve %s"
            % (ancla["version"], servidas),
        )
        self.assertTrue(
            datos["releases"][ancla["version"]],
            "`%s` figura en el indice sin ningun artefacto" % ancla["version"],
        )
        techo = max(servidas, key=lambda v: tuple(int(x) for x in v.split(".")))
        self.assertEqual(
            techo,
            ancla["version"],
            "el ancla envejecio: el indice ya sirve `%s` y README.md sigue midiendo `%s`"
            % (techo, ancla["version"]),
        )

    def test_los_assets_citados_existen(self):
        urls = sorted(set(WHEELS_DE_RELEASE.findall(self.texto)))
        self.assertNotEqual(urls, [], "el README no cita ningun asset de Release")
        for url in urls:
            with self.subTest(asset=url):
                estado, cuerpo = self.traer(url)
                self.assertEqual(estado, 200)
                self.assertGreater(len(cuerpo), 0, "el asset %s responde vacio" % url)

    def test_el_artefacto_publicado_corre_y_dice_lo_mismo(self):
        """HTTP 200 no es un artefacto que corra: se baja, se coteja su digesto y se ejecuta.

        El wheel publicado es el instrumento que un tercero instala. Se descomprime en un
        directorio temporal —sin `pip`, sin red mas alla de la descarga— y se corre desde ahi
        bajo un entorno vacio, comparando su salida con la del arbol: si divergen, el Release
        y `main` no son el mismo instrumento.
        """
        urls = sorted(set(WHEELS_DE_RELEASE.findall(self.texto)))
        self.assertNotEqual(urls, [], "el README no cita ningun asset de Release")
        for url in urls:
            with self.subTest(asset=url):
                _, cuerpo = descargar_wheel_verificado(url, self.traer)
                with tempfile.TemporaryDirectory() as tmp:
                    raiz = pathlib.Path(tmp)
                    with zipfile.ZipFile(io.BytesIO(cuerpo)) as paquete:
                        paquete.extractall(raiz)
                    arbusto = raiz / "sujeto"
                    arbusto.mkdir()
                    (arbusto / "app.py").write_text(SUJETO_ROJO, encoding="utf-8")
                    ajeno = self.correr(raiz, arbusto)
                    propio = self.correr(RAIZ, arbusto)
                self.assertEqual(
                    ajeno.returncode,
                    1,
                    "el wheel publicado existe y no censa el cero del sujeto: %s"
                    % ((ajeno.stderr.strip() or ajeno.stdout.strip())[:400]),
                )
                self.assertEqual(
                    (ajeno.returncode, ajeno.stdout),
                    (propio.returncode, propio.stdout),
                    "el instrumento publicado y el del arbol no dicen lo mismo sobre el mismo sujeto",
                )

    def test_el_ejecutable_instalado_censa_lo_mismo_que_el_arbol(self):
        """El binario que invoca un tercero es el console script, no un modulo tras un `PYTHONPATH`.

        El caso anterior descomprime el wheel y lo corre por modulo; este lo instala en un entorno
        aislado —sin indice y sin prefijo en `$HOME`— y corre `bin/ceros-implicitos`, el script que
        `[project.scripts]` promete, bajo un entorno vacio. `ceros-implicitos` no tiene
        `--self-test` (RC 2 medido: la bandera vive en `frontera-runner`), asi que su prueba de vida
        es `--help` y su veredicto es el censo del mismo sujeto rojo, byte a byte el del arbol.
        """
        urls = sorted(set(WHEELS_DE_RELEASE.findall(self.texto)))
        self.assertNotEqual(urls, [], "el README no cita ningun asset de Release")
        for url in urls:
            with self.subTest(asset=url):
                nombre, cuerpo = descargar_wheel_verificado(url, self.traer)
                with tempfile.TemporaryDirectory() as tmp:
                    raiz = pathlib.Path(tmp)
                    binarios = self.instalar(raiz, nombre, cuerpo)
                    arbusto = raiz / "sujeto"
                    arbusto.mkdir()
                    (arbusto / "app.py").write_text(SUJETO_ROJO, encoding="utf-8")
                    entorno = {"PATH": "/usr/bin:/bin", "HOME": tmp, "PYTHONDONTWRITEBYTECODE": "1"}
                    censo = binarios / "ceros-implicitos"
                    ayuda = subprocess.run(
                        [str(censo), "--help"], env=entorno, capture_output=True, text=True
                    )
                    self.assertEqual(
                        ayuda.returncode,
                        0,
                        "el console script instalado no arranca bajo un entorno vacio: %s"
                        % (ayuda.stderr.strip() or ayuda.stdout.strip())[:400],
                    )
                    ajeno = subprocess.run(
                        [str(censo), str(arbusto)],
                        cwd=tmp,
                        env=entorno,
                        capture_output=True,
                        text=True,
                    )
                    sello = subprocess.run(
                        [str(binarios / "frontera-runner"), "--self-test"],
                        cwd=tmp,
                        env=entorno,
                        capture_output=True,
                        text=True,
                    )
                    propio = self.correr(RAIZ, arbusto)
                self.assertEqual(
                    ajeno.returncode,
                    1,
                    "el ejecutable instalado existe y no censa el cero del sujeto: %s"
                    % ((ajeno.stderr.strip() or ajeno.stdout.strip())[:400]),
                )
                self.assertEqual(
                    (ajeno.returncode, ajeno.stdout),
                    (propio.returncode, propio.stdout),
                    "el console script instalado y el arbol no dicen lo mismo sobre el mismo sujeto",
                )
                self.assertEqual(
                    sello.returncode,
                    0,
                    "el segundo console script no se autoprueba instalado: %s"
                    % (sello.stderr.strip() or sello.stdout.strip())[:400],
                )

    @staticmethod
    def instalar(raiz, nombre, cuerpo):
        """Instala el wheel en un entorno aislado y devuelve el `bin/` de `[project.scripts]`."""
        wheel = raiz / nombre
        wheel.write_bytes(cuerpo)
        carpeta = "Scripts" if os.name == "nt" else "bin"
        entorno = raiz / "env"
        limpio = {clave: valor for clave, valor in os.environ.items() if clave != "PYTHONPATH"}
        creado = subprocess.run(
            [sys.executable, "-m", "venv", str(entorno)],
            env=limpio,
            capture_output=True,
            text=True,
        )
        if creado.returncode != 0:
            raise AssertionError("no se pudo crear el entorno aislado: %s" % creado.stderr[-400:])
        puesto = subprocess.run(
            [
                str(entorno / carpeta / "python"),
                "-m",
                "pip",
                "install",
                "--quiet",
                "--no-index",
                "--no-deps",
                "--disable-pip-version-check",
                str(wheel),
            ],
            env=limpio,
            capture_output=True,
            text=True,
        )
        if puesto.returncode != 0:
            raise AssertionError(
                "el wheel no se instala en el entorno aislado: %s" % puesto.stderr[-400:]
            )
        return entorno / carpeta

    @staticmethod
    def correr(donde, arbusto):
        """Corre `ceros-implicitos` desde `donde` sobre `arbusto`, con el entorno reducido."""
        return subprocess.run(
            [sys.executable, "-B", "-m", "frontera_runner.ceros", str(arbusto)],
            cwd=str(donde),
            env={
                "PYTHONPATH": str(donde),
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": os.environ.get("HOME", "/tmp"),
            },
            capture_output=True,
            text=True,
        )


if __name__ == "__main__":
    unittest.main()
