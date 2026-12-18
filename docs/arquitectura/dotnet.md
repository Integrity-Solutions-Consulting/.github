# Perfil .NET: `dotnet-vertical-hexagonal`

Concreción para .NET de la [arquitectura de los servicios](README.md). Perfil: [`arquitectura/perfiles/dotnet-vertical-hexagonal.yml`](../../arquitectura/perfiles/dotnet-vertical-hexagonal.yml). Primer repo que lo usa: `isc-rps-backend`.

## Estructura

```
<repo>/
├── src/
│   ├── <proyecto>.csproj           # un solo proyecto; namespace raíz con <RootNamespace>
│   ├── Program.cs
│   ├── Features/
│   │   └── <Slice>/
│   │       ├── Domain/             # entidades, errores, I<Entidad>Repository
│   │       ├── Application/
│   │       │   ├── Commands/       # <Accion>Command + <Accion>CommandHandler
│   │       │   ├── Queries/        # <Consulta>Query + <Consulta>QueryHandler (+ <…>Response)
│   │       │   ├── Validators/     # <Accion>Validator
│   │       │   └── Ports/          # I<Algo> hacia sistemas externos
│   │       ├── Infrastructure/
│   │       │   ├── Repositories/   # <Entidad>Repository
│   │       │   └── Gateways/       # adaptadores a sistemas externos del slice
│   │       ├── Presentation/
│   │       │   └── Rest/           # endpoints (Soap/ y Web/ si algún día hacen falta)
│   │       └── <Slice>Module.cs    # registra puertos → adaptadores y los endpoints
│   ├── Shared/ (Domain · Application · Presentation)
│   └── Infrastructure/             # transversal: Gateway (fachada YARP), Persistence, Integrations,
│                                   # Resilience, Observability, Extensions
└── tests/
    ├── Unit/ · Integration/ · Contract/
    ├── Architecture/               # reglas de dependencia (ArchUnitNET)
    └── Performance/jmeter/
```

Los namespaces siguen las carpetas: `<Raíz>.Features.<Slice>.<Capa>` (por ejemplo `Rps.Features.Auth.Domain`).

## Qué valida la estructura

- Existen `Features`, `Shared` e `Infrastructure` bajo la raíz.
- Cada slice tiene `Domain`, `Application`, `Infrastructure`, `Presentation` y `<Slice>Module.cs`, y ninguna otra carpeta.
- Subcarpetas permitidas: `Application/{Commands,Queries,Validators,Ports}`, `Infrastructure/{Repositories,Gateways}`, `Presentation/{Rest,Soap,Web}`.
- Nombres de archivo: `*Command.cs`/`*CommandHandler.cs` en `Commands`, `*Query.cs`/`*QueryHandler.cs`/`*Response.cs` en `Queries`, `*Validator.cs` en `Validators`, `I*.cs` en `Ports`, `*Repository.cs` en `Repositories`.
- `Shared` solo tiene `Domain`, `Application` y `Presentation`.

## Pruebas de dependencias (ArchUnitNET)

Proyecto `tests/Architecture` con xUnit y [ArchUnitNET](https://github.com/TNG/ArchUnitNET), referenciando el proyecto de `src/`. Cada regla de la [arquitectura](README.md#reglas-de-dependencia) es una prueba; por ejemplo:

```csharp
// Paquete TngTech.ArchUnitNET.xUnit
private static readonly ArchUnitNET.Domain.Architecture Arquitectura =
    new ArchLoader().LoadAssemblies(typeof(Program).Assembly).Build();

[Fact]
public void Domain_no_depende_de_otras_capas_ni_de_frameworks() =>
    Types().That().ResideInNamespaceMatching(@"^Rps\.Features\.\w+\.Domain(\.|$)")
        .Should().NotDependOnAny(Types().That()
            .ResideInNamespaceMatching(@"^Rps\.Features\.\w+\.(Application|Infrastructure|Presentation)(\.|$)")
            .Or().ResideInNamespaceMatching(@"^(Microsoft\.EntityFrameworkCore|Npgsql|Microsoft\.AspNetCore)(\.|$)"))
        .Because("el dominio es el núcleo")
        .WithoutRequiringPositiveResults() // después de Because
        .Check(Arquitectura);
```

- `WithoutRequiringPositiveResults()` permite que la regla pase mientras aún no hay clases en esa capa (por ejemplo, al crear el proyecto). Va después de `Because(...)`.
- `public partial class Program;` al final de `Program.cs` hace visible el ensamblado a las pruebas.
- Implementación completa de las seis reglas: [`isc-rps-backend/tests/Architecture/ReglasDeDependenciaTests.cs`](https://github.com/Integrity-Solutions-Consulting/isc-rps-backend/blob/release/tests/Architecture/ReglasDeDependenciaTests.cs). Se comprobaron añadiendo a propósito código que viola cada regla.
- En `.arquitectura.yml`, `pruebas_arquitectura: tests/Architecture` hace que el workflow las ejecute.

## Convivencia con código heredado

Si el repo tiene un proyecto heredado en la raíz (como `isc-rps-backend`), ese `.csproj` compila por defecto todos los `.cs` de sus subcarpetas. Hay que excluir el código nuevo y las pruebas:

```xml
<Compile Remove="src/**" />
<Content Remove="src/**" />
<None Remove="src/**" />
```
