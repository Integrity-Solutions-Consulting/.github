# Arquitectura de los servicios: vertical slicing + hexagonal

Cómo se organiza el código de un servicio en la organización y cómo se comprueba en cada PR. Aplica a cualquier lenguaje; lo específico de cada uno está en su perfil ([.NET](dotnet.md)). Para un lenguaje nuevo, parte de la [plantilla](_plantilla-lenguaje.md).

## Principios

- **Vertical slicing:** el código se agrupa por funcionalidad (_slice_: `Auth`, `Holidays`, `Payroll`…; nombres de código en inglés), no por tipo técnico. Todo lo de una funcionalidad vive junto.
- **Hexagonal dentro de cada slice:** el núcleo (dominio y casos de uso) no conoce la base de datos, HTTP ni sistemas externos. Los conoce a través de **puertos** (interfaces) que implementan **adaptadores**.
- **TDD:** cada caso de uso nace con su prueba en rojo; la estructura hace que el núcleo se pruebe sin base de datos.
- **Las reglas se comprueban en el PR**, no solo se documentan.

## Capas de cada slice

| Capa             | Qué contiene                                                                              | Papel hexagonal                                 |
| ---------------- | ----------------------------------------------------------------------------------------- | ----------------------------------------------- |
| `Domain`         | Entidades, objetos de valor, errores de negocio, puertos de persistencia (`I…Repository`) | Núcleo + puertos de salida (persistencia)       |
| `Application`    | Casos de uso: `Commands`, `Queries`, `Validators`; `Ports` hacia sistemas externos        | Puertos de entrada + puertos de salida externos |
| `Infrastructure` | `Repositories` (base de datos), `Gateways` (sistemas externos)                            | Adaptadores de salida                           |
| `Presentation`   | Cómo se expone el slice: `Rest` hoy; `Soap` o `Web` si algún día hacen falta              | Adaptadores de entrada                          |

Cada slice tiene además un archivo de registro (`<Slice>Module` en .NET) que conecta puertos con adaptadores.

Fuera de los slices:

- **`Shared/`**: lo que comparten varios slices, organizado con las mismas capas (`Domain`, `Application`, `Presentation`). No es un cajón de sastre: cada pieza sigue perteneciendo a una capa.
- **`Infrastructure/`** (en la raíz): infraestructura transversal: extensiones que configuran la app, persistencia común, salud, resiliencia y observabilidad. En .NET: [aspectos transversales](dotnet-transversal.md).

## Reglas de dependencia

```
Presentation ──► Application ──► Domain ◄── Infrastructure
      └──────────────┴──────────────┴──► Shared (mismas reglas por capa)
```

1. `Domain` no depende de ninguna otra capa ni de frameworks (base de datos, HTTP).
2. `Application` depende solo de `Domain` (y de `Shared`).
3. `Infrastructure` implementa los puertos de `Domain` y `Application`; es la única capa que usa la base de datos o clientes HTTP.
4. `Presentation` depende de `Application`, nunca de `Infrastructure`.
5. Un slice no usa las capas internas de otro slice. Si necesita algo, lo pide por un caso de uso o por un puerto.
6. `Shared` no depende de ningún slice.
7. En una migración, el código nuevo no depende del heredado: si lo hiciera, el heredado nunca se podría borrar.
8. Solo `Infrastructure` usa las librerías de resiliencia; los casos de uso solo ven un error de "no disponible".

## Cómo se comprueba

Dos niveles, los dos en el workflow reutilizable [`arquitectura.yml`](../../.github/workflows/arquitectura.yml):

| Nivel                                               | Herramienta                                                                                        | Igual en todos los lenguajes |
| --------------------------------------------------- | -------------------------------------------------------------------------------------------------- | ---------------------------- |
| **Estructura**: carpetas, capas, nombres de archivo | [`validar-estructura.py`](../../arquitectura/scripts/validar-estructura.py) con el perfil del repo | Sí                           |
| **Dependencias** entre capas                        | La del lenguaje: ArchUnitNET en .NET (ver cada perfil)                                             | No                           |

Los perfiles viven en [`arquitectura/perfiles/`](../../arquitectura/perfiles/).

## Adoptarlo en un repo

1. **`.arquitectura.yml`** en la raíz del repo:

   ```yaml
   perfil: dotnet-vertical-hexagonal # archivo de arquitectura/perfiles/ (sin .yml)
   raiz: src # carpeta del código que sigue el perfil
   pruebas_arquitectura: tests/Architecture # proyecto de pruebas de dependencias (opcional)
   excepciones: # rutas (relativas a raiz) que aún no cumplen; la lista solo puede reducirse
     - Features/Anticipos
   ```

2. **Workflow** `.github/workflows/arquitectura.yml` en el repo:

   ```yaml
   name: Arquitectura
   on:
     pull_request:
       branches: [release, main]
   permissions:
     contents: read
   jobs:
     arquitectura:
       uses: Integrity-Solutions-Consulting/.github/.github/workflows/arquitectura.yml@main
       # with:
       #   informativo: true   # mientras se adopta: avisa sin bloquear
   ```

3. **Pruebas de dependencias** del lenguaje (ver el perfil).

Cada PR muestra en el resumen del job una tabla con los problemas, y los marca como anotaciones en los archivos.

### Migraciones (Strangler Fig)

En un repo que se migra, el código nuevo vive en su propia raíz (por ejemplo `src/`) y solo esa raíz sigue el perfil; el código heredado no se valida. Cómo conviven y cómo se reparte el tráfico: [migración Strangler Fig por versión](../migracion/strangler-fig.md). Si se adopta el perfil sobre código existente, los slices que aún no cumplen van en `excepciones` y se quitan de la lista a medida que se migran.

## Probar el validador en local

```bash
git clone https://github.com/Integrity-Solutions-Consulting/.github /tmp/reglas-org
python3 -m venv /tmp/venv-arq && /tmp/venv-arq/bin/pip install pyyaml
/tmp/venv-arq/bin/python /tmp/reglas-org/arquitectura/scripts/validar-estructura.py --repo . --perfiles /tmp/reglas-org/arquitectura/perfiles
```
