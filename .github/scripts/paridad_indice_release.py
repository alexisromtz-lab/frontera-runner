"""¿El indice y el Release sirven los mismos bytes? Se mide, no se supone.

DEFECTO QUE MIDE. Hasta `v0.2.11` el `SHA256SUMS.txt` del Release acredita dos archivos y nada
comprobaba que el `.whl` del indice fuese uno de ellos: medido el 30-Nov-2026, `v0.2.11` dejo
`e93b0b31…` en el Release y `7ecd2c6a…` en el indice, mismo contenido y distinta marca de tiempo.
El reloj ya esta fijado (`publicar.yml`), pero "el reloj esta fijado" es una prediccion sobre el
futuro, no una medicion del presente: este lector es el que cierra el par.

Los tres lados que tienen que coincidir, y ninguno se deriva de otro:

    manifiesto  la linea `.whl` de SHA256SUMS.txt publicado en el Release
    release     sha256 del activo que el mismo Release sirve
    indice      sha256 de la rueda que `pip download` trae de PyPI

La rueda del indice se baja por la URL del archivo que `pypi.org/pypi/<nombre>/<version>/json`
publica, y se hashea lo que llega. No se usa `pip download` por una razon medida: el `python3` de
macOS es 3.9 y un `pip` 3.9 no ve una rueda que pide `>=3.11`, asi que el lector habria fallado sobre
el interprete del observador y no sobre el objeto — y "no la veo" no es "no coincide".

Por que no basta `shasum -c` en el Release: eso compara el activo contra su propio manifiesto, y
ambos los escribio el mismo acto. Un manifiesto que solo se coteja consigo mismo no dice nada del
gemelo que el README manda instalar primero.

Codigos: 0 los tres lados coinciden · 1 difieren o alguno no es un sha256 · 2 NO_MEDIDO (una de las
tres lecturas no ocurrio; nunca degrada a 0).

Uso:  python .github/scripts/paridad_indice_release.py v0.2.12 [--repo O/R] [--destino DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request

SHA64 = re.compile(r"^[0-9a-f]{64}$")
REPO_POR_DEFECTO = "alexisromtz-lab/frontera-runner"
NOMBRE = "frontera-runner"
URL_INDICE = "https://pypi.org/pypi/%s/%s/json"


def sha256_de(ruta):
    digest = hashlib.sha256()
    with open(ruta, "rb") as manejador:
        for bloque in iter(lambda: manejador.read(1 << 20), b""):
            digest.update(bloque)
    return digest.hexdigest()


def rueda_del_manifiesto(texto):
    """(nombre, sha256) de la unica linea `.whl` del manifiesto.

    Dos ruedas en un manifiesto es un error y no una eleccion: el lector no sabria cual de las dos
    es la que el README instala.
    """
    ruedas = []
    for linea in texto.splitlines():
        partes = linea.split()
        if len(partes) == 2 and partes[1].lstrip("*").endswith(".whl"):
            ruedas.append((partes[1].lstrip("*"), partes[0].lower()))
    if len(ruedas) != 1:
        raise ValueError("el manifiesto nombra %d ruedas, y tiene que nombrar exactamente una: %r"
                         % (len(ruedas), ruedas))
    return ruedas[0]


def comparar(manifiesto, release, indice):
    """(rc, mensaje). Puro: sin red, sin disco. Es lo unico que el test puede ejercitar sin publicar."""
    lados = (("manifiesto", manifiesto), ("release", release), ("indice", indice))
    vacios = [nombre for nombre, valor in lados if not valor or not SHA64.match(valor)]
    if vacios:
        return 1, "no es un sha256: " + ", ".join(
            "%s=%r" % (nombre, valor) for nombre, valor in lados if nombre in vacios)
    distintos = {valor for _, valor in lados}
    if len(distintos) != 1:
        return 1, "los tres lados no coinciden — " + " · ".join(
            "%s=%s" % (nombre, valor) for nombre, valor in lados)
    return 0, "sha256 unico en los tres lados: %s" % manifiesto


def traer(url, destino, intentos=5, espera=6.0, abrir=None):
    """Baja `url` a `destino`, reintentando lo acotado. Un 404 tambien se reintenta: el activo y el
    indice nacen segundos antes de que este lector los pida."""
    abrir = abrir or urllib.request.urlopen
    ultimo = "sin intentos"
    for intento in range(1, intentos + 1):
        try:
            with abrir(url, timeout=30) as respuesta:
                datos = respuesta.read()
            pathlib.Path(destino).write_bytes(datos)
            return
        except urllib.error.HTTPError as exc:
            ultimo = "HTTP %s" % exc.code
            if exc.code < 500 and exc.code != 404:
                break
        except Exception as exc:  # red, DNS, tiempo
            ultimo = "%s: %s" % (type(exc).__name__, exc)
        if intento < intentos:
            time.sleep(espera * intento)
    raise RuntimeError("%s no se pudo leer (%s) en %d intentos" % (url, ultimo, intentos))


def json_del_indice(version, nombre=NOMBRE, intentos=6, espera=8.0, abrir=None):
    """El documento que el indice publica para `version`, con reintento acotado.

    Un 404 tambien se reintenta: entre el tag y el indice pasan segundos, y "todavia no" no es "no
    esta".
    """
    abrir = abrir or urllib.request.urlopen
    url = URL_INDICE % (nombre, version)
    ultimo = "sin intentos"
    for intento in range(1, intentos + 1):
        try:
            with abrir(url, timeout=30) as respuesta:
                return json.loads(respuesta.read())
        except urllib.error.HTTPError as exc:
            ultimo = "HTTP %s" % exc.code
            if exc.code < 500 and exc.code != 404:
                break
        except Exception as exc:  # red, DNS, tiempo
            ultimo = "%s: %s" % (type(exc).__name__, exc)
        if intento < intentos:
            time.sleep(espera * intento)
    raise RuntimeError("%s no respondio (%s) en %d intentos" % (url, ultimo, intentos))


def rueda_del_indice(documento):
    """(nombre, url) de la unica rueda que el indice sirve para esa version.

    Se baja por la URL del archivo y se hashea lo que llega, no el `digests.sha256` que el mismo
    documento declara: el sujeto es el objeto servido, no la copia de su digest.
    """
    ruedas = [(f["filename"], f["url"]) for f in documento.get("urls", [])
              if f.get("filename", "").endswith(".whl")]
    if len(ruedas) != 1:
        raise ValueError("el indice sirve %d ruedas para la version, y tiene que servir una: %r"
                         % (len(ruedas), ruedas))
    return ruedas[0]


def main(argv):
    apagador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    apagador.add_argument("tag", help="etiqueta publicada, por ejemplo v0.2.12")
    apagador.add_argument("--repo", default=REPO_POR_DEFECTO)
    apagador.add_argument("--destino", default=None)
    args = apagador.parse_args(argv[1:])
    version = args.tag[1:] if args.tag.startswith("v") else args.tag
    caja = pathlib.Path(args.destino or tempfile.mkdtemp(prefix="paridad-"))
    caja.mkdir(parents=True, exist_ok=True)
    creada = args.destino is None
    base = "https://github.com/%s/releases/download/%s" % (args.repo, args.tag)
    try:
        try:
            traer(base + "/SHA256SUMS.txt", caja / "SHA256SUMS.txt")
            nombre, desde_manifiesto = rueda_del_manifiesto(
                (caja / "SHA256SUMS.txt").read_text(encoding="utf-8"))
            traer("%s/%s" % (base, nombre), caja / nombre)
            desde_release = sha256_de(caja / nombre)
            (caja / "indice").mkdir(exist_ok=True)
            nombre_indice, url_indice = rueda_del_indice(json_del_indice(version))
            traer(url_indice, caja / "indice" / nombre_indice)
            desde_indice = sha256_de(caja / "indice" / nombre_indice)
            if nombre_indice != nombre:
                print("aviso: el Release sirve `%s` y el indice `%s`" % (nombre, nombre_indice))
        except Exception as exc:
            print("NO_MEDIDO: %s" % exc)
            return 2
        rc, mensaje = comparar(desde_manifiesto, desde_release, desde_indice)
        print("%s\n  manifiesto %s\n  release    %s\n  indice     %s"
              % (mensaje, desde_manifiesto, desde_release, desde_indice))
        return rc
    finally:
        if creada:
            shutil.rmtree(caja, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
