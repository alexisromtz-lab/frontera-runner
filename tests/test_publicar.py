"""Las dos ruedas del mismo tag, leídas por un test y no por la confianza.

DEFECTO QUE MIDE. `publicar.yml` compila en dos trabajos —uno sube al índice y otro al Release— y
ninguno fijaba el reloj de la rueda. Medido el 30-Nov-2026 sobre `v0.2.11`, sin abrir issue:

    release   e93b0b3183e61d9ad2ae9a5bfbf64179f8422fa4a2920531dec7373d5da5157a
    índice    7ecd2c6ac8c91e3610f994e2becfb3cb5e4001719630ab2a7e0390caa7a7234f

Los dieciséis miembros del zip tienen el mismo CRC y el mismo tamaño en las dos; lo único que
cambia son las marcas de tiempo (`03:30:26` frente a `03:30:28`). Es decir: el `SHA256SUMS.txt` del
Release acredita bytes que el índice no sirve, y quien verifique el activo contra lo que `pip`
descarga obtiene un fallo honesto sobre un contenido idéntico. Un manifiesto que no vale para el
gemelo que él mismo nombra es una declaración sin lector, un nivel más abajo del que ya se cerró.

Lo que se fija: el reloj de la rueda es el del commit del tag (`git log -1 --format=%ct`), no el de
la pared. Dos compilaciones con el mismo `SOURCE_DATE_EPOCH` son byte a byte la misma rueda —
medido con dos `uv build` separados dos segundos: `f7ae163eb9a84fb904bfe6962b808c29873acf2741808084d1d6680a82bb5b55`
en las dos, contra las dos ruedas distintas de arriba cuando el reloj era el de la pared.

LO QUE NO MIDE. Que el índice y el Release compartan bytes en una versión ya publicada: `v0.2.11`
nació antes de este lector y sus dos artefactos siguen siendo gemelos de contenido, no de sha256.
La primera versión que lo cumple es `v0.2.12` — medido el 30-Nov-2026 en los tres lados públicos,
`cd93c24be02bfa714fd870245617d87af454b22df97fa5dfd5aa358114648006`, por
`.github/scripts/paridad_indice_release.py` y por el trabajo `paridad` del propio flujo. Este módulo
no mide esa igualdad: mide que el reloj de los dos trabajos sea el del tag y que el lector de la
paridad siga existiendo y mordiendo. La igualdad en vivo la mide el lector, en cada tag.
"""

from __future__ import annotations

import importlib.util
import pathlib
import re
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PUBLICAR = RAIZ / ".github" / "workflows" / "publicar.yml"
PARIDAD = RAIZ / ".github" / "workflows" / "verify-release-parity.yml"
SCRIPT_PARIDAD = RAIZ / ".github" / "scripts" / "paridad_indice_release.py"

CONSTRUYE = re.compile(r"^\s*python -m build\b", re.MULTILINE)
RELOJ = re.compile(r"SOURCE_DATE_EPOCH=\$\(git log -1 --format=%ct\)")
RELOJ_LITERAL = re.compile(r"SOURCE_DATE_EPOCH=[0-9]{6,}")
ENVIA_A_ENTORNO = re.compile(r">>\s*\"?\$GITHUB_ENV\"?")


def leer(texto=None):
    return PUBLICAR.read_text(encoding="utf-8") if texto is None else texto


def trabajos(texto):
    """Los trabajos de `jobs:`, por nombre, sin PyYAML: la sangría es el contrato."""
    cuerpo = texto.split("\njobs:\n", 1)[1]
    corte = re.split(r"^  ([A-Za-z_][\w-]*):\s*$", cuerpo, flags=re.MULTILINE)
    return {corte[i]: corte[i + 1] for i in range(1, len(corte) - 1, 2)}


def sin_reloj(texto):
    """El paso del reloj fuera: la rueda vuelve a llevar la hora de la pared."""
    return re.sub(
        r"^ *- name: el reloj de la rueda es el del tag\n(?: {8,}.*\n)*",
        "",
        texto,
        count=1,
        flags=re.MULTILINE,
    )


def sin_entorno(texto):
    """El reloj se calcula pero no llega al build: el paso siguiente no lo hereda."""
    return texto.replace(' >> "$GITHUB_ENV"', "")


def violaciones(texto):
    fallos = []
    for nombre, cuerpo in trabajos(texto).items():
        if not CONSTRUYE.search(cuerpo):
            continue
        if not RELOJ.search(cuerpo):
            fallos.append(
                f"publicar.yml: el trabajo `{nombre}` compila sin fijar el reloj del tag; "
                "dos compilaciones del mismo commit darán sha256 distintos"
            )
        elif not ENVIA_A_ENTORNO.search(cuerpo):
            fallos.append(
                f"publicar.yml: el trabajo `{nombre}` calcula el reloj pero no lo publica en "
                "$GITHUB_ENV, así que el paso de build no lo hereda"
            )
    return fallos


class ElRelojDeLaRuedaEsElDelTag(unittest.TestCase):
    def test_00_cada_trabajo_que_compila_fija_el_reloj_del_tag(self):
        self.assertEqual(violaciones(leer()), [])

    def test_01_el_reloj_no_es_una_fecha_literal(self):
        literal = RELOJ_LITERAL.search(leer())
        self.assertIsNone(
            literal,
            "publicar.yml fija SOURCE_DATE_EPOCH a un número escrito a mano: envejece en el "
            "siguiente tag y la rueda deja de ser reconstruible desde su propio commit",
        )

    def test_02_nadie_construye_fuera_de_un_trabajo_que_declara_el_reloj(self):
        texto = leer()
        compilaciones = len(CONSTRUYE.findall(texto))
        con_reloj = sum(1 for c in trabajos(texto).values() if RELOJ.search(c))
        self.assertGreater(compilaciones, 0, "publicar.yml ya no compila nada")
        self.assertEqual(
            compilaciones,
            con_reloj,
            f"{compilaciones} compilaciones frente a {con_reloj} relojes declarados",
        )

    def test_03_los_dos_destinos_siguen_siendo_independientes(self):
        cuerpo = trabajos(leer())
        self.assertIn("publicar", cuerpo)
        self.assertIn("activo", cuerpo)
        self.assertNotRegex(
            cuerpo["activo"],
            r"^\s*needs:",
            "el trabajo `activo` pasó a depender de `publicar`: si el índice rechaza la subida, "
            "el Release del tag deja de existir, que es el hueco medido el 28-Nov-2026 en v0.2.4",
        )

    def test_04_el_lector_muerde(self):
        original = leer()
        for nombre, roto in (
            ("paso del reloj fuera", sin_reloj(original)),
            ("reloj calculado y no publicado", sin_entorno(original)),
        ):
            with self.subTest(mutacion=nombre):
                self.assertNotEqual(roto, original, "la mutación no cambió nada")
                self.assertNotEqual(
                    violaciones(roto), [], f"la mutación «{nombre}» no hace fallar al lector"
                )


def violaciones_de_paridad(texto):
    """La puerta automatica: exactamente un trabajo que llama al lector, y esperando a los dos."""
    problemas = []
    llamadores = [
        nombre for nombre, bloque in trabajos(texto).items()
        if "./.github/workflows/verify-release-parity.yml" in bloque
    ]
    if len(llamadores) != 1:
        problemas.append(
            "publicar.yml llama al lector de paridad %d veces, y tiene que llamarlo una sola vez: %r"
            % (len(llamadores), llamadores)
        )
        return problemas
    bloque = trabajos(texto)[llamadores[0]]
    necesidades = re.search(r"^\s*needs:\s*\[(?P<lista>[^\]]*)\]", bloque, re.MULTILINE)
    if necesidades is None:
        problemas.append(
            "el trabajo de paridad no depende de nada: correria antes de que exista el activo que mide"
        )
    elif {nombre.strip() for nombre in necesidades.group("lista").split(",")} != {"publicar", "activo"}:
        problemas.append(
            "la paridad tiene que esperar a los dos destinos que escriben, no a uno: %r"
            % necesidades.group("lista")
        )
    return problemas


def cargar_paridad():
    especificacion = importlib.util.spec_from_file_location("paridad_indice_release", SCRIPT_PARIDAD)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


class LaParidadEntreIndiceYReleaseTieneLector(unittest.TestCase):
    """El par que `publicar.yml` produce: las dos ruedas del mismo tag, cotejadas por un tercero.

    El reloj fijado (`ElRelojDeLaRuedaEsElDelTag`) es una prediccion sobre el futuro; esto mide el
    presente. Y la puerta automatica es la de `needs:`, no la del evento: un `release: published`
    disparado por `GITHUB_TOKEN` no crea corridas, asi que un flujo que solo escuchara ese evento
    seria otra declaracion sin lector.

    El lector se ejercito en vivo antes de escribirse estas pruebas, sobre la version que nacio sin
    el: `paridad_indice_release.py v0.2.11` responde RC 1 y nombra los dos lados —
    `manifiesto=release=e93b0b31…` contra `indice=7ecd2c6a…` —, que son los digests medidos a mano
    el 30-Nov-2026. `v0.2.12` es el primer verde: medido el mismo día en los tres lados,
    `manifiesto=release=indice=cd93c24b…48006`.
    """

    # Los ordinales de este archivo son una secuencia de archivo, no de clase: dos clases que
    # empiecen en `test_00` hacen que `test-ordinal-ratchet` publique cinco colisiones `shared` y
    # el diff del propio repositorio las cuente como regresión.

    def test_05_el_flujo_tiene_las_tres_puertas(self):
        texto = PARIDAD.read_text(encoding="utf-8")
        for puerta in ("workflow_call:", "workflow_dispatch:", "release:"):
            with self.subTest(puerta=puerta):
                self.assertIn(puerta, texto, "verify-release-parity.yml no abre la puerta %s" % puerta)
        self.assertRegex(texto, r"types:\s*\[\s*published\s*\]")

    def test_06_la_puerta_automatica_es_un_needs(self):
        self.assertEqual(violaciones_de_paridad(leer()), [])

    def test_07_el_flujo_rechaza_un_tag_vacio_y_nombra_el_sujeto(self):
        texto = PARIDAD.read_text(encoding="utf-8")
        self.assertIn('paridad_indice_release.py "$TAG"', texto)
        self.assertRegex(
            texto,
            r"test -n \"\$TAG\"",
            "sin la guarda, un despacho sin tag mediria la cadena vacia y el lector no tendria sujeto",
        )

    def test_08_el_lector_muerde_sobre_las_tres_piezas(self):
        paridad = cargar_paridad()
        igual = "a" * 64
        self.assertEqual(paridad.comparar(igual, igual, igual)[0], 0)
        casos = {
            "el indice sirve otra rueda": paridad.comparar(igual, igual, "b" * 64),
            "el Release no coincide con su propio manifiesto": paridad.comparar(igual, "b" * 64, igual),
            "un lado vacio como dos globs vacios": paridad.comparar(igual, igual, ""),
            "un lado que no es un sha256": paridad.comparar(igual, igual, "a" * 63),
        }
        for nombre, (rc, mensaje) in casos.items():
            with self.subTest(caso=nombre):
                self.assertEqual(rc, 1, "«%s» no enrojece al lector: %s" % (nombre, mensaje))
                self.assertIsInstance(mensaje, str)

    def test_09_el_manifiesto_nombra_una_sola_rueda(self):
        paridad = cargar_paridad()
        nombre, digest = paridad.rueda_del_manifiesto(
            "%s  frontera_runner-9.9.9-py3-none-any.whl\n%s  frontera_runner-9.9.9.tar.gz\n"
            % ("c" * 64, "d" * 64)
        )
        self.assertEqual((nombre, digest), ("frontera_runner-9.9.9-py3-none-any.whl", "c" * 64))
        for nombre_caso, texto in {
            "dos ruedas": "%s  a-1-py3-none-any.whl\n%s  b-1-py3-none-any.whl\n" % ("c" * 64, "d" * 64),
            "ninguna": "%s  a-1.tar.gz\n" % ("c" * 64,),
            "vacio": "",
        }.items():
            with self.subTest(caso=nombre_caso):
                with self.assertRaises(ValueError):
                    paridad.rueda_del_manifiesto(texto)

    def test_10_quitar_el_needs_apaga_la_puerta_automatica(self):
        original = leer()
        for nombre, roto in (
            ("el trabajo sin needs", re.sub(r"^    needs: \[publicar, activo\]\n", "", original,
                                            count=1, flags=re.MULTILINE)),
            ("la llamada fuera", original.replace("./.github/workflows/verify-release-parity.yml", "")),
            ("esperando solo al indice", original.replace("needs: [publicar, activo]",
                                                          "needs: [publicar]")),
        ):
            with self.subTest(mutacion=nombre):
                self.assertNotEqual(roto, original, "la mutacion no cambio nada")
                self.assertNotEqual(
                    violaciones_de_paridad(roto), [], "la mutacion «%s» no hace fallar al lector" % nombre
                )


if __name__ == "__main__":
    unittest.main()
