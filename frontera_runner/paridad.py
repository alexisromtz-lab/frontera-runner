"""Dos ruedas del mismo paquete, un veredicto sobre el código y nunca sobre el contenedor.

Un `.whl` es un ZIP, así que el digesto del archivo mide el empaquetado y no el contenido. Medido
el 28-Nov-2026 sobre `frontera-runner` 0.2.8: la rueda servida por el índice y el activo del mismo
Release tenían **15 miembros idénticos byte a byte** y contenedores distintos —`3196bf4c…` contra
`ad9e7936…`—, porque el índice reempaquetó el ZIP al publicarlo. Un `sha256sum -c` sobre el archivo
exterior publica un falso rojo en cada auditoría; un equipo que desactiva la verificación por culpa
de ese ruido pierde la comprobación entera, y la sustitución de código en tránsito se queda sin
detector.

El veredicto se toma miembro a miembro: el nombre interno y el digesto de sus bytes. El contenedor
se publica —es un hecho del archivo, y es la causa del ruido— y no decide nada.

Los códigos son los de la casa: `0` mismo código, `1` diverge, `2` algo no se pudo medir, `20`
invocación mal formada. Un archivo que no es un ZIP, una entrada que no se deja leer, un nombre
repetido y una rueda sin miembros son huecos y no veredictos: sin miembros no hay resta, y el hueco
vence al hallazgo.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import sys
import zipfile

from .cli import RC_ARIDAD, RC_HALLAZGOS, RC_HUECO, RC_OK
from .recibo import canonico
from .render import recortar


def _digesto(cuerpo: bytes) -> str:
    return "sha256:" + hashlib.sha256(cuerpo).hexdigest()


def leer(ruta: str) -> dict:
    """Una rueda leída como lo que se puede restar: un digesto por miembro, y sus huecos.

    Devuelve el lado crudo. Quién nombra el hueco es `_motivo`, para que el motivo se calcule en un
    solo sitio: un veredicto escrito en dos lugares acaba diciendo dos cosas.

    Un nombre repetido se aparta aunque su contenido coincida. Dos entradas con el mismo nombre son
    dos contenidos posibles para un mismo miembro, y cuál gana depende de cómo descomprima el
    lector: la rueda entonces no determina lo que sirve, y eso es el hueco que esta herramienta
    existe para ver.
    """
    with open(ruta, "rb") as fichero:
        contenido = fichero.read()
    lado = {"contenedor": _digesto(contenido), "es_rueda": False, "entradas": 0,
            "digestos": {}, "repetidos": [], "ilegibles": []}
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as paquete:
            for entrada in paquete.infolist():
                if entrada.is_dir():
                    continue
                lado["entradas"] += 1
                nombre = entrada.filename
                try:
                    cuerpo = paquete.read(entrada)
                except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, EOFError):
                    lado["ilegibles"].append(nombre)
                    continue
                if nombre in lado["digestos"]:
                    lado["repetidos"].append(nombre)
                    continue
                lado["digestos"][nombre] = _digesto(cuerpo)
    except (zipfile.BadZipFile, OSError):
        return lado
    lado["es_rueda"] = True
    return lado


def _motivo(lado: dict) -> str | None:
    """El primer hueco del lado, en el orden en que se pierde la resta.

    Un ilegible antes que un repetido: la entrada que no se pudo leer es un miembro cuya identidad
    es desconocida, y una incógnita pesa más que una ambigüedad. Una rueda sin miembros cierra la
    lista porque no hay miembro que reste.
    """
    if not lado["es_rueda"]:
        return "NO_ES_RUEDA"
    if lado["ilegibles"]:
        return "MIEMBRO_ILEGIBLE"
    if lado["repetidos"]:
        return "MIEMBRO_REPETIDO"
    if not lado["digestos"]:
        return "SIN_MIEMBROS"
    return None


def _publicado(lado: dict) -> dict:
    return {"contenedor": lado["contenedor"], "entradas": lado["entradas"],
            "miembros": len(lado["digestos"]), "repetidos": sorted(set(lado["repetidos"])),
            "ilegibles": sorted(set(lado["ilegibles"])), "motivo": _motivo(lado)}


def veredicto(paridad: dict) -> tuple:
    """El código y su motivo: el hueco de un lado vence a cualquier diferencia entre los dos.

    Un lado sin miembro medible deja la resta sin minuendo o sin sustraendo, así que `DIVERGE` no
    se publica: la diferencia que se ve puede ser el hueco y no el código. Es la misma precedencia
    que `ceros.salida_delta`, y por la misma razón.
    """
    for lado in ("izquierda", "derecha"):
        motivo = paridad[lado]["motivo"]
        if motivo is not None:
            return RC_HUECO, f"{motivo}_EN_LA_{lado.upper()}"
    if paridad["alterados"] or paridad["solo_izquierda"] or paridad["solo_derecha"]:
        return RC_HALLAZGOS, "DIVERGE"
    return RC_OK, "MISMO_CODIGO"


def comparar(izquierda: dict, derecha: dict) -> dict:
    """Qué miembro cambió, cuál falta y cuál sobra, y el veredicto con su código.

    La resta es por nombre de miembro, nunca por posición ni por tamaño: dos ruedas del mismo árbol
    pueden llevar los mismos bytes en distinto orden dentro del ZIP, y un reempaquetado que conserva
    el contenido no es una diferencia de código.
    """
    comunes = sorted(set(izquierda["digestos"]) & set(derecha["digestos"]))
    alterados = [{"miembro": nombre,
                  "izquierda": izquierda["digestos"][nombre],
                  "derecha": derecha["digestos"][nombre]}
                 for nombre in comunes
                 if izquierda["digestos"][nombre] != derecha["digestos"][nombre]]
    paridad = {
        "izquierda": _publicado(izquierda),
        "derecha": _publicado(derecha),
        "comunes": len(comunes),
        "iguales": len(comunes) - len(alterados),
        "alterados": alterados,
        "solo_izquierda": sorted(set(izquierda["digestos"]) - set(derecha["digestos"])),
        "solo_derecha": sorted(set(derecha["digestos"]) - set(izquierda["digestos"])),
    }
    paridad["rc"], paridad["veredicto"] = veredicto(paridad)
    return paridad


def texto(paridad: dict) -> str:
    """La lectura humana del mismo objeto que consume `--json`.

    Publica los dos contenedores a la vista para que el ruido tenga nombre, y sólo lista lo que
    difiere: una tabla con quince miembros iguales esconde los dos que importan.
    """
    lineas = [
        f"# Paridad de dos ruedas · `{paridad['veredicto']}` · RC `{paridad['rc']}`",
        "",
        "El veredicto se toma miembro a miembro. El contenedor se publica y no decide: un índice "
        "que reempaqueta el ZIP mueve el digesto del archivo sin mover un byte del código.",
        "",
        "| lado | entradas | miembros | contenedor | motivo |",
        "|---|---|---|---|---|",
    ]
    for lado in ("izquierda", "derecha"):
        fila = paridad[lado]
        lineas.append(f"| `{lado}` | {fila['entradas']} | {fila['miembros']} | "
                      f"`{fila['contenedor']}` | {fila['motivo'] or '—'} |")
    lineas += ["",
               f"comunes `{paridad['comunes']}` · iguales `{paridad['iguales']}` · alterados "
               f"`{len(paridad['alterados'])}` · solo izquierda "
               f"`{len(paridad['solo_izquierda'])}` · solo derecha "
               f"`{len(paridad['solo_derecha'])}`"]
    if paridad["alterados"]:
        lineas += ["", "| miembro | izquierda | derecha |", "|---|---|---|"]
        lineas += [f"| `{fila['miembro']}` | `{fila['izquierda']}` | `{fila['derecha']}` |"
                   for fila in paridad["alterados"]]
    for clave, titulo in (("solo_izquierda", "Sólo en la izquierda"),
                          ("solo_derecha", "Sólo en la derecha")):
        if paridad[clave]:
            lineas += ["", f"**{titulo}**: " + ", ".join(f"`{n}`" for n in paridad[clave])]
    for lado in ("izquierda", "derecha"):
        fila = paridad[lado]
        if fila["motivo"] is not None:
            detalle = fila["repetidos"] or fila["ilegibles"]
            lineas += ["", f"**`{fila['motivo']}` en `{lado}`**"
                       + (": " + ", ".join(f"`{n}`" for n in detalle) if detalle else "")]
    return recortar("\n".join(lineas) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="frontera-runner paridad",
        description="Dos ruedas del mismo paquete: el código es igual miembro a miembro, aunque "
                    "el índice haya reempaquetado el ZIP.")
    parser.add_argument("izquierda", nargs="?", default=None, help="rueda servida por el índice")
    parser.add_argument("derecha", nargs="?", default=None, help="rueda adjunta al Release")
    parser.add_argument("--json", action="store_true", help="publicar la paridad canónica")
    args = parser.parse_args(argv)

    # La aridad se contesta con 20 y no con el 2 de argparse: `2` ya significa «no medido».
    if args.izquierda is None or args.derecha is None:
        print("frontera-runner paridad: error: hacen falta dos ruedas", file=sys.stderr)
        return RC_ARIDAD

    for ruta in (args.izquierda, args.derecha):
        if not os.path.isfile(ruta):
            print(f"frontera-runner paridad: error: '{ruta}' no es un archivo", file=sys.stderr)
            return RC_ARIDAD
    paridad = comparar(leer(args.izquierda), leer(args.derecha))
    sys.stdout.write(canonico(paridad) if args.json else texto(paridad))
    return paridad["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
