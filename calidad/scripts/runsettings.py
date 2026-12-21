#!/usr/bin/env python3
"""Genera el .runsettings de cobertura (coverlet) para dotnet test.

Uso: runsettings.py --salida <archivo> [--incluir "[*]Rps.*"] [--excluir "[*]Migrations.*"]

- Formatos: Cobertura (informe HTML, GitHub, la mayoría de herramientas) y OpenCover (SonarQube para C#).
- Se excluye el código generado y lo marcado con [ExcludeFromCodeCoverage].
- Los filtros siguen la sintaxis de coverlet: [ensamblado]tipo, con comodines. Ojo: un nombre de
  ensamblado con guion (rps-backend) no casa con [rps-backend]; usa [*] para el ensamblado.
Solo usa la biblioteca estándar.
"""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--salida", required=True, type=Path)
    argumentos.add_argument("--incluir", default="")
    argumentos.add_argument("--excluir", default="")
    opciones = argumentos.parse_args()

    filtros = ""
    if opciones.incluir.strip():
        filtros += f"\n          <Include>{escape(opciones.incluir.strip())}</Include>"
    if opciones.excluir.strip():
        filtros += f"\n          <Exclude>{escape(opciones.excluir.strip())}</Exclude>"

    opciones.salida.write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<RunSettings>
  <DataCollectionRunSettings>
    <DataCollectors>
      <DataCollector friendlyName="XPlat code coverage">
        <Configuration>
          <Format>cobertura,opencover</Format>{filtros}
          <ExcludeByAttribute>GeneratedCodeAttribute,CompilerGeneratedAttribute,ExcludeFromCodeCoverageAttribute</ExcludeByAttribute>
        </Configuration>
      </DataCollector>
    </DataCollectors>
  </DataCollectionRunSettings>
</RunSettings>
""", encoding="utf-8")
    print(f"Cobertura: incluir={opciones.incluir or '(todo)'} excluir={opciones.excluir or '(nada)'} → {opciones.salida}")


if __name__ == "__main__":
    main()
