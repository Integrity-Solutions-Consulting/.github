# Releases con release-please

Guía para adoptar el workflow reutilizable `release-please.yml` de esta organización. Complementa las secciones de versionado y etiquetado de [CONVENCIONES.md](CONVENCIONES.md).

## Qué hace

1. Mira los commits que llegan a `main` (Conventional Commits, integrados con _squash_).
2. Abre y mantiene un **PR de release** con la nueva versión SemVer y el `CHANGELOG.md`.
3. Al integrar ese PR, crea el **tag `vX.Y.Z`** y el **GitHub Release**.
4. Lanza el workflow de publicación del repo sobre el tag, si se indica.

Nadie escribe la versión ni crea tags a mano.

## Qué sube la versión

| Commit                                  | Efecto                                                         |
| --------------------------------------- | -------------------------------------------------------------- |
| `feat`                                  | MINOR                                                          |
| `fix`, `perf`                           | PATCH                                                          |
| `!` tras el tipo o `BREAKING CHANGE`    | MAJOR (en `0.x`, MINOR con `bump-minor-pre-major`)             |
| `build` | PATCH, si el repo lo deja visible en el changelog (cambia el artefacto: Dockerfile, dependencias) |
| `ci`, `docs`, `refactor`, `test`, `chore`, `style` | No abren un release: se ocultan con `"hidden": true` en `changelog-sections` |

**Un tipo visible en el changelog abre un release.** Si un tipo está en `changelog-sections` sin `"hidden": true`, release-please lo trata como liberable y sube el PATCH. Por eso `ci` y `docs` deben ir ocultos: sin eso, cada PR de documentación o de pipelines abriría un release.

## Adoptarlo en un repositorio

Se necesitan tres archivos y un ajuste.

**1. `release-please-config.json`**

```json
{
    "$schema": "https://raw.githubusercontent.com/googleapis/release-please/main/schemas/config.json",
    "release-type": "node",
    "bump-minor-pre-major": true,
    "include-v-in-tag": true,
    "include-component-in-tag": false,
    "changelog-sections": [
        { "type": "feat", "section": "Funcionalidades" },
        { "type": "fix", "section": "Correcciones" },
        { "type": "perf", "section": "Rendimiento" },
        { "type": "revert", "section": "Reversiones" },
        { "type": "build", "section": "Construcción" },
        { "type": "ci", "section": "CI y despliegue", "hidden": true },
        { "type": "docs", "section": "Documentación", "hidden": true }
    ],
    "packages": { ".": {} }
}
```

`release-type` depende del contenido: `node`, `python`, `simple` o `terraform-module`.

`include-component-in-tag: false` es necesario en repos de un solo paquete: sin él, release-please nombra el tag `<componente>-vX.Y.Z` (por ejemplo `mi-repo-v0.1.0`) y no `vX.Y.Z`, y los workflows que se disparan con `v*.*.*` no arrancan.

**2. `.release-please-manifest.json`**: la última versión liberada. Un repo nuevo parte de `0.0.0`.

```json
{ ".": "0.0.0" }
```

**3. `.github/workflows/release.yml`**, que llama al workflow reutilizable:

```yaml
name: Release
on:
    push:
        branches: [main]
    workflow_dispatch:
permissions: {}
jobs:
    release:
        uses: Integrity-Solutions-Consulting/.github/.github/workflows/release-please.yml@main
        permissions:
            contents: write
            pull-requests: write
            actions: write
        with:
            publicar-workflow: publish-image.yml # opcional
```

**Ajuste del repo:** Settings → Actions → General → _Allow GitHub Actions to create and approve pull requests_. Sin él, release-please no puede abrir el PR de release. Lo controla la organización: si está desactivado a ese nivel, un owner debe habilitarlo.

## El primer release

Con el manifiesto en `0.0.0`, release-please propone la versión según los commits y puede dar `0.2.0` o `0.1.0`. Para que el primero sea `v0.1.0`, se agrega `"release-as": "0.1.0"` al `release-please-config.json`. **Hay que quitarlo en el siguiente PR**, una vez integrado el primer release: si se queda, todos los releases saldrían como `0.1.0`.

## Limitaciones

-   **El `GITHUB_TOKEN` no dispara otros workflows.** El tag y el PR que crea release-please no lanzan `push: tags` ni `pull_request`. Por eso el workflow reutilizable lanza el de publicación con `workflow_dispatch` sobre el tag (`publicar-workflow`). Ese workflow debe aceptar `workflow_dispatch` y funcionar cuando la referencia es un tag.
-   **El PR de release no pasa por los checks de PR.** Se crea con el `GITHUB_TOKEN`. Si se quiere, se puede usar un PAT o un token de GitHub App en lugar del `GITHUB_TOKEN` (tiene un costo: ata el release a una cuenta).
-   **El tag sale con el nombre del componente.** Si el PR de release se titula `release mi-repo 0.1.0` en lugar de `release 0.1.0`, falta `include-component-in-tag: false`.
-   **Un tag ya publicado no se reescribe.** Para corregir algo se libera una versión nueva.

## Solución de problemas

-   **No aparece el PR de release.** Revisar que haya commits `feat`, `fix`, `perf` o de un tipo visible desde el último release, y el ajuste de Actions del repo.
-   **Se abre un release por un commit de documentación o de CI.** Falta `"hidden": true` en `ci` o `docs` dentro de `changelog-sections`.
-   **El PR de release propone una versión rara.** Revisar `.release-please-manifest.json` y si queda un `release-as` olvidado.
-   **La publicación no se lanza.** Comprobar el nombre en `publicar-workflow` y el permiso `actions: write` del workflow que llama.
