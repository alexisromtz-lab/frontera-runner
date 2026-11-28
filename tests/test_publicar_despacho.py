"""El acto de publicar lee el tag que publica, no el ref desde el que se dispara.

Medido el 28-Nov-2026: la corrida 46187315002 se disparo a mano desde `main` para subir
`v0.2.8` al indice despues de anadir el despacho manual. El `checkout` si tomo el tag, pero la
compuerta que compara tag con manifiesto seguia leyendo `GITHUB_REF_NAME` —que bajo
`workflow_dispatch` vale `main`— y la corrida paro con `tag=main pyproject=0.2.8 init=0.2.8`:
cerro bien y por el motivo equivocado. Ninguna prueba leia este flujo, asi que el defecto paso
la suite entera. Estas pruebas leen el flujo como texto, sin dependencias nuevas.
"""

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FLUJO = RAIZ / ".github" / "workflows" / "publicar.yml"

CLAVE_DE_TRABAJO = re.compile(r"^  (?P<nombre>[a-z_]+):\s*$")


def bloque_del_trabajo(nombre, texto=None):
    """Las lineas del trabajo `nombre`, hasta la siguiente clave de dos espacios."""
    texto = texto if texto is not None else FLUJO.read_text(encoding="utf-8")
    salida = []
    for linea in texto.splitlines(keepends=True):
        if not salida:
            if linea.rstrip("\n") == "  %s:" % nombre:
                salida.append(linea)
            continue
        if CLAVE_DE_TRABAJO.match(linea) or (linea.strip() and not linea.startswith(" ")):
            break
        salida.append(linea)
    if not salida:
        raise AssertionError("el flujo no declara el trabajo `%s`" % nombre)
    # La prosa no se ejecuta: un comentario puede nombrar `GITHUB_REF_NAME` para explicar el
    # defecto, y aun asi ningun paso lo lee.
    return "".join(linea for linea in salida if not linea.strip().startswith("#"))


class ElDespachoNombraElTagTest(unittest.TestCase):
    def test_el_despacho_exige_el_tag(self):
        texto = FLUJO.read_text(encoding="utf-8")
        despacho = re.search(
            r"^  workflow_dispatch:\n(?P<cuerpo>(?:    .*\n)+)", texto, re.MULTILINE
        )
        self.assertIsNotNone(despacho, "el flujo no se puede disparar a mano")
        self.assertIn("tag:", despacho.group("cuerpo"))
        self.assertIn(
            "required: true",
            despacho.group("cuerpo"),
            "el despacho puede correr sin nombrar tag y cae al ref de la corrida",
        )

    def test_el_tag_vive_en_un_solo_sitio(self):
        bloque = bloque_del_trabajo("publicar")
        self.assertIn(
            "TAG_NOMBRADO: ${{ inputs.tag || github.ref_name }}",
            bloque,
            "el trabajo `publicar` no deriva el tag que publica de `inputs.tag`",
        )

    def test_ningun_paso_deriva_el_tag_del_ref_de_la_corrida(self):
        bloque = bloque_del_trabajo("publicar")
        self.assertNotIn(
            "GITHUB_REF_NAME",
            bloque,
            "un paso de `publicar` lee `GITHUB_REF_NAME`, que bajo `workflow_dispatch` "
            "vale el nombre de la rama y no el tag despachado",
        )

    def test_el_checkout_obedece_el_tag_del_despacho(self):
        bloque = bloque_del_trabajo("publicar")
        self.assertIn(
            "ref: ${{ inputs.tag || github.ref }}",
            bloque,
            "el `checkout` de `publicar` no toma el tag que nombra el despacho",
        )


if __name__ == "__main__":
    unittest.main()
