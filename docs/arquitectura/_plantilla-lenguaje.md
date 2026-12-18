# Plantilla: perfil de arquitectura para otro lenguaje

Pasos para llevar la [arquitectura de los servicios](README.md) a un lenguaje nuevo (TypeScript, Python, Java, Go…).

1. **Perfil** `arquitectura/perfiles/<lenguaje>-vertical-hexagonal.yml`, copiando el de .NET y ajustando:
   - `carpetas_raiz` y `slices.contenedor` (por ejemplo `src/features` en un proyecto Angular).
   - `capas_obligatorias` (mismos nombres: `Domain`, `Application`, `Infrastructure`, `Presentation`, o su forma en minúsculas si el lenguaje lo pide).
   - `archivo_modulo` (por ejemplo `{slice}.module.ts` o `__init__.py`).
   - `nombres_de_archivo` con las convenciones del lenguaje.
2. **Herramienta de dependencias** del lenguaje, con las mismas seis reglas:

   | Lenguaje           | Herramienta sugerida                          |
   | ------------------ | --------------------------------------------- |
   | TypeScript/Angular | dependency-cruiser o eslint-plugin-boundaries |
   | Python             | import-linter                                 |
   | Java               | ArchUnit                                      |
   | Go                 | go-arch-lint                                  |

3. **Workflow:** añade al job `dependencias` de [`arquitectura.yml`](../../.github/workflows/arquitectura.yml) los pasos del lenguaje, condicionados al prefijo del perfil (como `startsWith(perfil, 'dotnet-')`).
4. **Guía** `docs/arquitectura/<lenguaje>.md` con la estructura, ejemplos de reglas y cómo convive con código heredado.
5. Prueba el perfil con un repo real en modo `informativo` antes de hacerlo obligatorio.
