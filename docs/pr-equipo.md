# Mención al equipo en los PR

Guía para adoptar el workflow reutilizable `pr-team-mention.yml`. Al abrir un PR comenta mencionando al **equipo** responsable, no a cada persona, para saber de un vistazo qué equipo es y que le llegue el aviso. Los equipos están descritos en [CONVENCIONES.md](CONVENCIONES.md#6-equipos-y-roles).

## Por qué una mención y no una petición de revisión

Se probó y **no funciona** pedir la revisión a un equipo (`team_reviewers`): GitHub acepta la petición pero no añade al equipo si este no tiene permiso de escritura en el repo, y sin acceso responde 422. Los equipos de rol no tienen escritura, así que se usa una mención en un comentario, que no necesita permisos extra. La mención notifica a los miembros del equipo que pueden ver el repositorio.

## Adoptarlo en un repositorio

Un archivo, `.github/workflows/pr-reviewers.yml`, que llama al reutilizable:

```yaml
name: PR reviewers
on:
    pull_request:
        types: [opened, reopened, ready_for_review]

permissions:
    pull-requests: write

jobs:
    equipo:
        uses: Integrity-Solutions-Consulting/.github/.github/workflows/pr-team-mention.yml@main
        with:
            equipo: isc-devops
            motivo: infraestructura y CI/CD
```

| Entrada  | Obligatoria | Qué es                                                                |
| -------- | ----------- | --------------------------------------------------------------------- |
| `equipo` | Sí          | Slug del equipo (`isc-devops`, `isc-qa`, `isc-developers`…), sin la organización. |
| `motivo` | No          | Texto corto que se añade entre paréntesis.                            |

## Qué equipo usar

-   Repos de infraestructura y CI/CD: `isc-devops`.
-   Repos de producto: `isc-developers`.
-   Repos de pruebas: `isc-qa`.

## Límites

-   Solo comenta en el PR; no bloquea ni asigna nada. En el plan Free no hay protección de ramas ni revisión obligatoria en repos privados.
-   No salta en PR en borrador: se avisa cuando pasan a «listo para revisión».
-   El job se llama `avisar-al-equipo`; si más adelante hay checks requeridos, no debe marcarse como requerido.
