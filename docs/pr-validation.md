# Validación de pull requests

Guía para adoptar el workflow reutilizable `pr-validation.yml` de esta organización. Comprueba las convenciones de [CONVENCIONES.md](CONVENCIONES.md) en cada PR.

## Qué valida

| Regla                         | Qué exige                                                                                                                       |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **Nombre de la rama**         | `tipo/<número-del-ticket>-descripcion-corta`, con tipo `feature`, `fix`, `infra`, `docs` o `chore`. Ejemplo: `infra/5-validar-pr`. |
| **Título del PR**             | Conventional Commits: `tipo(alcance opcional): descripción`, de hasta 72 caracteres y sin punto final.                          |
| **Ticket enlazado**           | La descripción lleva `Closes org/repo#N` (lo cierra al integrar) o `Refs org/repo#N` (solo lo avanza).                          |

Cada regla se evalúa por separado: si fallan las tres, el PR ve las tres. El resumen de la ejecución muestra una tabla con el resultado de cada una.

Las ramas de `release-please--*` y `dependabot/*` están permitidas, y no se les exige ticket porque no tienen descripción escrita por una persona.

## Adoptarlo en un repositorio

Un solo archivo, `.github/workflows/pr-checks.yml` (o el que el repo ya use), que llama al reutilizable:

```yaml
name: PR checks
on:
    pull_request:
        branches: [main]
        types: [opened, edited, synchronize, reopened]
permissions:
    contents: read
jobs:
    validar-repo:
        uses: Integrity-Solutions-Consulting/.github/.github/workflows/pr-validation.yml@main
```

El tipo `edited` es importante: permite que el check se vuelva a evaluar al corregir el título o la descripción sin hacer un push nuevo.

El check aparece en el PR como **`validar-repo / validar`**: el nombre del job que llama, una barra y el del job reutilizable.

## Qué no valida

-   **Los commits individuales.** Con _squash merge_, solo el título del PR llega a `main`. Los commits de la rama los comprueban los hooks locales.
-   **Que el número de la rama coincida con el ticket de la descripción.** Solo se exige que haya un ticket enlazado.
-   **Que el ticket exista.** Se comprueba el formato, no el contenido.

## Limitaciones

-   **No bloquea el merge** mientras la organización no tenga protección de ramas. El check avisa y deja el PR en rojo.
-   **Un PR creado con el `GITHUB_TOKEN`**, como el de release-please, no dispara este workflow. Ver [release-please.md](release-please.md).
-   **El workflow se toma de `main` de este repo.** Un cambio aquí afecta a todos los repos que lo llaman.

## Solución de problemas

-   **"Rama inválida".** Renombrar la rama: `git branch -m tipo/12-descripcion`.
-   **"Título inválido".** Editar el título del PR. Se vuelve a validar solo.
-   **"Sin ticket".** Añadir una línea `Closes org/repo#12` o `Refs org/repo#12` a la descripción.
-   **El check no aparece.** Comprobar que el workflow del repo incluya `edited` en `types` y que el PR no tenga conflictos: con un conflicto, GitHub no lanza los workflows de `pull_request`.
