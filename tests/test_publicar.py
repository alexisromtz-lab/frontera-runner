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
La primera versión que lo cumple es la que se corte desde este árbol.
"""

from __future__ import annotations

import pathlib
import re
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PUBLICAR = RAIZ / ".github" / "workflows" / "publicar.yml"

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


if __name__ == "__main__":
    unittest.main()
