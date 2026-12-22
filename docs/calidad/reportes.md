# Calidad en los PR: pruebas, cobertura, prueba de humo y SonarQube

Qué comprueba cada PR de un servicio, qué deja como evidencia y cómo se adopta. Para .NET existe el workflow reutilizable [`calidad-dotnet.yml`](../../.github/workflows/calidad-dotnet.yml); al final están las equivalencias para Java y JS/TS. Primer repo que lo usa: `isc-rps-backend` ([isc-rps-backend#30](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/issues/30)).

## Qué hace

```
PR ─▶ calidad-dotnet.yml
       │
       ├─ pruebas ────▶ dotnet test (unitarias, arquitectura, integración)
       │                 ├─ TRX ──▶ reporte-pruebas.py ──▶ JUnit XML · resumen · ::error por prueba fallida
       │                 └─ coverlet ──▶ Cobertura + OpenCover ──▶ ReportGenerator ──▶ resumen · HTML
       │                 artefacto "calidad-pruebas" (14 días)
       │
       ├─ contenedor ─▶ docker build ─▶ docker run (solo variables mínimas [+ PostgreSQL])
       │                 ├─ ruta de salud responde 2xx ─▶ ✅
       │                 └─ la app termina o no responde ─▶ ❌ con el log en el resumen
       │
       └─ sonarqube ──▶ análisis + quality gate (se omite con aviso si faltan los secretos)
```

Los tres jobs son independientes y aparecen en el PR como `calidad / pruebas`, `calidad / contenedor` y `calidad / sonarqube`.

### Por qué una prueba de humo del contenedor

Las pruebas corren contra el código compilado, con la configuración que preparan las propias pruebas. La imagen arranca en el servidor con otra configuración. En `isc-rps-backend#48`, todas las pruebas pasaron, pero la imagen no arrancaba sin la sección `Resilience`, que staging no tenía. La prueba de humo arranca **la imagen** con lo mínimo y lo habría detectado antes de integrar:

```
variables de las pruebas (completas) ──▶ pruebas ✅
variables mínimas del entorno        ──▶ imagen  ❌ exit 139   ← lo que ve staging
```

## Adoptarlo en un repo .NET

`.github/workflows/calidad.yml` del repo:

```yaml
name: Calidad
on:
  pull_request:
    branches: [release, main]
  push:
    branches: [release] # para que SonarQube analice la rama principal
  workflow_dispatch:
permissions:
  contents: read
jobs:
  calidad:
    uses: Integrity-Solutions-Consulting/.github/.github/workflows/calidad-dotnet.yml@main
    secrets: inherit # SONAR_TOKEN y SONAR_HOST_URL, si existen
    with:
      solucion: isc-rps-backend.slnx
      cobertura-incluir: "[*]Rps.*" # solo el código nuevo (vacío = todo)
      containerfile: .docker/containerfile
      postgres: true
      variables-humo: |
        ConnectionStrings__DefaultConnection=Host=localhost;Port=5432;Database=humo;Username=postgres;Password=humo
        Jwt__SecretKey=clave-de-la-prueba-de-humo-no-es-secreta-0123456789
        Cors__AllowedOrigins=http://localhost:4200
      sonar-project-key: isc-rps-backend
```

| Entrada                | Para qué                                                                                    | Por defecto             |
| ---------------------- | ------------------------------------------------------------------------------------------- | ----------------------- |
| `solucion`             | `.sln`, `.slnx` o `.csproj` que se prueba                                                   | obligatoria             |
| `dotnet-version`       | SDK                                                                                         | `10.0.x`                |
| `cobertura-incluir`    | Filtro `Include` de coverlet. Mide solo lo que interesa (en una migración, el código nuevo) | todo                    |
| `cobertura-excluir`    | Filtro `Exclude` de coverlet                                                                | nada                    |
| `sonar-cobertura-excluir` | Rutas que SonarQube no cuenta para la cobertura (`sonar.coverage.exclusions`), por ejemplo el código heredado que no mide coverlet. Sus incidencias se siguen analizando | nada |
| `containerfile`        | Activa la prueba de humo                                                                    | sin prueba              |
| `contexto-imagen`      | Contexto del `docker build`                                                                 | `.`                     |
| `puerto`, `ruta-salud` | Dónde se comprueba que la app arrancó                                                       | `8080`, `/healthz/live` |
| `postgres`             | PostgreSQL desechable en `localhost:5432` (`postgres` / `humo`, base `humo`)                | `false`                 |
| `variables-humo`       | Variables de la app, una por línea. **Solo valores de prueba**: el job no recibe secretos   | ninguna                 |
| `espera-maxima`        | Segundos para que responda la ruta de salud                                                 | `120`                   |
| `sonar-project-key`    | Activa el job de SonarQube                                                                  | sin análisis            |
| `ref-reglas`           | Rama de `.github` de donde salen los scripts (para probar cambios del propio workflow)      | `main`                  |
| `runs-on`              | Runner de `pruebas` y `sonarqube` en JSON ([runners propios](../runners-propios.md)); `contenedor` siempre en `ubuntu-latest` | `"ubuntu-latest"` |

Requisitos en el repo:

- Cada proyecto de pruebas referencia `coverlet.collector`. Sin él, ese proyecto no aporta cobertura y el job avisa.
- La app debe arrancar solo con `variables-humo`: el resto de la configuración ha de ser opcional o tener un valor por defecto. Es justo lo que se comprueba.
- Si las pruebas de integración usan Testcontainers, `ubuntu-latest` ya trae Docker.

### Filtro de cobertura: ojo con el guion

coverlet usa la sintaxis `[ensamblado]tipo`. Un ensamblado con guion (`rps-backend`) **no casa** con `[rps-backend]Rps.*` y el filtro se ignora en silencio: la cobertura incluiría el legado y las migraciones, que se ejecutan enteras al arrancar. Usa `[*]Rps.*`. El script `calidad/scripts/runsettings.py` genera el `.runsettings` con los filtros.

## Qué queda como evidencia

| Dónde                                           | Qué                                                                                                                                |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Resumen del job** (pestaña _Summary_ del run) | Tabla de pruebas por proyecto, lista de fallidas, cobertura de líneas y ramas por clase, resultado de la prueba de humo con el log |
| **Anotaciones** (pestaña _Checks_ del PR)       | Una por prueba fallida, con el mensaje del assert                                                                                  |
| **Artefacto `calidad-pruebas`**                 | `*.trx`, `junit/*.xml`, `coverage.cobertura.xml`, `coverage.opencover.xml` e informe HTML (`cobertura/index.html`)                 |
| **SonarQube**                                   | Análisis, deuda técnica y quality gate (`calidad / sonarqube` en rojo si no pasa)                                                  |

## SonarQube

Servidor: SonarQube Community en Dokploy (ISC INFRA). Para activarlo en un repo:

1. Crear el proyecto en SonarQube con la clave de `sonar-project-key` (por ejemplo `isc-rps-backend`).
2. Crear un **token de análisis de proyecto** (alcance mínimo: solo ese proyecto). Lo crea una persona con permisos en SonarQube.
3. Guardar `SONAR_TOKEN` y `SONAR_HOST_URL` como secretos del repo o de la organización, sin imprimirlos (`gh secret set SONAR_TOKEN < archivo`).
4. El workflow que llama usa `secrets: inherit`.

Sin los secretos, `calidad / sonarqube` termina en verde con el aviso _«SonarQube omitido»_: **no analiza nada**.

**Limitación de la edición Community:** analiza una sola rama. Cada análisis, también el de un PR, sustituye al de la rama principal en el panel. El quality gate del PR sí refleja el código del PR, pero el panel muestra el último análisis, sea de un PR o de `release`. Por eso el ejemplo también analiza en cada `push` a `release`. Analizar PRs por separado requiere la edición Developer.

```
PR #61 ──análisis──▶ proyecto isc-rps-backend (panel = código del PR) ──▶ quality gate del PR
merge  ──push──────▶ proyecto isc-rps-backend (panel = release)        ← vuelve a la rama principal
```

## Equivalencias por lenguaje

| Qué               | .NET                                                   | Java (Maven/Gradle)                                        | JS/TS                                                                             |
| ----------------- | ------------------------------------------------------ | ---------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Ejecutar pruebas  | `dotnet test`                                          | `mvn verify` / `gradle test`                               | `npm test` (Jest, Vitest, Karma)                                                  |
| Resultados        | TRX (`--logger trx`) → JUnit con `reporte-pruebas.py`  | JUnit XML de Surefire/Failsafe (`target/surefire-reports`) | JUnit XML con `jest-junit` / reporter `junit` de Vitest                           |
| Cobertura         | coverlet (`coverlet.collector`): Cobertura y OpenCover | JaCoCo (`jacoco.xml`)                                      | Istanbul/c8: `lcov.info` y Cobertura                                              |
| Informe HTML      | ReportGenerator                                        | JaCoCo HTML (`target/site/jacoco`)                         | `coverage/lcov-report`                                                            |
| Sonar: cobertura  | `sonar.cs.opencover.reportsPaths`                      | `sonar.coverage.jacoco.xmlReportPaths`                     | `sonar.javascript.lcov.reportPaths`                                               |
| Sonar: resultados | `sonar.cs.vstest.reportsPaths` (TRX)                   | `sonar.junit.reportPaths`                                  | `sonar.testExecutionReportPaths` (formato genérico, p. ej. `jest-sonar-reporter`) |
| Escáner           | `dotnet-sonarscanner` (begin → build/test → end)       | `sonar-maven-plugin` / plugin de Gradle                    | `sonarqube-scan-action` con `sonar-project.properties`                            |
| Prueba de humo    | imagen + ruta de salud (igual en todos los lenguajes)  | ídem (Spring Actuator `/actuator/health/liveness`)         | ídem (o `GET /` para un frontend nginx)                                           |

Para un lenguaje nuevo, el patrón se repite: resultados en JUnit XML, cobertura en el formato que lea Sonar, un resumen en `$GITHUB_STEP_SUMMARY` y la prueba de humo de la imagen. Los scripts de `calidad/scripts` sirven para cualquier proyecto que produzca TRX.

## Ahorrar minutos de Actions

El plan Free incluye 2 000 minutos al mes para **todos** los repos privados de la organización. GitHub factura **por job** y redondea cada uno al minuto superior: un job que solo imprime un aviso cuesta 1 minuto. En diciembre de 2026 se agotaron ([isc-infra#172](https://github.com/Integrity-Solutions-Consulting/isc-infra/issues/172)).

```
PR que solo cambia docs ──▶ paths-ignore ──▶ el workflow pesado ni arranca (0 min)
editar título/descripción ─▶ solo la validación del PR (edited); las pruebas no se relanzan
sin secretos de Sonar ────▶ sonarqube: false ──▶ job saltado (0 min) en vez del aviso (1 min)
```

1. **Filtro de documentación** en el workflow que llama (solo en `pull_request`; el `push` a la rama principal se deja sin filtro para que SonarQube vea todo):

   ```yaml
   on:
     pull_request:
       branches: [release, main]
       paths-ignore: ["**/*.md", "docs/**"]
   ```

   El workflow se salta solo si **todos** los archivos del PR coinciden. Como el plan Free no tiene checks obligatorios, un check que no aparece no bloquea el merge.

2. **El evento `edited` solo para la validación del PR** (`pr-validation.yml`, que revisa título y descripción). Las pruebas, la imagen y los escaneos van en otro workflow con `types: [opened, synchronize, reopened]`.

3. **`sonarqube: false`** en `security-checks.yml` mientras el repo no tenga `SONAR_TOKEN` y `SONAR_HOST_URL`. En `calidad-dotnet.yml`, no pasar `sonar-project-key` tiene el mismo efecto.

4. **`concurrency` con `cancel-in-progress: true`** por PR: si llega otro push, se cancela la ejecución anterior.

Para ver el consumo por repo y mes: `gh api "orgs/Integrity-Solutions-Consulting/settings/billing/usage?year=AAAA&month=M"`.

## Probar cambios del workflow

El repo que llama puede apuntar a una rama de `.github` antes de integrarla:

```yaml
uses: Integrity-Solutions-Consulting/.github/.github/workflows/calidad-dotnet.yml@feature/30-calidad-dotnet
with:
  ref-reglas: feature/30-calidad-dotnet # scripts de la misma rama
```

Vuelve a `@main` (y quita `ref-reglas`) antes de integrar el PR del repo.
