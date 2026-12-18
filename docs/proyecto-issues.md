# Issues nuevos al tablero (workflow reutilizable)

`proyecto-issues.yml` añade cada issue nuevo de un repo al tablero (GitHub Project) de su equipo, lo deja en el estado inicial (normalmente _Por hacer_) y copia la prioridad que se eligió en el formulario al campo nativo **Priority** de la organización.

Lo usan `isc-rps-backend` y `isc-rps-frontend` con el tablero ISC-RPS ([isc-rps-backend#39](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/issues/39)). `isc-infra` tiene su propia copia (`proyecto-prioridad.yml`) con la misma lógica.

## Requisitos en el repo que lo llama

1. La GitHub App **gh-isc-proyectos** instalada en el repo (permisos: Issues de lectura y escritura; Projects de la organización de lectura y escritura).
2. Variable `PROYECTOS_APP_CLIENT_ID` con el Client ID de la App.
3. Secreto `PROYECTOS_APP_KEY` con la clave privada de la App. Se guarda con `gh secret set PROYECTOS_APP_KEY -R <org>/<repo> < clave.pem`; nunca se pega en un chat ni en un issue.
4. Las plantillas de issues de la organización (piden la prioridad bajo `### Prioridad`).

## Llamada (ejemplo de ISC-RPS)

Archivo `.github/workflows/proyecto-issues.yml` en el repo:

```yaml
name: Proyecto y prioridad

on:
  issues:
    types: [opened]
  workflow_dispatch:
    inputs:
      issue:
        description: Número de un issue existente (para probar)
        type: string
        required: true

permissions:
  contents: read

jobs:
  tablero:
    uses: Integrity-Solutions-Consulting/.github/.github/workflows/proyecto-issues.yml@main
    with:
      proyecto: PVT_kwDODJACA84BwS3I # ISC-RPS (#19)
      campo-estado: PVTSSF_lADODJACA84BwS3IzhuPv9E # Status
      estado-inicial: b41736b2 # Por hacer
      app-client-id: ${{ vars.PROYECTOS_APP_CLIENT_ID }}
      issue: ${{ inputs.issue }}
    secrets:
      app-key: ${{ secrets.PROYECTOS_APP_KEY }}
```

Los identificadores del proyecto no son secretos. Para otro tablero se obtienen con:

```bash
gh project list --owner Integrity-Solutions-Consulting --format json --jq '.projects[] | "\(.number) \(.id) \(.title)"'
gh project field-list <número> --owner Integrity-Solutions-Consulting --format json \
  --jq '.fields[] | select(.name=="Status") | {id, options}'
```

## Comportamiento

- Se ejecuta al abrir un issue. Como todo workflow disparado por `issues`, corre desde la **rama por defecto** del repo: no funciona hasta que el archivo llega a `main`.
- Si el cuerpo no trae `P1`, `P2` o `P3` bajo `### Prioridad` (por ejemplo, un issue creado con `gh issue create`), no toca Priority: hay que ponerla a mano en la barra lateral del issue.
- Para probar con un issue que ya existe: _Actions → Proyecto y prioridad → Run workflow_ con su número.
