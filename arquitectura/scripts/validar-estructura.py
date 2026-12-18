#!/usr/bin/env python3
"""Valida la estructura de carpetas de un repo contra un perfil de arquitectura.

Uso:
    validar-estructura.py --repo <ruta del repo> --perfiles <carpeta de perfiles> [--informativo]

Lee <repo>/.arquitectura.yml:
    perfil: dotnet-vertical-hexagonal   # nombre del archivo en la carpeta de perfiles
    raiz: src                           # carpeta del código nuevo, relativa al repo
    excepciones:                        # rutas (relativas a raiz) que aún no cumplen; solo puede reducirse
      - Features/Anticipos

Escribe los errores como anotaciones de GitHub Actions y un resumen en $GITHUB_STEP_SUMMARY.
Sale con 1 si hay errores, salvo con --informativo. Guía: docs/arquitectura/README.md
"""
import argparse
import os
import re
import sys

import yaml


def cargar(ruta):
    with open(ruta, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def subcarpetas(ruta):
    if not os.path.isdir(ruta):
        return []
    return sorted(d for d in os.listdir(ruta) if os.path.isdir(os.path.join(ruta, d)) and not d.startswith("."))


def validar(repo, perfil, config):
    raiz_rel = config.get("raiz", ".")
    raiz = os.path.normpath(os.path.join(repo, raiz_rel))
    excepciones = {os.path.normpath(e) for e in config.get("excepciones") or []}
    errores = []  # (ruta relativa al repo, mensaje)
    revisado = []

    def rel(*partes):
        return os.path.normpath(os.path.join(raiz_rel, *partes))

    def exceptuado(*partes):
        return os.path.normpath(os.path.join(*partes)) in excepciones

    if not os.path.isdir(raiz):
        return [(raiz_rel, f"No existe la carpeta raíz '{raiz_rel}' indicada en .arquitectura.yml")], revisado

    for carpeta in perfil.get("carpetas_raiz", []):
        if not os.path.isdir(os.path.join(raiz, carpeta)):
            errores.append((rel(carpeta), f"Falta la carpeta obligatoria '{carpeta}'"))

    s = perfil.get("slices") or {}
    contenedor = s.get("contenedor", "Features")
    capas = s.get("capas_obligatorias", [])
    permitidas = s.get("subcarpetas_permitidas") or {}
    nombres = {k: re.compile(v) for k, v in (s.get("nombres_de_archivo") or {}).items()}
    modulo = s.get("archivo_modulo")

    for slice_ in subcarpetas(os.path.join(raiz, contenedor)):
        if exceptuado(contenedor, slice_):
            revisado.append(f"{contenedor}/{slice_} (excepción)")
            continue
        revisado.append(f"{contenedor}/{slice_}")
        base = os.path.join(raiz, contenedor, slice_)
        for capa in capas:
            if not os.path.isdir(os.path.join(base, capa)):
                errores.append((rel(contenedor, slice_, capa), f"El slice '{slice_}' no tiene la capa '{capa}'"))
        if modulo:
            archivo = modulo.replace("{slice}", slice_)
            if not os.path.isfile(os.path.join(base, archivo)):
                errores.append((rel(contenedor, slice_, archivo), f"El slice '{slice_}' no tiene '{archivo}'"))
        for extra in subcarpetas(base):
            if extra not in capas:
                errores.append((rel(contenedor, slice_, extra), f"'{extra}' no es una capa permitida (usa {', '.join(capas)})"))
        for capa, lista in permitidas.items():
            if not lista:
                continue
            for sub in subcarpetas(os.path.join(base, capa)):
                if sub not in lista:
                    errores.append((rel(contenedor, slice_, capa, sub), f"'{capa}/{sub}' no está permitida (usa {', '.join(lista)})"))
        for carpeta_rel, patron in nombres.items():
            ruta = os.path.join(base, carpeta_rel)
            if not os.path.isdir(ruta):
                continue
            for nombre in sorted(os.listdir(ruta)):
                if nombre.endswith(".cs") and not patron.match(nombre):
                    errores.append((rel(contenedor, slice_, carpeta_rel, nombre), f"Nombre no válido en '{carpeta_rel}': '{nombre}' (patrón {patron.pattern})"))

    c = perfil.get("compartido") or {}
    if c.get("carpeta"):
        validas = c.get("capas_permitidas", [])
        for sub in subcarpetas(os.path.join(raiz, c["carpeta"])):
            if not exceptuado(c["carpeta"], sub) and sub not in validas:
                errores.append((rel(c["carpeta"], sub), f"'{c['carpeta']}/{sub}' no está permitida (usa {', '.join(validas)})"))

    return errores, revisado


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=".")
    p.add_argument("--perfiles", required=True)
    p.add_argument("--informativo", action="store_true", help="Informa sin fallar")
    a = p.parse_args()

    ruta_config = os.path.join(a.repo, ".arquitectura.yml")
    if not os.path.isfile(ruta_config):
        print("::error title=Sin .arquitectura.yml::El repo no tiene .arquitectura.yml en la raíz")
        return 1
    config = cargar(ruta_config)
    nombre = config.get("perfil", "")
    ruta_perfil = os.path.join(a.perfiles, f"{nombre}.yml")
    if not re.fullmatch(r"[a-z0-9-]+", nombre or "") or not os.path.isfile(ruta_perfil):
        print(f"::error title=Perfil desconocido::'{nombre}' no existe en {a.perfiles}")
        return 1
    perfil = cargar(ruta_perfil)

    errores, revisado = validar(a.repo, perfil, config)
    nivel = "warning" if a.informativo else "error"
    for ruta, msg in errores:
        print(f"::{nivel} file={ruta},title=Arquitectura::{msg}")

    resumen = [f"## Estructura de arquitectura: `{nombre}`", "",
               f"Raíz: `{config.get('raiz', '.')}` · Slices revisados: {len(revisado)} · Problemas: **{len(errores)}**", ""]
    if revisado:
        resumen += ["Slices: " + ", ".join(f"`{r}`" for r in revisado), ""]
    if errores:
        resumen += ["| Ruta | Problema |", "| --- | --- |"] + [f"| `{r}` | {m} |" for r, m in errores]
    else:
        resumen.append("✅ La estructura cumple el perfil.")
    texto = "\n".join(resumen) + "\n"
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto)
    return 1 if errores and not a.informativo else 0


if __name__ == "__main__":
    sys.exit(main())
