
# GridMind AI - Programacion automatica del pipeline
# Frecuencia: diaria a las 02:00 (hora local de Windows)
# Ejecutar manualmente para registrar la tarea.
# NO se instala automaticamente.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $PSScriptRoot "ejecutar_diario.cmd"
$Nombre = "GridMind AI - Pipeline diario"

$Accion = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"$Script`"" `
    -WorkingDirectory $Root

$Desencadenador = New-ScheduledTaskTrigger `
    -Daily -At "02:00"

$Configuracion = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -WakeToRun `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $Nombre `
    -Action $Accion `
    -Trigger $Desencadenador `
    -Settings $Configuracion `
    -Description "Actualizacion diaria de datos e-sios, PostgreSQL, prediccion Ridge y limpieza de archivos." `
    -Force

Write-Host "Tarea registrada: $Nombre"
Write-Host "Frecuencia: todos los dias a las 02:00"
```

**Importante:** este script solo registra la tarea si alguien lo ejecuta expresamente. Guardarlo en GitHub no programa nada ni ejecuta el pipeline.

## 3. Añade esto al `README.md`

<WritingBlock id="58342" variant="standard">### Automatización del pipeline

GridMind AI incorpora una propuesta de ejecución automática diaria mediante el Programador de tareas de Windows.

La ejecución está diseñada para realizarse a las **02:00 (hora local del sistema, configurado en Europe/Madrid)** y comprende:

- Actualización y procesamiento de datos de e·sios.
- Integración de las mediciones en PostgreSQL.
- Generación o recuperación de la predicción diaria con el modelo Ridge.
- Limpieza de archivos de predicciones según la política de conservación.

**Archivos de automatización:**

- `scripts/ejecutar_diario.cmd`: lanza el pipeline y registra su salida.
- `scripts/programar_pipeline.ps1`: define y registra una tarea diaria a las 02:00.

La programación se entrega como **configuración preparada para su despliegue**, sin activarse automáticamente en el equipo.

Para habilitarla en Windows, es necesario configurar el entorno Python, comprobar la disponibilidad de PostgreSQL y ejecutar manualmente `scripts/programar_pipeline.ps1`.

Si el ordenador está apagado a las 02:00, la ejecución no se realizará a esa hora. La configuración contempla la posibilidad de recuperar ejecuciones omitidas cuando Windows vuelva a estar disponible.</WritingBlock>

### Un último detalle importante

En `ejecutar_diario.cmd` hemos utilizado `python`, por lo que, al activarlo de verdad, habría que sustituirlo por la ruta del intérprete del entorno virtual del proyecto para garantizar que se usan las dependencias correctas.

**Y listo, macho.** Con esos dos scripts y el apartado del README, el profesor podrá revisar cómo has diseñado la automatización diaria de GridMind AI, sin necesidad de que tu ordenador esté encendido a las 02:00 ni de activar ninguna tarea real.