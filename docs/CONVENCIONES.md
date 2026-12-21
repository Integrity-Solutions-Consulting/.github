# Convenciones de desarrollo

Aplican a todos los repositorios de la organización. Las define arquitectura e infraestructura. Los equipos las siguen.

## 1. Ramas

Formato: `tipo/<número-de-issue>-descripcion-corta`, en minúsculas y con guiones.

| Prefijo | Uso | Ejemplo |
|---|---|---|
| `feature/` | Funcionalidad nueva | `feature/12-migrar-modulo-usuarios` |
| `fix/` | Corrección de un bug | `fix/34-error-conteo-filas` |
| `infra/` | Infraestructura o configuración | `infra/18-crear-vm-destino` |
| `docs/` | Documentación | `docs/2-convenciones` |
| `chore/` | Mantenimiento sin cambio funcional | `chore/40-actualizar-dependencias` |

- Las ramas salen de `main` y viven poco (idealmente menos de 3 días).
- Una rama por issue. El PR enlaza su ticket en la descripción: `Closes #N` si lo cierra al integrar, o `Refs #N` si solo lo avanza y el ticket debe seguir abierto (por ejemplo, trabajo parcial o que se confirma después). Entre repos: `Closes org/repo#N` o `Refs org/repo#N`.

## 2. Commits: Conventional Commits

Formato:

```
tipo(alcance opcional): descripción corta en imperativo

Cuerpo opcional: qué y por qué, no cómo.

Refs #N
```

| Tipo | Cuándo | Efecto en la versión |
|---|---|---|
| `feat` | Funcionalidad nueva | MINOR |
| `fix` | Corrección de bug | PATCH |
| `perf` | Mejora de rendimiento | PATCH |
| `refactor` | Cambio interno sin cambio de comportamiento | ninguno |
| `docs` | Documentación | ninguno |
| `test` | Pruebas | ninguno |
| `build` | Compilación y dependencias | PATCH si el repo lo deja visible en release-please (cambia el artefacto); si no, ninguno |
| `ci` | Pipelines | ninguno |
| `chore` | Mantenimiento | ninguno |
| `revert` | Revierte un commit | según lo revertido |

- Un cambio que rompe compatibilidad lleva `!` después del tipo (`feat(api)!: ...`) o un pie `BREAKING CHANGE: ...`. Sube la versión MAJOR.
- Qué tipos abren un release en cada repo depende de `changelog-sections` en su configuración de release-please: un tipo visible en el changelog libera. Ver [release-please.md](release-please.md).
- Descripción de hasta 72 caracteres, sin punto final.
- Ejemplos:
  - `feat(usuarios): migrar endpoint de alta de usuarios`
  - `fix(db): corregir conteo de filas en la carga inicial`
  - `ci: agregar escaneo de dependencias con Trivy`
- El título del PR también sigue este formato, porque al hacer *squash* se vuelve el mensaje del commit.

## 3. Versionado: Semantic Versioning

Decisión: cada repositorio que se libera se versiona **por separado**, con su propia versión `MAJOR.MINOR.PATCH`. No existe una versión global de la migración. Para seguir qué entregas componen cada fase se usa el campo **Hito** del proyecto.

| Se incrementa | Cuando |
|---|---|
| `MAJOR` | Hay cambios incompatibles (`!` o `BREAKING CHANGE`) |
| `MINOR` | Hay funcionalidad nueva compatible (`feat`) |
| `PATCH` | Hay correcciones compatibles (`fix`, `perf`) |

- Mientras la versión sea `0.x.y`, el repo está en desarrollo y pueden ocurrir cambios incompatibles en MINOR. Se pasa a `1.0.0` con el primer release a producción.
- Pre-releases (por ejemplo en staging): `1.2.0-rc.1`.
- La versión se deriva de los commits. Nadie la decide a mano.

## 4. Etiquetado y releases

- Tag anotado en `main` con el formato `vMAJOR.MINOR.PATCH` (por ejemplo `v1.4.2`). Los tags no se mueven ni se reescriben.
- Cada tag genera un **GitHub Release** con notas de cambios generadas desde los commits (changelog).
- Decisión: los releases se automatizan con **release-please** (open source). Abre un PR de release con la versión y el changelog. Al aprobarlo y hacer merge, crea el tag y el GitHub Release. Nadie crea tags a mano.
- Para que la versión se calcule bien, los PRs se integran con **squash merge** y su título sigue Conventional Commits.
- Configuración por repo, con el tipo de release según el contenido (`node`, `python`, `simple` o `terraform-module`):
  - Mientras la versión sea `0.x.y`: `bump-minor-pre-major: true`, para que un cambio incompatible suba MINOR y no pase a `1.0.0` por accidente.
  - El primer tag de cada repo es `v0.1.0`. Se logra con `release-as` solo en el primer release (ver la guía).
- El workflow reutilizable vive en este repo (`.github/workflows/release-please.yml`). Guía de adopción: [release-please.md](release-please.md).
- Repos de infraestructura (Terraform): se versionan igual. El tag identifica la versión aplicada en cada ambiente.
- Un despliegue a producción se hace siempre desde un tag, no desde una rama.

## 5. Cómo se valida

- Hoy: lista de verificación en la plantilla de PR y revisión humana.
- En cada PR: el workflow reutilizable `pr-validation.yml` falla si la rama, el título o el enlace al ticket no cumplen. Guía de adopción: [pr-validation.md](pr-validation.md).
- Seguridad: el workflow reutilizable `security-checks.yml` ejecuta Trivy (dependencias y secretos) y SonarQube. Guía de adopción: [security-checks.md](security-checks.md).
- Localmente: hook de `commitlint` con Husky para que el commit mal escrito no salga de la máquina.
- **Arquitectura:** los servicios declaran su perfil en `.arquitectura.yml` y el workflow reutilizable `arquitectura.yml` comprueba la estructura de carpetas y las reglas de dependencia entre capas ([guía](arquitectura/README.md)).

## 6. Equipos y roles

En la organización hay dos tipos de equipo. Una persona puede estar en varios.

| Tipo  | Equipos                                          | Para qué sirven                                                                 |
| ----- | ------------------------------------------------ | ------------------------------------------------------------------------------- |
| Nivel | `isc-trainees`, `isc-supervisors`                | Acceso base a los repos de producto y quién puede aprobar.                      |
| Rol   | `isc-developers`, `isc-devops`, `isc-qa`         | A quién mencionar o pedir revisión según el tema, y quién hace cada función.    |

- **`isc-developers`:** desarrollo de producto.
- **`isc-devops`:** infraestructura, CI/CD y Dokploy. Revisa los cambios de workflows y de despliegue.
- **`isc-qa`:** pruebas y aprobación de QA. Es quien aprueba el primer paso de un despliegue a producción (el tester).
- **`isc-supervisors`:** aprueba el segundo paso de un despliegue a producción y puede lanzar un hotfix de emergencia.

Reglas:

- **Mencionar el equipo, no a una persona.** Al abrir un PR se menciona automáticamente al equipo responsable (`@Integrity-Solutions-Consulting/isc-devops` en infraestructura, `…/isc-developers` en producto, `…/isc-qa` en pruebas) con el workflow reutilizable `pr-team-mention.yml`: [pr-equipo.md](pr-equipo.md). No se *pide la revisión* al equipo, porque GitHub lo ignora si el equipo no tiene escritura en el repo.
- **Los equipos de rol no dan permisos por sí solos.** Hoy los repos de infraestructura (`isc-infra`, `.github` y los de despliegue) son de solo lectura para casi todos. Quien necesite subir ramas a uno de ellos pide que se le dé `write` y lo justifica en el ticket.
- **Aprobadores de despliegue.** La acción de aprobación no admite un equipo sin una GitHub App, así que las personas se escriben como usuarios en el workflow del repo y hay que actualizar esa lista si cambia el equipo. El issue de aprobación nombra al equipo responsable (`isc-qa` para el tester, `isc-supervisors` para el segundo paso).
- **Quién lanza no se aprueba.** Quien lanza un despliegue a producción no puede aprobarlo.
- En el plan Free de GitHub no hay protección de ramas ni CODEOWNERS con revisión obligatoria en repos privados: estas reglas se apoyan en el proceso y en el rastro (tickets, issues de aprobación y Deployments), no en un bloqueo técnico.

## 7. Vencimientos

- Todo lo que caduca (tokens, claves de API, certificados) se anota con su fecha. Los repos que lo necesiten pueden usar el workflow reutilizable `vencimientos.yml`, que abre un issue 14 días antes: [vencimientos.md](vencimientos.md). Es opcional.

## 8. Tipo y prioridad de los issues

Todo issue lleva un **tipo** y una **prioridad**. Las plantillas de issues los piden y los ponen solos; quien cree un issue de otra forma (por ejemplo con `gh issue create`) debe ponerlos a mano.

### Tipo

Es el tipo de issue de GitHub (_Task_, _Bug_ o _Feature_). Cada plantilla asigna el suyo:

| Plantilla                                 | Tipo      |
| ----------------------------------------- | --------- |
| Historia o tarea                          | _Feature_ |
| Bug                                       | _Bug_     |
| Tarea de QA, seguridad o infraestructura  | _Task_    |

Los issues que abren los workflows (registro de bajas, revisión de emergencias, avisos de vencimiento) salen como _Task_. Para ponerlo por la API, porque `gh issue create` no tiene opción de tipo: `gh api -X PATCH repos/<org>/<repo>/issues/<número> -f type=Task`.

### Prioridad

| Prioridad | Cuándo                                                                 | Ejemplo                                                   |
| --------- | ---------------------------------------------------------------------- | --------------------------------------------------------- |
| **P1**    | Urgente o bloquea a otras personas; se atiende antes que lo demás      | Una credencial a punto de caducar en producción; algo caído |
| **P2**    | Lo normal; se planifica en el sprint                                   | Una mejora acordada, una guía por escribir                |
| **P3**    | Puede esperar; se atiende si hay hueco                                 | Una mejora cómoda sin riesgo                              |

- Las plantillas piden la prioridad con **P2 marcada por defecto**.
- **Dónde vive:** en el campo nativo **Priority** de cada issue (a la derecha, en _Fields_). Es un campo de la organización con las opciones exactas `P1`, `P2` y `P3`, y es la **fuente única**: se cambia ahí, en el propio issue.
- **Cómo se rellena:** el formulario escribe la prioridad en el cuerpo del issue y el workflow `proyecto-prioridad.yml` de `isc-infra` la copia al campo nativo en cuanto se abre ([isc-infra#152](https://github.com/Integrity-Solutions-Consulting/isc-infra/issues/152)); ese mismo workflow añade el issue al tablero ISC-INFRA en estado _Por hacer_. Funciona en `isc-infra`. Otros repos usan la versión reutilizable `proyecto-issues.yml` con su propio tablero ([guía](proyecto-issues.md)); hoy, `isc-rps-backend` y `isc-rps-frontend` con ISC-RPS. En los repos que no la llaman, la prioridad se pone a mano en la barra lateral del issue.
- **Issues creados sin formulario** (por ejemplo con `gh issue create`): ponla por la API, con el nombre exacto de la opción: `echo '{"issue_field_values":[{"field_id":34038610,"value":"P2"}]}' | gh api -X POST repos/<org>/<repo>/issues/<número>/issue-field-values --input -`.
- **El campo «Prioridad» propio del tablero ISC-INFRA se retiró el 2026-12-17** ([isc-infra#155](https://github.com/Integrity-Solutions-Consulting/isc-infra/issues/155)): sus 135 valores históricos se migraron al campo nativo `Priority` y el tablero muestra ese campo como columna. Ya solo hay un sitio donde mirar o cambiar la prioridad.
- El bug tiene además **Severidad** (bloqueante, alta, media, baja), que describe el daño; la prioridad indica cuándo se atiende.

## 9. Nombres de los repositorios

Formato: `isc-<producto>-<componente>`, en minúsculas y con guiones.

| Parte        | Qué es                                   | Ejemplos                              |
| ------------ | ---------------------------------------- | ------------------------------------- |
| `isc`        | Prefijo de la organización               | `isc`                                 |
| `<producto>` | Sistema o línea de producto              | `rps`, `tmr`, `infra`, `auth`         |
| `<componente>` | Pieza dentro del producto (opcional si el repo es el producto entero) | `backend`, `frontend`, `keycloak` |

Ejemplos: `isc-rps-backend`, `isc-rps-frontend`, `isc-infra-keycloak`. Excepciones: `.github` (nombre fijo de GitHub para la configuración de la organización).

**Al renombrar un repo** GitHub redirige los enlaces y los `git clone` antiguos, pero no corrige lo que guarda el nombre por su cuenta: plataformas de despliegue conectadas al repo, nombres de imagen derivados de `github.repository` y los remotos de los clones locales. Revisa cada uno antes de dar el cambio por terminado.

## 10. Código: identificadores en inglés

Todo identificador de código va en **inglés**, sea cual sea el lenguaje: clases, métodos, variables, constantes, namespaces o paquetes, carpetas de código y nombres de campos de los contratos nuevos (JSON). Comentarios, documentación y mensajes al usuario van en **español**. Nada de mezclas (`CrearFeriadoHandler`, `getFeriados`).

```
código ─────────────────────────▶ inglés     HolidayResponse, CreateHolidayCommandHandler
comentarios, docs, mensajes ────▶ español    "La fecha es obligatoria."
contrato externo ya en español ─▶ se mapea   HasColumnName("fecha"), [JsonPropertyName("fecha")]
```

- Los nombres de tablas y columnas existentes, y los contratos JSON que ya consumen otros, no se renombran: se mapean desde el código en inglés.
- En una migración, el código heredado conserva sus nombres hasta que se retire; el código nuevo nace en inglés.
- Ejemplos en .NET: [perfil .NET](arquitectura/dotnet.md#nombres-el-código-en-inglés).

## 11. Arquitectura y migraciones

- Estructura y reglas de dependencia: [arquitectura de los servicios](arquitectura/README.md), con un perfil por lenguaje ([.NET](arquitectura/dotnet.md)).
- Contrato de las API .NET (versión, `{ data, metadata }`, errores RFC 9457): [contrato de la API](arquitectura/dotnet-api.md).
- Salud, resiliencia y seguridad: [aspectos transversales](arquitectura/dotnet-transversal.md).
- Sustituir un sistema heredado por partes: [migración Strangler Fig por versión](migracion/strangler-fig.md).
- Pruebas, cobertura, prueba de humo de la imagen y SonarQube en cada PR: [calidad en los PR](calidad/reportes.md) (workflow `calidad-dotnet.yml`).
- Ejecutar los workflows reutilizables en un runner propio (entrada `runs-on`) para no consumir minutos de Actions: [runners propios](runners-propios.md).
