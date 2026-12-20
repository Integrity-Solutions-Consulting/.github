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

La seguridad no se escribe en los endpoints: la aplican middlewares del host, como aspectos (AOP). Por eso v1 y v2 de un slice tienen exactamente los mismos permisos sin repetir código.

```
              ┌────────── middlewares (una vez para toda la app) ──────────┐
petición ───▶ │ autenticación ─▶ sesión revocada ─▶ FallbackPolicy ─▶ permiso │ ───▶ endpoint v1
              │     401              401                401           403   │ ───▶ endpoint v2
              └────────────────────────────────────────────────────────────┘
                                        el endpoint solo tiene lógica
```

- `FallbackPolicy` exige sesión en todo. Lo público lo declara explícitamente (`.AllowAnonymous()`: login, salud, documentación).
- Los permisos por módulo los decide `PermisosModuloMiddleware` según ruta y método, antes del endpoint.
- Los errores de seguridad también salen en RFC 9457.
- Próximo paso: permisos declarativos en cada endpoint y matriz verificable ([isc-rps-backend#54](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/issues/54)), y luego Keycloak.
