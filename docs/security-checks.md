# Seguridad en los pull requests

Guía para adoptar el workflow reutilizable `security-checks.yml` de esta organización. Complementa la sección de validación de [CONVENCIONES.md](CONVENCIONES.md).

## Qué hace

Dos jobs independientes:

| Job             | Qué comprueba                                                                                              | Cuándo falla                                                        |
| --------------- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| **`trivy`**     | Vulnerabilidades en las dependencias y **secretos** en el código, con [Trivy](https://trivy.dev) en modo `fs`. | Si encuentra algo de la severidad indicada con corrección disponible. |
| **`sonarqube`** | Análisis estático y Quality Gate de SonarQube.                                                             | Si el Quality Gate no pasa. **Se omite con un aviso** si faltan los secretos. |

## Adoptarlo en un repositorio

Un job en el workflow de PR del repo (por ejemplo `.github/workflows/pr-checks.yml`):

```yaml
jobs:
    seguridad:
        uses: Integrity-Solutions-Consulting/.github/.github/workflows/security-checks.yml@main
        secrets: inherit
```

Los checks aparecen en el PR como **`seguridad / trivy`** y **`seguridad / sonarqube`**.

`secrets: inherit` pasa al workflow los secretos del repo y de la organización. Solo usa `SONAR_TOKEN` y `SONAR_HOST_URL`; si no existen, SonarQube se omite.

### Opciones

| Entrada     | Por defecto     | Para qué                                                      |
| ----------- | --------------- | ------------------------------------------------------------- |
| `severidad` | `CRITICAL,HIGH` | Severidades que hacen fallar a Trivy, separadas por comas.    |
| `ruta`      | `.`             | Ruta que analiza Trivy.                                       |
| `sonarqube` | `true`          | `false` = el job de SonarQube ni arranca (no consume minutos). Úsalo mientras el repo no tenga los secretos: el job que solo avisa cuesta 1 minuto facturable por PR. |
| `runs-on`   | `"ubuntu-latest"` | Runner del job `trivy`, en JSON (`["self-hosted","isc-pr"]`). Trivy solo lee archivos: puede ir a un runner propio **aislado** (sin socket de Docker ni `privileged`) y dejar de consumir minutos. |

```yaml
jobs:
    seguridad:
        uses: Integrity-Solutions-Consulting/.github/.github/workflows/security-checks.yml@main
        secrets: inherit
        with:
            severidad: CRITICAL
```

## SonarQube

Para que se ejecute de verdad hacen falta tres cosas:

1. **Un servidor de SonarQube** que alguien aloje y mantenga.
2. **Los secretos `SONAR_TOKEN` y `SONAR_HOST_URL`** en el repo o en la organización.
3. **Un archivo `sonar-project.properties`** en la raíz del repo, con al menos `sonar.projectKey` y `sonar.sources`.

Sin los secretos, el job termina en verde y deja el aviso _"SonarQube omitido"_: no analiza nada. No es una garantía de calidad hasta que esté configurado.

## Qué no cubre

-   **Imágenes de contenedor.** Trivy aquí analiza el código y las dependencias. El análisis de una imagen vive en el workflow que la publica, para analizar exactamente lo que se publica.
-   **Vulnerabilidades sin corrección.** Se ignoran (`ignore-unfixed`), para no bloquear por algo que no se puede arreglar todavía.
-   **Secretos ya subidos antes.** Trivy analiza el estado actual del código, no el historial de Git.

## Limitaciones

-   **No bloquea el merge** mientras la organización no tenga protección de ramas. El check avisa y deja el PR en rojo.
-   **Los PR de forks no reciben secretos**, así que SonarQube se omitirá en ellos.
-   **El workflow se toma de `main` de este repo.** Un cambio aquí afecta a todos los repos que lo llaman.

## Solución de problemas

-   **`seguridad / trivy` falla por un secreto.** Revocar el secreto, retirarlo del código y volver a empujar. Revocarlo es obligatorio: borrarlo del código no lo invalida.
-   **`seguridad / trivy` falla por una dependencia.** Actualizar la dependencia a la versión corregida. Si no existe corrección, Trivy no la reporta.
-   **`sonarqube` muestra el aviso pero no analiza.** Faltan `SONAR_TOKEN` o `SONAR_HOST_URL`, o el workflow que llama no usa `secrets: inherit`.
-   **El check no aparece.** Comprobar que el PR no tenga conflictos: con un conflicto, GitHub no lanza los workflows de `pull_request`.
