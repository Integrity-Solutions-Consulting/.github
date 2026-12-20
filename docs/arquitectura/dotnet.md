# Perfil .NET: `dotnet-vertical-hexagonal`

Concreción para .NET de la [arquitectura de los servicios](README.md). Perfil: [`arquitectura/perfiles/dotnet-vertical-hexagonal.yml`](../../arquitectura/perfiles/dotnet-vertical-hexagonal.yml). Primer repo que lo usa: `isc-rps-backend`.

Guías relacionadas:

- [Contrato de la API](dotnet-api.md): versión, `{ data, metadata }`, errores RFC 9457, FluentResults, FluentValidation, OpenAPI y Scalar.
- [Aspectos transversales](dotnet-transversal.md): salud, resiliencia y seguridad.
- [Migración Strangler Fig por versión](../migracion/strangler-fig.md): cómo convive con un legado.

## Estructura

**Un solo proyecto, plano.** El `.csproj` y `Program.cs` están en la raíz del repo y compilan todo lo que hay debajo, incluido `src/`. No hay un proyecto por capa ni una librería aparte: las capas son carpetas y las reglas entre ellas las comprueban las pruebas de arquitectura.

```
<repo>/
├── <producto>-backend.csproj       # el único proyecto de la app
├── Program.cs                      # solo llamadas a extensiones, anotadas
├── src/
│   ├── Features/
│   │   └── <Slice>/                # en inglés: Holidays, Payroll, Auth…
│   │       ├── Domain/             # entidades, errores, I<Entity>Repository
│   │       ├── Application/
│   │       │   ├── Commands/       # <Action>Command + <Action>CommandHandler
│   │       │   ├── Queries/        # <Query>Query + <Query>QueryHandler (+ <…>Response)
│   │       │   ├── Validators/     # <Action>CommandValidator (FluentValidation)
│   │       │   └── Ports/          # I<Something> hacia sistemas externos
│   │       ├── Infrastructure/
│   │       │   ├── Repositories/   # <Entity>Repository (EF Core)
│   │       │   └── Gateways/       # adaptadores a sistemas externos del slice
│   │       ├── Presentation/
│   │       │   └── Rest/           # <Slice>Endpoints (Soap/ y Web/ si algún día hacen falta)
│   │       └── <Slice>Module.cs    # registra puertos → adaptadores y publica los endpoints
│   ├── Shared/
│   │   ├── Domain/
│   │   ├── Application/            # Errors, IUnitOfWork, PagedResult, ValidationResultExtensions
│   │   └── Presentation/           # ApiResponse, ApiVersions, ResultHttpExtensions
│   └── Infrastructure/             # transversal
│       ├── Extensions/             # Add…/Use… que llama Program.cs
│       └── Persistence/            # AppDbContext + Configurations/
└── tests/
    ├── Unit/ · Integration/ · Contract/
    ├── Architecture/               # reglas de dependencia (ArchUnitNET)
    └── Performance/jmeter/
```

Namespaces: `<Producto>.<carpeta bajo src>`, por ejemplo `Rps.Features.Holidays.Application.Commands`. La carpeta `src` no forma parte del namespace.

## Nombres: el código en inglés

```
código (clases, métodos, variables, carpetas, namespaces, JSON v2) ─▶ inglés
comentarios, documentación, mensajes al usuario                    ─▶ español
contratos externos ya en español (columnas, JSON heredado)         ─▶ se mapean
```

```csharp
public sealed record HolidayResponse(Guid Id, DateOnly Date, string Name, DateTime CreatedAt);  // JSON: id, date…

builder.Property(holiday => holiday.Date).HasColumnName("fecha");   // la tabla sigue en español
```

Nada de spanglish (`CrearFeriadoHandler`, `GetFeriados`). Regla general en [CONVENCIONES §10](../CONVENCIONES.md#10-código-identificadores-en-inglés).

## Patrón de extensiones

`Program.cs` no configura nada directamente: llama a métodos de extensión de `src/Infrastructure/Extensions`, uno por aspecto, como recomienda la documentación de .NET para `IServiceCollection` y `WebApplication`.

```
Program.cs
 ├─ servicios                                         src/Infrastructure/Extensions/
 │   ├─ AddProblemDetailsConfig()                     ProblemDetailsExtensions
 │   ├─ AddHealthChecksConfig()                       HealthChecksExtensions
 │   ├─ AddResilienceConfig(configuration)            ResilienceExtensions
 │   ├─ AddVersioning()                               ApiVersioningExtensions  (+ OpenAPI)
 │   ├─ AddDatabase(configuration)                    DatabaseExtensions
 │   └─ AddFeatures(configuration)                    ServiceCollectionExtensions
 │        └─ Add<Slice>Services(...)  ← una línea por slice      (<Slice>Module)
 │
 └─ pipeline
     ├─ UseExceptionHandler() · UseStatusCodePages()
     ├─ UseApiDocumentation()                         OpenApiExtensions
     ├─ MapHealthEndpoints()                          HealthChecksExtensions
     ├─ UseResilience()                               ResilienceExtensions
     ├─ …autenticación, autorización, permisos…
     └─ UseMapEndpoints(legacy => …)                  WebApplicationExtensions
          └─ <Slice>Module.MapEndpoints(api)  ← una línea por slice
```

Cada slice se conecta en **dos líneas**: una en `AddFeatures` y otra en `UseMapEndpoints`. Así `Program.cs` muestra qué está migrado y en qué orden.

## Qué valida la estructura

- Existen `Features`, `Shared` e `Infrastructure` bajo la raíz.
- Cada slice tiene `Domain`, `Application`, `Infrastructure`, `Presentation` y `<Slice>Module.cs`, y ninguna otra carpeta.
- Subcarpetas permitidas: `Application/{Commands,Queries,Validators,Ports}`, `Infrastructure/{Repositories,Gateways}`, `Presentation/{Rest,Soap,Web}`.
- Nombres de archivo: `*Command.cs`/`*CommandHandler.cs` en `Commands`, `*Query.cs`/`*QueryHandler.cs`/`*Response.cs` en `Queries`, `*Validator.cs` en `Validators`, `I*.cs` en `Ports`, `*Repository.cs` en `Repositories`.
- `Shared` solo tiene `Domain`, `Application` y `Presentation`.

## Pruebas de dependencias (ArchUnitNET)

Proyecto `tests/Architecture` con xUnit y [ArchUnitNET](https://github.com/TNG/ArchUnitNET), que referencia el proyecto de la app. Ocho reglas, una prueba cada una:

| #   | Regla                                               | Por qué                                                            |
| --- | --------------------------------------------------- | ------------------------------------------------------------------ |
| 1   | `Domain` no depende de otras capas ni de frameworks | el núcleo no conoce casos de uso, adaptadores ni HTTP/BD           |
| 2   | `Application` depende solo de `Domain`              | habla con el exterior solo por puertos                             |
| 3   | `Presentation` no depende de `Infrastructure`       | llama a casos de uso, no a adaptadores                             |
| 4   | Solo `Infrastructure` usa la base de datos          | el acceso a datos es un adaptador de salida                        |
| 5   | `Shared` no depende de ningún slice                 | lo compartido no conoce funcionalidades concretas                  |
| 6   | Un slice no usa las capas internas de otro          | se piden cosas por caso de uso o por puerto                        |
| 7   | El código nuevo no depende del legado               | si lo usara, el legado nunca se podría borrar                      |
| 8   | Solo `Infrastructure` usa Polly / resiliencia       | la resiliencia es un aspecto; el caso de uso ve `UnavailableError` |

```csharp
// Paquete TngTech.ArchUnitNET.xUnit
private static readonly ArchUnitNET.Domain.Architecture Architecture =
    new ArchLoader().LoadAssemblies(typeof(Rps.Features.Holidays.HolidaysModule).Assembly).Build();

[Fact]
public void New_code_does_not_depend_on_legacy() =>
    Types().That().ResideInNamespaceMatching(@"^Rps(\.|$)")
        .Should().NotDependOnAny(Types().That().ResideInNamespaceMatching(@"^rps_backend(\.|$)"))
        .Because("si el código nuevo usa el legado, el legado nunca se podrá borrar")
        .WithoutRequiringPositiveResults()   // pasa aunque la capa aún esté vacía; va después de Because
        .Check(Architecture);
```

- Implementación completa: [`isc-rps-backend/tests/Architecture/DependencyRulesTests.cs`](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/blob/release/tests/Architecture/DependencyRulesTests.cs). Cada regla se comprobó añadiendo a propósito código que la viola.
- En `.arquitectura.yml`, `pruebas_arquitectura: tests/Architecture` hace que el workflow las ejecute.
- El `.csproj` de la app excluye `tests/**` (`<Compile Remove="tests/**/*.cs" />`, y `Content`/`None` con `tests/**`), porque compila todo lo que tiene debajo.

## Convivencia con código heredado

Cuando el proyecto ya existe (como `isc-rps-backend`), el código heredado se queda donde está y lo nuevo va en `src/`. El mismo proyecto compila los dos:

```
rps-backend.csproj
 ├─ Features/, Persistence/, …   legado   namespace rps_backend.*   no lo valida el perfil
 └─ src/                         nuevo    namespace Rps.*           lo valida el perfil
```

- **Dos `DbContext`, una base.** Cada uno carga solo sus configuraciones, filtradas por namespace. Si no, EF registra dos veces la misma tabla y la app no arranca:

  ```csharp
  // legado
  modelBuilder.ApplyConfigurationsFromAssembly(assembly, t => t.Namespace?.StartsWith("rps_backend") == true);
  // nuevo
  modelBuilder.HasDefaultSchema("rps");
  modelBuilder.ApplyConfigurationsFromAssembly(assembly, t => t.Namespace?.StartsWith("Rps.") == true);
  ```

- Las migraciones las sigue generando y aplicando el contexto heredado.
- Cómo se reparte el tráfico entre los dos: [migración por versión](../migracion/strangler-fig.md).
