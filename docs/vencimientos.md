# Recordatorio de vencimientos

Guía para adoptar el workflow reutilizable `vencimientos.yml`. Abre un issue cuando se acerca la caducidad de algo que hay que rotar o renovar: un token, una clave de API, un certificado.

**Es opcional.** Un repo lo usa solo si añade su archivo de vencimientos y el workflow que lo llama. Si un repo llama al reutilizable pero no tiene el archivo, el job termina bien y avisa con un mensaje; no crea nada.

## Cómo funciona

1. Cada día (o cuando se lanza a mano) el repo ejecuta el reutilizable. Si se ejecuta solo una vez por semana, el aviso llega entre 8 y 14 días antes y no justo a los 14; por eso se recomienda a diario.
2. Lee la lista de vencimientos de un archivo JSON del propio repo.
3. Para cada elemento que caduque en `dias_aviso` días o menos (14 por defecto), o que ya haya caducado, **crea un issue** en el mismo repo con la etiqueta `vencimiento`, asignado y mencionando a los responsables.
4. **No repite el aviso** para el mismo elemento y la misma fecha, esté el issue abierto o cerrado. Al renovar, se cambia la `fecha` en el archivo y el siguiente vencimiento avisará de nuevo.

Las **menciones a personas notifican**; las menciones a un equipo hechas por un bot no. Por eso se asigna y se menciona a usuarios concretos.

## Adoptarlo en un repositorio

**1. El archivo** `.github/vencimientos.json`, una lista:

```json
[
    {
        "id": "sonarqube-token",
        "nombre": "Token de análisis de SonarQube",
        "fecha": "2027-01-12",
        "responsables": ["usuario1", "usuario2"],
        "ticket": "Integrity-Solutions-Consulting/isc-infra#107",
        "pasos": "Crear otro token de proyecto en SonarQube, actualizar el secreto SONAR_TOKEN y revocar el anterior."
    }
]
```

| Campo          | Obligatorio | Qué es                                                                                          |
| -------------- | ----------- | ----------------------------------------------------------------------------------------------- |
| `id`           | Sí          | Identificador corto y estable del elemento (sin espacios).                                       |
| `nombre`       | Sí          | Cómo se llama en el aviso.                                                                       |
| `fecha`        | Sí          | Fecha de caducidad, `AAAA-MM-DD`.                                                                |
| `responsables` | No          | Usuarios de GitHub a los que se asigna y se menciona. Si falta, se usa la entrada `responsables`. |
| `ticket`       | No          | Ticket de seguimiento, que se cita en el aviso.                                                  |
| `pasos`        | No          | Texto con qué hacer; aparece en el aviso.                                                        |

**2. El workflow** `.github/workflows/vencimientos.yml`:

```yaml
name: Vencimientos
on:
    schedule:
        - cron: "0 14 * * *" # todos los días 14:00 UTC (09:00 en Ecuador)
    workflow_dispatch:
        inputs:
            simulacro:
                description: Solo mostrar qué se avisaría
                type: boolean
                default: true
            fecha_hoy:
                description: Fecha de prueba (AAAA-MM-DD)
                type: string
                default: ""

permissions:
    contents: read
    issues: write

jobs:
    vencimientos:
        uses: Integrity-Solutions-Consulting/.github/.github/workflows/vencimientos.yml@main
        with:
            responsables: usuario1
            simulacro: ${{ github.event_name == 'workflow_dispatch' && inputs.simulacro }}
            fecha_hoy: ${{ github.event_name == 'workflow_dispatch' && inputs.fecha_hoy || '' }}
```

## Entradas del reutilizable

| Entrada         | Por defecto                   | Qué hace                                                                       |
| --------------- | ----------------------------- | ------------------------------------------------------------------------------ |
| `archivo`       | `.github/vencimientos.json`   | Ruta del JSON dentro del repo que llama.                                        |
| `dias_aviso`    | `14`                          | Se avisa cuando faltan estos días o menos.                                      |
| `responsables`  | vacío                         | Usuarios (separados por comas) para los elementos que no traen los suyos.       |
| `simulacro`     | `false`                       | Solo muestra qué avisaría, sin crear issues.                                    |
| `fecha_hoy`     | vacío (usa la fecha real)     | Fecha que se toma como hoy, solo para probar.                                   |

## Probarlo sin esperar

Actions → **Vencimientos** → _Run workflow_, con `simulacro` activado y una `fecha_hoy` cercana a una caducidad (por ejemplo 10 días antes). El registro dice qué se avisaría y el resumen de la ejecución muestra una tabla. Con `simulacro` desactivado crea el issue de verdad; ciérralo después.

## Límites

-   El aviso es un **issue en el mismo repo**. Si el equipo trabaja los tickets en otro repo, hay que mirar también este, o enlazar con el campo `ticket`.
-   Los workflows programados de GitHub pueden retrasarse unos minutos, y se desactivan solos si el repo pasa mucho tiempo sin actividad: de vez en cuando conviene comprobar que sigue corriendo.
-   Solo avisa; no rota nada ni comprueba la fecha real de caducidad de la credencial. La fecha del archivo hay que mantenerla a mano.
