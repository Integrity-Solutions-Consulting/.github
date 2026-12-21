# Migración Strangler Fig por versión de API

Cómo se sustituye un servicio heredado **funcionalidad a funcionalidad**, sin reescribirlo de golpe y sin cortar el servicio. El código nuevo crece dentro de la misma aplicación y una cabecera de versión decide quién responde cada petición. Primer caso: `isc-rps-backend` (piloto _Feriados_, [isc-rps-backend#46](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/issues/46)).

## La idea en un dibujo

```
                         ┌──────────────── app (un solo proceso) ─────────────────┐
                         │                                                        │
 cliente ─▶ /api/feriados│─▶ middlewares comunes ─▶ ¿x-api-version?               │
                         │   (login, permisos,       │                            │
                         │    idempotencia, errores) ├─ sin cabecera o 1 ─▶ legado (raíz del repo)
                         │                           ├─ 2               ─▶ slice nuevo (src/Features/Holidays)
                         │                           └─ otra            ─▶ 400 (versión no soportada)
                         │                                                        │
                         │   la misma base de datos, el mismo esquema             │
                         └────────────────────────────────────────────────────────┘
```

- **Mismo proceso, mismo despliegue.** No hay fachada, proxy ni app réplica. El proyecto heredado compila también `src/`.
- **Misma URL.** `/api/feriados` sigue siendo `/api/feriados`; lo que cambia es la cabecera. El frontend no cambia rutas.
- **Sin cabecera = legado.** Nadie se rompe por no saber que hay una v2.
- **Los aspectos son comunes.** Login, permisos, idempotencia, rate limit y formato de error los aplican middlewares del host, así que v1 y v2 se comportan igual en seguridad sin repetir código (ver [aspectos transversales](../arquitectura/dotnet-transversal.md#seguridad-como-aspectos)).

## Ciclo de vida de un slice

Cada funcionalidad recorre cuatro fases. Cada fase es un PR (o varios) y se puede revertir sola.

```
 Fase 1              Fase 2               Fase 3                  Fase 4
 CONSTRUIR    ─▶     PROBAR v2      ─▶    FRONTEND A v2     ─▶    RETIRAR v1
 src/Features/X      staging, a mano      el cliente envía        se borra el código
 + pruebas           con x-api-version:2  x-api-version: 2        heredado del slice
 nadie lo usa        mismos datos que v1  v1 sigue disponible     v2 es la única
```

| Fase                 | Qué se hace                                                                                                                                          | Cómo se comprueba                                                                                     | Cómo se revierte                                                                                     |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| **1. Construir**     | El slice en `src/Features/<Slice>` (TDD), registrado en `AddFeatures` y `UseMapEndpoints`. El endpoint heredado se pasa a la API versionada como v1. | Pruebas unitarias y de arquitectura en verde. Sin cabecera, staging responde igual que antes.         | Revertir el PR. Nadie usaba la v2.                                                                   |
| **2. Probar v2**     | Comparar en staging v1 y v2 con los mismos datos y los mismos usuarios (permisos).                                                                   | Misma respuesta funcional, mismos 401/403, errores RFC 9457, OpenAPI v2 completo.                     | No hace falta: los clientes siguen en v1. Se corrige v2 con otro PR.                                 |
| **3. Frontend a v2** | El frontend envía `x-api-version: 2` en las llamadas de ese slice y adapta el contrato nuevo (campos en inglés, envoltorio `{ data, metadata }`).    | Pruebas del frontend contra staging. En producción, logs y errores del slice tras desplegar.          | El frontend vuelve a enviar `1` (o deja de enviar la cabecera) para ese slice. El backend no cambia. |
| **4. Retirar v1**    | Borrar del legado los endpoints, servicios y DTO del slice, y su línea en `mapLegacyEndpoints`. Las tablas no se tocan.                              | Sin cabecera, esa ruta responde 400 (versión no soportada): confirma que ningún cliente seguía en v1. | `git revert` del PR de retiro y desplegar.                                                           |

Reglas:

- **No se pasa a la fase 4 sin la 3 en producción** durante al menos un ciclo de uso real del slice (por ejemplo, un cierre de mes si el slice participa).
- **Un slice a la vez por fase 3.** Si algo falla en producción, solo hay un sospechoso.
- **Cuando no quede legado**, se cambia la versión por defecto a 2 (`DefaultApiVersion`) y el host heredado se borra.

## Dónde se anota cada slice

En el código, dos listas ordenadas por fecha de migración, una línea por slice. Permiten ver de un vistazo qué está migrado:

```csharp
// Program.cs · bloque MIGRACIÓN · servicios
builder.Services.AddVersioning();                         // x-api-version
builder.Services.AddDatabase(builder.Configuration);      // datos del código nuevo
builder.Services.AddFeatures(builder.Configuration);      // slices migrados:
                                                          //   1. Feriados (Holidays) · piloto

// Program.cs · bloque MIGRACIÓN · endpoints
app.UseMapEndpoints(legacy => legacy      // API versionada
    .MapFeriadosEndpoints());              //   v1 · legado: 1. Feriados (Features/Feriados)
                                           //   v2 · src/:   1. Feriados (src/Features/Holidays)
```

```
UseMapEndpoints(legacy)                     (src/Infrastructure/Extensions/WebApplicationExtensions.cs)
   │
   ├─ NewVersionedApi("RPS")                una sola API versionada
   │     ├─ MapLegacyVersion()  ─▶ v1 ─▶ legacy(...)          endpoints heredados de los slices migrados
   │     └─ MapCurrentVersion("/api") ─▶ v2 ─▶ <Slice>Module.MapEndpoints(...)
   │
   └─ el código nuevo NO referencia al legado: Program.cs le pasa los endpoints v1 como callback
```

Los endpoints heredados que aún **no** tienen v2 siguen mapeados como siempre, fuera de la API versionada.

## Datos durante la convivencia

```
         legado (RpsDbContext)            nuevo (AppDbContext)
               │  migraciones                    │  solo lectura/escritura
               ▼                                 ▼
        ┌──────────────── esquema rps ──────────────────┐
        │  feriado (fecha, nombre, creado_en) ...       │
        └───────────────────────────────────────────────┘
```

- Los dos contextos usan la **misma conexión y el mismo esquema**. Cada uno solo carga sus propias configuraciones (filtro por namespace), si no EF registra la misma tabla dos veces.
- **Las migraciones salen solo del contexto heredado** mientras exista. El contexto nuevo nunca genera migraciones.
- Las clases nuevas usan nombres en inglés y se mapean a las columnas existentes en español (`HasColumnName("fecha")`). El contrato JSON v2 es en inglés; la v1 conserva el suyo.
- Las migraciones se aplican al arrancar: deben ser **compatibles hacia atrás**, porque durante un despliegue `start-first` el contenedor viejo convive unos segundos con el esquema nuevo.

## Checklist por slice

Fase 1:

- [ ] Ticket del slice en el tablero del producto.
- [ ] `src/Features/<Slice>` con las cuatro capas y `<Slice>Module.cs` ([perfil .NET](../arquitectura/dotnet.md)).
- [ ] Pruebas unitarias de validadores y handlers escritas antes del código.
- [ ] Endpoints v2 con la misma ruta pública que v1, documentados en OpenAPI (respuestas y errores).
- [ ] Cada endpoint v2 declara su permiso (`.RequirePermission(...)` o `.AllowAnyAuthenticatedUser()`) y la matriz de permisos está regenerada ([seguridad](../arquitectura/dotnet-transversal.md#seguridad-como-aspectos)).
- [ ] Línea en `AddFeatures`, en `UseMapEndpoints` (v1 y v2) y comentario en `Program.cs`.
- [ ] Pruebas de arquitectura en verde (el código nuevo no usa el legado).

Fase 2:

- [ ] Mismos datos en v1 y v2 para los mismos casos.
- [ ] Mismos 401 y 403 con usuarios de distintos roles: prueba de paridad v1/v2 en `tests/Integration/Authorization`.
- [ ] Errores con `application/problem+json`.

Fase 3:

- [ ] El frontend envía `x-api-version: 2` en ese slice y puede volver a `1` sin desplegar backend.
- [ ] Vigilado en producción un ciclo de uso real.

Fase 4:

- [ ] Código heredado del slice borrado; las tablas se quedan.
- [ ] Sin cabecera, la ruta responde 400.

## Decisiones (ADR cortos)

### ADR-1. Versión por cabecera en el mismo proceso, no fachada YARP

- **Problema:** dirigir cada petición al código heredado o al nuevo sin cortar el servicio.
- **Decisión:** el host heredado aloja el código nuevo y la cabecera `x-api-version` ([Asp.Versioning](https://github.com/dotnet/aspnet-api-versioning)) elige el endpoint.
- **Descartado:** una fachada YARP con dos aplicaciones. Duplica despliegues, configuración, salud y secretos; obliga a reimplementar o reenviar login y permisos, y añade un salto de red. Para un monolito que se migra dentro del mismo repo no aporta nada que la versión no dé.

### ADR-2. Un solo proyecto plano, no una librería aparte

- **Problema:** dónde vive el código nuevo.
- **Decisión:** en `src/` del mismo repo, compilado por el proyecto heredado. Se redistribuyen archivos y carpetas; no se crea otro `.csproj`.
- **Descartado:** `src/<producto>.csproj` como librería referenciada. Añade un proyecto, un namespace raíz más y referencias cruzadas sin ganar aislamiento: las reglas de dependencia ya las comprueban las [pruebas de arquitectura](../arquitectura/dotnet.md#pruebas-de-dependencias-archunitnet).

### ADR-3. Versión por cabecera, no por URL

- **Problema:** cómo pide el cliente una versión.
- **Decisión:** cabecera `x-api-version`; sin cabecera, la versión 1.
- **Descartado:** `/api/v2/...`. Cambia todas las rutas del frontend y de cualquier integración, y al retirar v1 habría que volver a cambiarlas.

## Para replicarlo en otro repo

1. Adoptar la [arquitectura](../arquitectura/README.md) y el perfil del lenguaje, con raíz `src/` y el legado fuera de ella.
2. Añadir versionado por cabecera con la versión 1 por defecto.
3. Mover a extensiones (`AddVersioning`, `AddFeatures`, `UseMapEndpoints`…) todo lo que el código nuevo necesita, y dejar en `Program.cs` solo las llamadas anotadas.
4. Empezar por un slice pequeño, sin dependencias de otros, como piloto.

## Referencias

- Microsoft: [Strangler Fig pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig).
- [ASP.NET API Versioning](https://github.com/dotnet/aspnet-api-versioning) (`Asp.Versioning.Http`, `HeaderApiVersionReader`).
- Implementación de referencia: [`isc-rps-backend`](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/tree/release/src), rama `release`.
