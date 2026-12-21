# Publicar imagen

Workflow reutilizable [`publicar-imagen.yml`](../.github/workflows/publicar-imagen.yml): construye una imagen de contenedor, la analiza con Trivy y publica en GHCR **exactamente la imagen analizada** (mismo digest). Funciona en un runner propio sin Docker y en los runners de GitHub.

```
checkout ──► buildctl --no-cache ──► imagen OCI (directorio)
                                        │
                                        ├─► Trivy (bloquea si hay vulnerabilidades de la severidad indicada)
                                        │
                                        └─► crane push por etiqueta ──► ghcr.io
                                               └─ comprueba que el digest publicado = el analizado
```

| Dónde corre              | Cómo construye                                                                 |
| ------------------------ | ------------------------------------------------------------------------------ |
| Runner propio de despliegue | `buildctl` contra el BuildKit de `BUILDKIT_HOST` (sin Docker en el runner) |
| GitHub-hosted            | Levanta un BuildKit con Docker y usa el mismo `buildctl`                       |

## Uso

```yaml
jobs:
    publicar:
        uses: Integrity-Solutions-Consulting/.github/.github/workflows/publicar-imagen.yml@main
        permissions:
            contents: read
            packages: write
        with:
            runs-on: ${{ vars.RUNS_ON_DEPLOY || '"ubuntu-latest"' }}
            imagen: ghcr.io/integrity-solutions-consulting/mi-servicio
            containerfile: .docker/containerfile
            produccion: ${{ github.ref == 'refs/heads/main' }}
            etiquetas: latest
            prefijo-sha: ""
        secrets:
            build-args: |
                API_URL=${{ secrets.API_URL_PROD }}
```

| Entrada         | Por defecto            | Para qué                                                                                  |
| --------------- | ---------------------- | ----------------------------------------------------------------------------------------- |
| `imagen`        | (obligatoria)          | Imagen sin etiqueta, en minúsculas                                                        |
| `containerfile` | `.docker/containerfile` | Ruta del Containerfile                                                                   |
| `contexto`      | `.`                    | Contexto de construcción                                                                  |
| `produccion`    | `false`                | Si es `true`, publica también `etiquetas`. Si es `false`, solo la etiqueta del commit     |
| `etiquetas`     | vacía                  | Etiquetas de producción, una por línea (`latest`, `v1.2.3`)                               |
| `prefijo-sha`   | `sha-`                 | Prefijo de la etiqueta del commit, que siempre se publica                                 |
| `severidad`     | `CRITICAL`             | Severidades de Trivy que bloquean                                                         |
| `runs-on`       | `"ubuntu-latest"`      | Runner en JSON                                                                            |
| secreto `build-args` | —                 | Argumentos de construcción, uno por línea (`CLAVE=valor`)                                 |

Salida: `digest` (digest del manifiesto publicado).

## Reglas

- **Sin caché.** Cada publicación se construye desde cero (`--no-cache`), sin reutilizar nada de otras construcciones que compartan el mismo BuildKit.
- **Versiones inmutables.** Una etiqueta que empieza por `v` seguido de un número no se puede volver a publicar.
- **Pruebas sin tocar producción.** Con `produccion: false` solo se publica la etiqueta del commit; nada que use `latest` o una versión cambia. Así se prueba desde una rama.
- **Herramientas verificadas.** `buildctl` y `crane` se descargan en versiones fijas y se comprueba su sha256.

## Cómo actualizar las herramientas

1. `buildctl`: release de [moby/buildkit](https://github.com/moby/buildkit/releases), archivo `buildkit-<versión>.linux-amd64.tar.gz`; cambiar `BUILDKIT_VERSION` y `BUILDKIT_SHA256` (el digest que muestra GitHub en la release).
2. `crane`: release de [google/go-containerregistry](https://github.com/google/go-containerregistry/releases), archivo `go-containerregistry_Linux_x86_64.tar.gz`; cambiar `CRANE_VERSION` y `CRANE_SHA256` (comparar con `checksums.txt` de la release).
