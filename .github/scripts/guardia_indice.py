"""¿El indice ya sirve esta version? Se contesta antes de subir, no despues.

Republicar no es un acto idempotente en un indice: la segunda subida de la misma version se
rechaza, y el registro queda con una corrida roja que no dice nada sobre el paquete. Y "no
respondio" tampoco es "no esta": un 500 del indice no autoriza a subir a ciegas.

Medido el 28-Nov-2026: el indice sirvio `0.2.8` a las 20:40 UTC y un despacho posterior del mismo
tag salio rojo por `YA_SERVIDA`. La condicion que el acto persigue —que el indice sirva la version
del tag— ya se cumplia, asi que el acto no tenia nada que hacer y ahora sale en verde diciendolo.
Lo que no cambia: si el indice no contesta, no se publica.

Uso:  python .github/scripts/guardia_indice.py 0.2.8
"""

import json
import sys
import urllib.error
import urllib.request

URL = "https://pypi.org/pypi/frontera-runner/json"


def decidir(version, abrir=None, url=URL):
    """(rc, mensaje). rc 0 = se puede publicar o ya estaba; rc 2 = no se publica a ciegas."""
    abrir = abrir or urllib.request.urlopen
    try:
        servida = json.loads(abrir(url, timeout=20).read())["info"]["version"]
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return 0, "el proyecto no existe en el indice: %s es la primera version" % version
        return 2, "NO_MEDIDO: el indice respondio %s: no se publica a ciegas" % exc.code
    except Exception as exc:
        return 2, "NO_MEDIDO: el indice no respondio (%s): no se publica a ciegas" % exc
    if servida == version:
        return 0, "YA_SERVIDA: el indice sirve %s: el acto ya estaba hecho, no se republica" % servida
    return 0, "el indice sirve %s y el tag nombra %s" % (servida, version)


def main(argv):
    if len(argv) != 2:
        print("uso: guardia_indice.py VERSION", file=sys.stderr)
        return 20
    rc, mensaje = decidir(argv[1])
    print(mensaje)
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
