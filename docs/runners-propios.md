# Runners propios en los workflows reutilizables

Todos los workflows reutilizables de este repo aceptan la entrada **`runs-on`**: un JSON con el runner donde corren sus jobs. Por defecto es `"ubuntu-latest"` (runners de GitHub, que consumen los **2 000 minutos al mes** del plan Free). Con un runner propio no se consumen minutos ([isc-infra#172](https://github.com/Integrity-Solutions-Consulting/isc-infra/issues/172)).

```yaml
jobs:
  validar-repo:
    uses: Integrity-Solutions-Consulting/.github/.github/workflows/pr-validation.yml@main
    with:
      runs-on: ${{ vars.RUNS_ON_PR || '"ubuntu-latest"' }}   # sin la variable, ubuntu-latest
```

Usar una **variable de repo** (`vars.RUNS_ON_PR`) y no el valor fijo permite volver a `ubuntu-latest` borrando la variable, sin tocar el workflow.

## Qué workflow puede ir a qué runner

```
                         ¿ejecuta código de una rama?   ¿usa secretos?        runner
pr-validation            no (solo lee el PR)             no                    isc-pr
pr-team-mention          no                              token del repo        isc-pr
security-checks › trivy  lee la rama (no la ejecuta)     no                    isc-pr
arquitectura             SÍ (compila y prueba)           no                    isc-pr
calidad-dotnet › pruebas SÍ (Testcontainers)            no                    isc-pr (Podman rootless vía DOCKER_HOST)
calidad-dotnet › contenedor SÍ (construye y arranca)     no                    isc-pr (podman --remote vía CONTAINER_HOST)
release-please           no                              token de releases     isc-deploy (efímero)
proyecto-issues          no                              clave de la GitHub App isc-deploy (efímero)
vencimientos             no                              crea issues           isc-deploy (efímero)
publicar-imagen          SÍ (construye la imagen)        publica en GHCR       isc-deploy (efímero, BuildKit propio)
```

- **`isc-pr`** (runner aislado: sin socket de Docker, sin `privileged`, sin red de Dokploy, usuario no root) puede ejecutar código de PRs.
- El runner de PRs **no se reinicia entre jobs**: el código de un PR podría dejar algo instalado que lea los secretos del siguiente job. Por eso, los workflows con secretos (claves de GitHub App, tokens de release, publicación de imágenes) **no** van a `isc-pr`, sino a **`isc-deploy`**: un runner **efímero** (un job por contenedor, raíz de solo lectura, carpeta de trabajo vaciada antes de cada job) con un BuildKit propio con aislamiento de procesos. Los callers lo eligen con la variable de repo `RUNS_ON_DEPLOY`; sin ella, `ubuntu-latest`.
- En el plan Free cualquier rama puede pedir cualquier etiqueta de runner: la protección no es la etiqueta, sino que `isc-deploy` no conserva nada entre jobs. Por eso `publicar-imagen` construye sin caché.
- Los jobs que necesitan Docker usan, en el runner aislado, un **Podman rootless** del mismo compose: `DOCKER_HOST`/`CONTAINER_HOST` apuntan a su API (Testcontainers la usa tal cual; la prueba de humo instala `podman-remote` con sha256 verificado). Nada usa el socket de Docker del host. Las construcciones de imagen pueden usar BuildKit rootless (ver `build-imagen` en `isc-infra-keycloak`).

## Herramientas

Los runners propios basados en la plantilla de Dokploy traen `git`, `curl`, `tar`, `unzip`, `jq`, `python3` y Node 24, pero **no** `gh`, `bun`, `dotnet`, `docker`, `sudo` ni `python3-venv`. Por eso los reutilizables:

- instalan `gh` con la acción [`instalar-gh`](../.github/actions/instalar-gh/action.yml) (versión fijada y comprobada con sha256; en `ubuntu-latest` no hace nada);
- preparan Python con `actions/setup-python` donde necesitan `venv` (`arquitectura`);
- usan `setup-dotnet` y `setup-bun`, que instalan sin root.
