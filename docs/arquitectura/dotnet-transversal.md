# .NET: aspectos transversales

Lo que todo servicio .NET de la organización resuelve una vez, fuera de los slices: salud, resiliencia y seguridad. Los casos de uso no lo ven. Complementa el [perfil .NET](dotnet.md) y el [contrato de la API](dotnet-api.md). Implementación de referencia: `isc-rps-backend`, `src/Infrastructure/Extensions`.

## Dónde se engancha cada aspecto

```
petición
   │
   ▼
┌─ pipeline de ASP.NET Core (Program.cs) ──────────────────────────────────────┐
│ UseExceptionHandler / UseStatusCodePages    errores ─▶ RFC 9457              │
│ UseApiDocumentation                         /openapi, /docs (Development)    │
│ MapHealthEndpoints                          /healthz/live, /healthz/ready    │
│ UseResilience                               timeout de entrada (504)         │
│ concurrencia ─▶ 409                                                          │
│ UseRateLimiter                              límite del login                 │
│ UseAuthentication + sesión revocada         ¿quién es? (401)                 │
│ UseAuthorization (FallbackPolicy)           ¿tiene sesión? (401)             │
│ PermisosModuloMiddleware                    ¿tiene el permiso? (403)         │
│ IdempotenciaMiddleware                      reintentos sin duplicar          │
└──────────────────────────────────────────────────────────────────────────────┘
   │
   ▼
endpoint v1 (legado) o v2 (slice)  ─▶ caso de uso ─▶ puerto ─▶ adaptador
                                                              │
                                     HttpClient ─▶ pipeline de resiliencia ─▶ sistema externo
                                     DbContext  ─▶ reintentos de EF        ─▶ PostgreSQL
```

## Salud: liveness y readiness

Health Checks nativas de ASP.NET Core, equivalentes a Spring Boot Actuator.

| Endpoint         | Comprueba                         | Si falla                               | Lo usa                  |
| ---------------- | --------------------------------- | -------------------------------------- | ----------------------- |
| `/healthz/live`  | que el proceso responde (`self`)  | 503: hay que reiniciar el contenedor   | `HEALTHCHECK` de Docker |
| `/healthz/ready` | que la base responde (`database`) | 503: no enviarle tráfico; no reiniciar | monitorización          |

```json
{ "status": "UP", "durationMs": 4, "components": { "database": { "status": "UP", "durationMs": 3 } } }
```

- `AddHealthChecksConfig()`: `AddCheck("self", tags: live)` y `AddDbContextCheck<AppDbContext>(tags: ready)` (paquete `Microsoft.Extensions.Diagnostics.HealthChecks.EntityFrameworkCore`).
- `MapHealthEndpoints()`: filtra por etiqueta, escribe el formato estilo Actuator (`UP`, `DOWN`, `DEGRADED`) y lleva `.AllowAnonymous()`.
- **Liveness no mira dependencias.** Si mirara la base, una caída de PostgreSQL reiniciaría en bucle todos los contenedores sin arreglar nada.
- Imagen: instalar `curl` y declarar `HEALTHCHECK … CMD curl -fsS http://localhost:8080/healthz/live || exit 1`. Con Podman, construir con `--format docker` (el formato OCI descarta `HEALTHCHECK`).
- En Dokploy: [guía de salud de servicios](https://github.com/Integrity-Solutions-Consulting/isc-infra/blob/main/docs/salud-de-servicios.md) en `isc-infra` (repo privado).

## Resiliencia: el equivalente de Resilience4j

[Polly v8](https://www.pollydocs.org/) a través de `Microsoft.Extensions.Http.Resilience`, el paquete oficial de Microsoft.

| Resilience4j       | .NET                                                 | Dónde                                |
| ------------------ | ---------------------------------------------------- | ------------------------------------ |
| `Retry`            | reintento exponencial con jitter                     | pipeline estándar de `HttpClient`    |
| `CircuitBreaker`   | circuit breaker por ratio de fallos                  | pipeline estándar de `HttpClient`    |
| `TimeLimiter`      | timeout por intento y timeout total                  | pipeline estándar de `HttpClient`    |
| `RateLimiter`      | rate limiter de salida / `AddRateLimiter` de entrada | pipeline estándar / pipeline ASP.NET |
| `Bulkhead`         | límite de concurrencia del rate limiter              | pipeline estándar de `HttpClient`    |
| timeout de entrada | `AddRequestTimeouts` (504)                           | pipeline ASP.NET                     |
| reintentos de BD   | `EnableRetryOnFailure` de Npgsql/EF Core             | `AddDatabase`                        |

### Salida HTTP

```
HttpClient (cualquiera de la app: legado y slices)
   │
   ▼
rate limiter ─▶ timeout total (30 s) ─▶ reintentos (3, exponencial + jitter) ─▶ circuit breaker ─▶ timeout por intento (10 s)
                                            │                                      │
                                   solo GET, HEAD, OPTIONS…               abierto: falla al instante
                                   (POST/PUT/PATCH/DELETE no:             medio abierto: deja pasar una prueba
                                    podrían duplicar operaciones)         cerrado: normal
```

```csharp
services.ConfigureHttpClientDefaults(http =>
{
    var pipeline = httpSection.Exists()
        ? http.AddStandardResilienceHandler(httpSection)   // valores de Resilience:Http
        : http.AddStandardResilienceHandler();              // valores por defecto de Microsoft
    pipeline.Configure(options => options.Retry.DisableForUnsafeHttpMethods());
});
```

- **Se aplica a todos** los `HttpClient` de la app con `ConfigureHttpClientDefaults`. Un slice solo registra su cliente tipado (`AddHttpClient<IPort, Gateway>`).
- **La sección de configuración es opcional.** `AddStandardResilienceHandler(section)` lanza si la sección no existe; por eso se comprueba con `Exists()`. Sin esa comprobación la app no arrancaba en staging ([isc-rps-backend#48](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/issues/48)).
- Los valores (en `Resilience:Http`, o `Resilience__Http__…` como variables de entorno) se ajustan midiendo, sin recompilar.
- **Ojo al migrar clientes existentes:** antes el timeout por defecto de `HttpClient` era 100 s sin reintentos; con el pipeline es 30 s en total. Medir las llamadas largas.

### El adaptador traduce, el caso de uso no se entera

```
Gateway (Infrastructure)                         Caso de uso (Application)
   catch HttpRequestException       ┐
         TimeoutRejectedException    ├──▶ Result.Fail(UnavailableError) ──▶ 503 RFC 9457
         BrokenCircuitException      ┘
```

La regla 8 de las [pruebas de arquitectura](dotnet.md#pruebas-de-dependencias-archunitnet) impide usar Polly fuera de `Infrastructure`.

### Entrada y base de datos

- `AddRequestTimeouts` con 5 min por defecto (`Resilience:RequestTimeout`) y 504 al vencer. Solo corta endpoints que respetan el `CancellationToken`.
- `EnableRetryOnFailure(3, 5 s)` en el contexto nuevo. Es seguro porque cada caso de uso confirma con un único `SaveChanges` (`IUnitOfWork`).

## Seguridad como aspectos

El endpoint **declara** qué exige; un middleware del host lo **aplica**, como un aspecto (AOP). El endpoint no tiene código de seguridad, y v1 y v2 de un slice se comportan igual sin repetirlo.

```
              ┌───────────────── middlewares (una vez para toda la app) ─────────────────┐
petición ───▶ │ autenticación ─▶ sesión revocada ─▶ FallbackPolicy ─▶ permiso de módulo  │ ───▶ endpoint
              │     401              401                401              403             │
              └───────────────────────────────────────────────────────────────┬──────────┘
                                                                              │ ¿qué módulo?
                             1. lo DECLARADO en el endpoint (código nuevo) ◀──┤
                             2. si no declara nada: regla por ruta (legado) ◀─┘
```

- `FallbackPolicy` exige sesión en todo. Lo público lo declara explícitamente: `.AllowAnonymous()` en login, salud y documentación.
- Los errores de seguridad también salen en RFC 9457 (`403` con `codigo: Permisos.SinAcceso`).

### Permiso declarado en cada endpoint

```csharp
group.MapGet("/", …).AllowAnyAuthenticatedUser();                              // cualquier sesión
group.MapPost("/", …).RequirePermission(PermissionModules.Configuration);       // ese módulo (403 sin él)
group.MapPost("/x", …).RequirePermission(PermissionModules.Employees, PermissionModules.Contracts); // basta con uno
```

- `PermissionModules` (en `Shared/Presentation`): constantes en inglés cuyos **valores** son los que ya guarda la base (`"configuracion"`). Una prueba unitaria comprueba que coinciden con los del legado.
- `.RequirePermission(...)` y `.AllowAnyAuthenticatedUser()` solo añaden metadatos al endpoint (`PermissionRequirement`). Quien decide es el middleware.
- **Todo endpoint v2 debe declarar uno de los dos.** Una prueba de integración recorre los endpoints registrados y falla con el nombre del que no lo hace.

### Una sola función decide, y la matriz sale de ella

```
PermisosModuloMiddleware.ModulosRequeridos(ruta, método, declarado)
        │                                   │
        ├─▶ el middleware la usa en cada petición
        └─▶ la prueba de la matriz la usa con cada endpoint registrado ─▶ docs/permisos.md
                                                                          (falla si el archivo no coincide)
```

- La **matriz** (`docs/permisos.md` en el repo del servicio) lista método × ruta × versión × permiso × origen («declarado» o «regla por ruta»). También muestra las políticas por rol (`+ rol Administrador`).
- Si cambia un endpoint o una regla y la matriz no, el PR queda en rojo. Para regenerarla: `UPDATE_PERMISSION_MATRIX=1 dotnet test tests/Integration --filter PermissionMatrix`; el cambio de permisos se revisa en el diff.
- Sirve también de auditoría: en RPS reveló una escritura que cualquier sesión podía hacer ([isc-rps-backend#60](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/issues/60)).

### Paridad v1/v2

Antes de que el frontend pase un slice a v2, una prueba de integración compara los dos con usuarios reales de la base de prueba:

```
                        sin token   sesión sin módulos   otro módulo   módulo correcto
v1 (regla por ruta)        401            403                403          pasa
v2 (declarado)             401            403                403          pasa      ← deben coincidir
```

Las peticiones con permiso usan datos inválidos a propósito (400), así se prueba que se pasa la autorización sin crear datos ni llamar a sistemas externos. Implementación: `isc-rps-backend/tests/Integration/Authorization`.

Siguiente paso: Keycloak como proveedor de identidad (isc-rps-backend#32 a #36). Los permisos declarados no cambian; solo cambia de dónde salen la sesión y los roles.
