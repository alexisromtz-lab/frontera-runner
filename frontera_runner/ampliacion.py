"""Cuánto costaría ensanchar el censo, medido sobre árboles ajenos y sin ensancharlo.

`ceros.py` decide con dos predicados —un `get` cuyo segundo argumento es un cero literal, un `or`
con un cero entre sus valores— y el README publica que las otras seis formas quedan fuera por
alcance, no por descuido. Decir "fuera por alcance" sin cuánto hay fuera es exactamente el defecto
que el censo existe para no cometer: un límite sin denominador se lee como un cero.

Este módulo **no es un instrumento del recibo**. No produce hallazgos, no entra en ninguna compuerta
y no cambia ningún RC. Cuenta apariciones de las seis formas que ninguna regla mira —más las dos que
sí mira, para que el lector vea el cociente y no sólo el numerador— sobre el mismo dominio que el
censo recorre, con las mismas podas. Es el denominador de una decisión, y la decisión sigue abierta.

Las seis formas, con el predicado exacto que se cuenta (y nada más ancho):

- `SETDEFAULT`: `d.setdefault(k, 0)`, segundo argumento un cero literal.
- `TERNARIO_CERO`: `0 if k not in d else d[k]`, cuerpo o alternativa un cero literal.
- `GUARDA_CERO`: `if k not in d: d[k] = 0`, la guarda de pertenencia y una asignación de cero.
- `DEFAULTDICT_CERO`: `defaultdict(int)` / `defaultdict(float)`; la fábrica produce el cero.
- `CONTADOR_VACIO`: `Counter()` sin argumentos; el contador ausente cuenta cero.
- `CERO_POR_NOMBRE`: `d.get(k, CERO)` con `CERO = 0` en el mismo archivo. La forma que un lector
  humano ve como `setdefault` y que un censor de texto no puede ver sin propagar la constante.

`d.get(k, False)` no se cuenta: `False` no es un número aquí, y `es_cero` lo declara. Está fuera
por contrato, no por alcance, y mezclarlas inflaría el ruido de una decisión con la de otra.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import sys
import tokenize

from .ceros import EXCLUIDOS, METADATOS, _interprete, _podado, es_cero
from .cli import RC_HUECO, RC_OK

FORMAS = ("SETDEFAULT", "TERNARIO_CERO", "GUARDA_CERO", "DEFAULTDICT_CERO", "CONTADOR_VACIO",
          "CERO_POR_NOMBRE")
VISTAS = ("GET", "OR")


def _nombre(nodo) -> str:
    if isinstance(nodo, ast.Name):
        return nodo.id
    if isinstance(nodo, ast.Attribute):
        return nodo.attr
    return ""


def _cero_literal(nodo) -> bool:
    return isinstance(nodo, ast.Constant) and es_cero(nodo.value)


def _nombres_cero(arbol) -> frozenset:
    """Nombres que el archivo ata a un cero literal, en cualquier ámbito y sin analizar el flujo.

    Es una cota superior a propósito: `CERO = 0` dentro de una función que nunca se llama sigue
    contando. Un denominador de una decisión prefiere el exceso declarado a una cota que se encoge
    por no modelar el flujo.
    """
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Assign) and _cero_literal(nodo.value):
            for objetivo in nodo.targets:
                if isinstance(objetivo, ast.Name):
                    nombres.add(objetivo.id)
        elif isinstance(nodo, ast.AnnAssign) and nodo.value is not None and _cero_literal(nodo.value):
            if isinstance(nodo.target, ast.Name):
                nombres.add(nodo.target.id)
    return frozenset(nombres)


def _guarda_con_cero(nodo) -> bool:
    prueba = nodo.test
    pertenencia = (isinstance(prueba, ast.Compare)
                   and any(isinstance(op, ast.NotIn) for op in prueba.ops))
    negacion = isinstance(prueba, ast.UnaryOp) and isinstance(prueba.op, ast.Not)
    if not (pertenencia or negacion):
        return False
    return any(isinstance(hijo, ast.Assign) and _cero_literal(hijo.value)
               for sentencia in nodo.body for hijo in ast.walk(sentencia))


def _clasificar(nodo, nombres_cero) -> str | None:
    if isinstance(nodo, ast.Call):
        atributo = _nombre(nodo.func)
        if atributo == "setdefault" and len(nodo.args) >= 2 and _cero_literal(nodo.args[1]):
            return "SETDEFAULT"
        if atributo == "defaultdict":
            fabrica = _nombre(nodo.args[0]) if nodo.args else ""
            return "DEFAULTDICT_CERO" if fabrica in ("int", "float") else None
        if atributo == "Counter" and not nodo.args:
            return "CONTADOR_VACIO"
        if (atributo == "get" and len(nodo.args) >= 2
                and isinstance(nodo.args[1], ast.Name) and nodo.args[1].id in nombres_cero):
            return "CERO_POR_NOMBRE"
        return None
    if isinstance(nodo, ast.IfExp) and (_cero_literal(nodo.body) or _cero_literal(nodo.orelse)):
        return "TERNARIO_CERO"
    if isinstance(nodo, ast.If) and _guarda_con_cero(nodo):
        return "GUARDA_CERO"
    return None


def _vistas(nodo) -> str | None:
    if (isinstance(nodo, ast.Call) and _nombre(nodo.func) == "get" and len(nodo.args) >= 2
            and _cero_literal(nodo.args[1])):
        return "GET"
    if (isinstance(nodo, ast.BoolOp) and isinstance(nodo.op, ast.Or)
            and any(_cero_literal(v) for v in nodo.values)):
        return "OR"
    return None


def medir(raiz, excluidos=EXCLUIDOS, muestras=3) -> dict:
    """Apariciones por forma sobre el dominio del censo. Sin rutas absolutas y sin sellar.

    Cada forma viaja con hasta `muestras` de sus sitios —`archivo:línea` y expresión— porque un
    recuento sin camino no se puede leer: medido el 28-Nov-2026 sobre veinte árboles ajenos, las dos
    clases más numerosas de `TERNARIO_CERO` eran `1 if <cond> else 0` —un booleano escrito como
    entero— y `0 if <cond> else None` —un centinela—, que no son este padecimiento. Un cero de
    cálculo no se publica sin su muestra.
    """
    raiz = os.path.abspath(raiz)
    archivos = 0
    podados = []
    ilegibles = []
    por_forma = {forma: 0 for forma in FORMAS}
    vistas = {forma: 0 for forma in VISTAS}
    arboles_por_forma = {forma: 0 for forma in FORMAS}
    caminos = {forma: [] for forma in FORMAS + VISTAS}
    for actual, dirs, ficheros in os.walk(raiz):
        conservados = []
        for nombre in sorted(dirs):
            if _podado(nombre, METADATOS):
                continue
            if _podado(nombre, excluidos):
                podados.append(os.path.relpath(os.path.join(actual, nombre), raiz))
            else:
                conservados.append(nombre)
        dirs[:] = conservados
        for fichero in sorted(ficheros):
            ruta = os.path.join(actual, fichero)
            relativo = os.path.relpath(ruta, raiz)
            if _podado(fichero, METADATOS):
                continue
            if _podado(fichero, excluidos):
                podados.append(relativo)
                continue
            if not fichero.endswith(".py"):
                continue
            try:
                with tokenize.open(ruta) as f:
                    arbol = ast.parse(f.read(), filename=relativo)
            except (SyntaxError, UnicodeDecodeError, LookupError):
                ilegibles.append(relativo)
                continue
            except OSError:
                ilegibles.append(relativo)
                continue
            archivos += 1
            nombres_cero = _nombres_cero(arbol)
            tocadas = set()
            for nodo in ast.walk(arbol):
                forma = _clasificar(nodo, nombres_cero)
                if forma is not None:
                    por_forma[forma] += 1
                    tocadas.add(forma)
                vista = _vistas(nodo)
                if vista is not None:
                    vistas[vista] += 1
                etiqueta = forma or vista
                if etiqueta is not None and len(caminos[etiqueta]) < muestras:
                    caminos[etiqueta].append({"archivo": relativo, "linea": nodo.lineno,
                                              "expresion": _plano(nodo)[:120]})
            for forma in tocadas:
                arboles_por_forma[forma] += 1
    return {"interprete": _interprete(), "archivos": archivos, "podados": len(podados),
            "ilegibles": len(ilegibles), "por_forma": por_forma, "vistas": vistas,
            "archivos_por_forma": arboles_por_forma, "muestras": caminos,
            "sitios_mudos": sum(por_forma.values()), "sitios_vistos": sum(vistas.values())}


def _plano(nodo) -> str:
    """La muestra en una línea: una guarda se cita por su cabeza, no por su cuerpo entero."""
    if isinstance(nodo, ast.If) and nodo.body:
        nodo = "%s → %s" % (ast.unparse(nodo.test), ast.unparse(nodo.body[0]))
    return " ".join(ast.unparse(nodo).split() if not isinstance(nodo, str) else nodo.split())


def salida(medida: dict) -> tuple:
    """`2` cuando no hubo superficie: un árbol sin archivos legibles no mide cero, no mide nada."""
    if medida["archivos"] == 0:
        return RC_HUECO, "SIN_SUPERFICIE"
    return RC_OK, "MEDIDO"


def tabla(medida: dict) -> str:
    lineas = ["# Coste de ensanchar el censo · no es un instrumento del recibo",
              "archivos `%d` · podados `%d` · ilegibles `%d` · interprete `CPython %s`"
              % (medida["archivos"], medida["podados"], medida["ilegibles"],
                 medida["interprete"]["version"]),
              "",
              "| forma | apariciones | archivos | ya la ve el censo |",
              "|---|---|---|---|"]
    for forma in FORMAS:
        lineas.append("| `%s` | %d | %d | no |"
                      % (forma, medida["por_forma"][forma], medida["archivos_por_forma"][forma]))
    for forma in VISTAS:
        lineas.append("| `%s` | %d | — | sí |" % (forma, medida["vistas"][forma]))
    lineas.append("")
    lineas.append("sitios fuera del alcance `%d` · sitios dentro `%d`"
                  % (medida["sitios_mudos"], medida["sitios_vistos"]))
    for forma in FORMAS + VISTAS:
        sitios = medida["muestras"].get(forma) or []
        if not sitios:
            continue
        lineas.append("")
        lineas.append("`%s`, los primeros %d:" % (forma, len(sitios)))
        for sitio in sitios:
            lineas.append("- `%s:%d` · `%s`" % (sitio["archivo"], sitio["linea"], sitio["expresion"]))
    return "\n".join(lineas)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="ampliacion",
        description="Cuenta las formas de cero que el censo no mira, sobre el dominio que sí recorre.")
    parser.add_argument("raiz")
    parser.add_argument("--json", action="store_true", help="publica el objeto en vez de la tabla")
    parser.add_argument("--muestras", type=int, default=3, metavar="N",
                        help="sitios que cada forma publica como camino (0 ninguno)")
    args = parser.parse_args(argv)
    medida = medir(args.raiz, muestras=args.muestras)
    print(json.dumps(medida, ensure_ascii=False, indent=2, sort_keys=True) if args.json
          else tabla(medida))
    rc, motivo = salida(medida)
    print("# %s · RC `%d`" % (motivo, rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
