# .NET: contrato de la API

Cómo responde una API .NET de la organización: versión, formato de éxito, formato de error, cómo llegan los errores desde los casos de uso y cómo se documenta. Complementa el [perfil .NET](dotnet.md). Implementación de referencia: `isc-rps-backend`, `src/Shared` y `src/Infrastructure/Extensions`.

## Recorrido de una petición

```
POST /api/feriados   x-api-version: 2   { "date": "2027-01-01", "name": "Año Nuevo" }
   │
   ▼
Presentation/Rest      HolidaysEndpoints        recibe el comando, llama al handler
   │
   ▼
Application/Commands   CreateHolidayCommandHandler
   │  1. FluentValidation ──✗──▶ Result.Fail(ValidationError × n)
   │  2. regla de negocio ──✗──▶ Result.Fail(ConflictError)
   │  3. guarda (IUnitOfWork)
   ▼
Result<HolidayResponse>
   │
   ▼
Shared/Presentation    ResultHttpExtensions
   ├─ éxito ─▶ 201  { "data": {...}, "metadata": {...} }          application/json
   └─ fallo ─▶ 400 / 404 / 409 / 503  ProblemDetails (RFC 9457)   application/problem+json
```

El handler **no conoce HTTP**: devuelve un `Result`. Solo `Presentation` decide el código HTTP.

## Versión: cabecera `x-api-version`

| Petición                    | Responde                    |
| --------------------------- | --------------------------- |
| sin cabecera                | v1 (legado)                 |
| `x-api-version: 1`          | v1 (legado)                 |
| `x-api-version: 2`          | v2 (código nuevo en `src/`) |
| `x-api-version: 3` (u otra) | 400 `UnsupportedApiVersion` |

Toda respuesta lleva `api-supported-versions: 1, 2`. Configuración en `AddVersioning()` (paquete `Asp.Versioning.Http`): `HeaderApiVersionReader("x-api-version")`, `DefaultApiVersion = 1`, `AssumeDefaultVersionWhenUnspecified = true`. Las razones y el ciclo de vida están en la [guía de migración](../migracion/strangler-fig.md).

## Éxito: envoltorio `{ data, metadata }`

Mismo formato que `isc-tmr-backend`:

```json
{
  "data": {
    "id": "0f9c…",
    "date": "2027-01-01",
    "name": "Año Nuevo",
    "createdAt": "2026-12-19T15:02:11Z"
  },
  "metadata": {
    "message": "Feriado creado correctamente.",
    "status": 201
  }
}
```

Listas paginadas: `metadata.pagination` con `page`, `take`, `count`, `total`, `hasPreviousPage`, `hasNextPage`.

| Método de `ResultHttpExtensions`  | HTTP                          |
| --------------------------------- | ----------------------------- |
| `ToOkResponse(message)`           | 200 + envoltorio              |
| `ToCreatedResponse(message, loc)` | 201 + `Location` + envoltorio |
| `ToPagedResponse(message, page)`  | 200 + envoltorio + paginación |
| `ToNoContentResponse()`           | 204 sin cuerpo                |

JSON de la v2 en **inglés y camelCase**. Si un contrato externo exige nombres en español, se mapea con `[JsonPropertyName]`; el código sigue en inglés.

## Error: ProblemDetails (RFC 9457)

Todos los errores, de v1 y de v2, incluidos 401, 403, 404 de ruta y 500, salen como [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) con `Content-Type: application/problem+json`. Es lo mismo que `ProblemDetail` en Spring Boot 3.

```json
{
  "type": "https://tools.ietf.org/html/rfc9110#section-15.5.1",
  "title": "La solicitud tiene datos no válidos.",
  "status": 400,
  "errors": {
    "date": ["La fecha es obligatoria."],
    "name": ["El nombre es obligatorio."]
  },
  "code": "Holidays.DateRequired",
  "instance": "/api/feriados",
  "method": "POST",
  "traceId": "00-4bf92f…-01",
  "timestamp": "2026-12-19T15:04:40.1234567Z"
}
```

| Campo                            | Origen                                                |
| -------------------------------- | ----------------------------------------------------- |
| `type`, `title`, `status`        | estándar RFC 9457                                     |
| `errors`                         | solo en 400: mensajes agrupados por campo JSON        |
| `code`                           | código estable del error de negocio, para el frontend |
| `instance`                       | ruta de la petición (`AddProblemDetailsConfig`)       |
| `method`, `traceId`, `timestamp` | extensiones comunes (`AddProblemDetailsConfig`)       |

Piezas en el pipeline:

```
AddProblemDetailsConfig()   formato y extensiones comunes
UseExceptionHandler()       excepción no controlada ─▶ 500 sin detalles internos
UseStatusCodePages()        401/403/404 sin cuerpo  ─▶ ProblemDetails
TypedResults.Problem(...)   errores propios (por ejemplo el 409 de concurrencia del legado)
```

## Errores de negocio: FluentResults

Los casos de uso devuelven `Result<T>` ([FluentResults](https://github.com/altmann/FluentResults)) con errores tipados de `Shared/Application/Errors.cs`. No lanzan excepciones para casos esperados.

| Error              | HTTP | Ejemplo                                      |
| ------------------ | ---- | -------------------------------------------- |
| `ValidationError`  | 400  | `Holidays.DateRequired` en el campo `date`   |
| `NotFoundError`    | 404  | el feriado no existe                         |
| `ConflictError`    | 409  | `Holidays.DuplicateDate`                     |
| `UnavailableError` | 503  | `Holidays.ProviderUnavailable`               |
| cualquier otro     | 500  | sin mensaje: no se exponen detalles internos |

```csharp
if (await repository.ExistsOnDateAsync(date, cancellationToken))
    return Result.Fail(new ConflictError("Holidays.DuplicateDate", $"Ya existe un feriado el {date:yyyy-MM-dd}."));
```

Por qué FluentResults y no un `Result` propio: los errores son composables (varios a la vez, con metadatos y causas), tiene utilidades probadas (`Bind`, `Map`, `Merge`) y nadie tiene que mantenerlo. Los tipos de error sí son propios, porque son los que deciden el HTTP.

## Validación: FluentValidation

Las reglas de entrada viven en `Application/Validators` ([FluentValidation](https://docs.fluentvalidation.net/)), una clase por comando, y el handler las ejecuta antes de la lógica:

```
CreateHolidayCommand ─▶ CreateHolidayCommandValidator ─▶ ValidationResult
                                                             │ ToFailedResult()
                                                             ▼
                                         Result.Fail(ValidationError × n) ─▶ 400 con todos los campos
```

- **Todos los errores a la vez:** `{}` devuelve `date` y `name` en la misma respuesta.
- **Código estable por regla:** `.WithErrorCode("Holidays.DateRequired")`.
- **`When` solo para la regla actual:** `.When(cond, ApplyConditionTo.CurrentValidator)`; sin ese argumento la condición también desactiva las reglas anteriores de la cadena y un campo ausente no se informa.
- El campo se pasa a camelCase para que coincida con el JSON.

## Documentación: OpenAPI por versión y Scalar

```
AddVersioning()          AddApiVersioning().AddApiExplorer("'v'V").AddOpenApi()
      │
UseApiDocumentation()    solo en Development
      ├─ /openapi/v1.json   legado
      ├─ /openapi/v2.json   código nuevo
      └─ /docs              Scalar con los dos documentos (Docs:ScalarRoute)
```

- Paquetes: `Asp.Versioning.OpenApi` (un documento por versión, con la cabecera `x-api-version` descrita) y `Scalar.AspNetCore`.
- La documentación y los health checks llevan `.AllowAnonymous()`, porque la API exige login en todo (`FallbackPolicy`).
- Cada endpoint declara lo que devuelve: `.Produces<ApiResponse<T>>(201)`, `.ProducesProblem(409)`. Los errores comunes a toda la v2 (400, 401, 403, 500) se declaran una vez en el grupo (`MapCurrentVersion`).
- Solo documentan: no cambian el comportamiento.
