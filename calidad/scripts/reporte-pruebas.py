#!/usr/bin/env python3
"""Resultados de pruebas .NET (TRX) → JUnit XML, resumen Markdown y anotaciones de GitHub.

Uso: reporte-pruebas.py --resultados <carpeta con *.trx> --junit <carpeta de salida> [--resumen <archivo.md>]

- Un JUnit XML por cada TRX (lo leen Sonar, Jenkins, GitLab y la mayoría de herramientas).
- Resumen en Markdown: totales por proyecto de pruebas y la lista de las que fallaron.
- Una anotación ::error por prueba fallida (se ve en el PR, en la pestaña Checks).
- Sale con código 1 si alguna prueba falló o no hay resultados.
Solo usa la biblioteca estándar.
"""
import argparse
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"t": "http://microsoft.com/schemas/VisualStudio/TeamTest/2010"}


def segundos(duracion: str | None) -> float:
    """'00:00:01.2345678' → 1.2345678."""
    if not duracion:
        return 0.0
    horas, minutos, seg = duracion.split(":")
    return int(horas) * 3600 + int(minutos) * 60 + float(seg)


def escapar_anotacion(texto: str) -> str:
    """Mensaje de un comando de workflow (::error ...::mensaje)."""
    return texto.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def escapar_propiedad(texto: str) -> str:
    """Propiedad de un comando de workflow (title=...): además, ',' y ':' son separadores."""
    return escapar_anotacion(texto).replace(":", "%3A").replace(",", "%2C")


def leer_trx(ruta: Path) -> dict:
    raiz = ET.parse(ruta).getroot()
    clases = {}
    for definicion in raiz.iterfind("t:TestDefinitions/t:UnitTest", NS):
        metodo = definicion.find("t:TestMethod", NS)
        clases[definicion.get("id")] = metodo.get("className", "") if metodo is not None else ""

    nombre = ruta.stem
    origen = raiz.find("t:TestDefinitions/t:UnitTest", NS)
    if origen is not None and origen.get("storage"):
        nombre = Path(origen.get("storage")).stem

    casos = []
    for resultado in raiz.iterfind("t:Results/t:UnitTestResult", NS):
        mensaje = resultado.findtext("t:Output/t:ErrorInfo/t:Message", default="", namespaces=NS)
        traza = resultado.findtext("t:Output/t:ErrorInfo/t:StackTrace", default="", namespaces=NS)
        casos.append({
            "nombre": resultado.get("testName", ""),
            "clase": clases.get(resultado.get("testId"), ""),
            "estado": resultado.get("outcome", ""),
            "tiempo": segundos(resultado.get("duration")),
            "mensaje": mensaje.strip(),
            "traza": traza.strip(),
        })
    return {"proyecto": nombre, "casos": casos}


def escribir_junit(reporte: dict, destino: Path) -> None:
    casos = reporte["casos"]
    suite = ET.Element("testsuite", {
        "name": reporte["proyecto"],
        "tests": str(len(casos)),
        "failures": str(sum(c["estado"] == "Failed" for c in casos)),
        "skipped": str(sum(c["estado"] not in ("Passed", "Failed") for c in casos)),
        "time": f"{sum(c['tiempo'] for c in casos):.3f}",
    })
    for caso in casos:
        elemento = ET.SubElement(suite, "testcase", {
            "classname": caso["clase"], "name": caso["nombre"], "time": f"{caso['tiempo']:.3f}"})
        if caso["estado"] == "Failed":
            fallo = ET.SubElement(elemento, "failure", {"message": caso["mensaje"][:500]})
            fallo.text = f"{caso['mensaje']}\n{caso['traza']}"
        elif caso["estado"] != "Passed":
            ET.SubElement(elemento, "skipped")
    raiz = ET.Element("testsuites")
    raiz.append(suite)
    ET.ElementTree(raiz).write(destino, encoding="utf-8", xml_declaration=True)


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--resultados", required=True, type=Path)
    argumentos.add_argument("--junit", required=True, type=Path)
    argumentos.add_argument("--resumen", type=Path, default=os.environ.get("GITHUB_STEP_SUMMARY"))
    opciones = argumentos.parse_args()

    archivos = sorted(opciones.resultados.rglob("*.trx"))
    if not archivos:
        print("::error title=Pruebas::No se encontraron resultados TRX: ¿se ejecutó dotnet test con --logger trx?")
        return 1

    opciones.junit.mkdir(parents=True, exist_ok=True)
    reportes = [leer_trx(archivo) for archivo in archivos]

    filas, fallidas = [], []
    for indice, reporte in enumerate(reportes):
        escribir_junit(reporte, opciones.junit / f"{indice:02d}-{reporte['proyecto']}.xml")
        casos = reporte["casos"]
        ok = sum(c["estado"] == "Passed" for c in casos)
        ko = [c for c in casos if c["estado"] == "Failed"]
        otras = len(casos) - ok - len(ko)
        tiempo = sum(c["tiempo"] for c in casos)
        filas.append(f"| {'❌' if ko else '✅'} {reporte['proyecto']} | {len(casos)} | {ok} | {len(ko)} | {otras} | {tiempo:.1f} s |")
        for caso in ko:
            fallidas.append((reporte["proyecto"], caso))
            titulo = escapar_propiedad(f"Prueba fallida: {caso['nombre']}"[:200])
            print(f"::error title={titulo}::{escapar_anotacion(caso['mensaje'][:1500] or 'Sin mensaje')}")

    total = sum(len(r["casos"]) for r in reportes)
    resumen = [
        "## Pruebas",
        "",
        f"**{total - len(fallidas)} de {total} correctas**" + (f" · **{len(fallidas)} {'fallida' if len(fallidas) == 1 else 'fallidas'}**" if fallidas else ""),
        "",
        "| Proyecto | Total | Correctas | Fallidas | Omitidas | Tiempo |",
        "| --- | --- | --- | --- | --- | --- |",
        *filas,
    ]
    if fallidas:
        resumen += ["", "### Fallidas", ""]
        for proyecto, caso in fallidas:
            primera_linea = (caso["mensaje"].splitlines() or ["Sin mensaje"])[0][:300]
            resumen.append(f"- `{proyecto}` · **{caso['nombre']}**: {primera_linea}")

    texto = "\n".join(resumen) + "\n"
    if opciones.resumen:
        with open(opciones.resumen, "a", encoding="utf-8") as salida:
            salida.write(texto)
    else:
        print(texto)
    return 1 if fallidas else 0


if __name__ == "__main__":
    sys.exit(main())
