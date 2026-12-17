# Gamdl M4A Metadata Utilities

Conjunto de herramientas para completar metadatos de archivos M4A descargados previamente con **Gamdl 4.x**, sin volver a descargar ni recodificar el audio.

**Versión de la distribución: 2.0.0** · Python 3.14 recomendado · Windows 10 IoT Enterprise LTSC 2021 x64 como plataforma principal.

## Herramientas incluidas

| Comando | Responsabilidad | Qué modifica |
|---|---|---|
| `gamdl-lyrics-refresh` | Recuperar letras TTML y añadir LRC sincronizado | Átomo `©lyr` y sidecar `.ttml` cuando corresponde |
| `gamdl-credits-refresh` | Completar metadatos del catálogo y créditos de View Credits | Solo átomos MP4/QuickTime identificados en la documentación |

Las dos herramientas son independientes: pueden ejecutarse por separado, usan el mismo entorno `uv` y comparten la configuración/autenticación de Gamdl. Una no necesita ejecutarse para que funcione la otra.

## Requisitos

- Windows 10 IoT Enterprise LTSC 2021 x64 (objetivo principal); CI también valida Ubuntu.
- Git y [uv](https://docs.astral.sh/uv/).
- Python 3.14 recomendado. El proyecto declara compatibilidad `>=3.10,<3.15`.
- Gamdl 4.x instalado como dependencia del entorno del proyecto.
- Cuenta/configuración Apple Music válida y uno de los métodos de autenticación compatibles con Gamdl.
- Conectividad con los endpoints de Apple Music.

No se requiere FFmpeg, FFprobe, Rust, DRM ni una segunda descarga de las pistas para las operaciones normales.

## Instalación desde cero

Abre PowerShell:

```powershell
git clone https://github.com/TuPapaPendejo/FORKTESTS.git
Set-Location FORKTESTS

# Fija Python 3.14 para este proyecto.
uv python pin 3.14

# Si Python 3.14 ya está administrado por uv, no necesitas instalarlo.
uv python list --only-installed

# Si no hay un intérprete 3.14 utilizable:
# uv python install 3.14

uv sync --all-groups
uv run python --version
uv run gamdl --version
uv run gamdl-lyrics-refresh --version
uv run gamdl-credits-refresh --version
```

### Si Python 3.14 ya está instalado fuera de uv

No instales otra copia. Selecciona el ejecutable existente:

```powershell
$Python314 = py -3.14 -c "import sys; print(sys.executable)"
uv python pin 3.14
uv sync --python "$Python314" --all-groups
```

Si el lanzador `py` no encuentra Python 3.14, utiliza la ruta completa a `python.exe`. `uv python pin` fija la versión del proyecto; no descarga por sí mismo el intérprete.

### Autenticación

La aplicación reutiliza la configuración habitual de Gamdl (`%USERPROFILE%\.gamdl\config.yml`, salvo que se haya definido `GAMDL_CONFIG`). Si aún no está configurada, ejecuta:

```powershell
uv run gamdl auth
```

No introduzcas cookies, tokens ni claves en los argumentos de los comandos ni los publiques en el repositorio.

## Primer uso: carpeta de pruebas

La ruta de trabajo recomendada es `D:\Pruebas`. La biblioteca principal `D:\Música\Apple Music` no se modifica salvo que la selecciones explícitamente.

### 1. Actualizar créditos y metadatos

La vista previa es el comportamiento predeterminado:

```powershell
uv run gamdl-credits-refresh --folder "D:\Pruebas" --limit 2
```

Después de revisar los átomos propuestos y hacer una copia de seguridad:

```powershell
uv run gamdl-credits-refresh --folder "D:\Pruebas" --limit 2 --apply
```

Para procesar el lote completo:

```powershell
uv run gamdl-credits-refresh --folder "D:\Pruebas" --apply
```

No utilices `--overwrite-existing` en la primera pasada. Consulta [docs/CREDITS.md](docs/CREDITS.md) para el alcance de los campos, el mapeo de átomos, la sanitización, la API y todas las opciones.

### 2. Actualizar letras sincronizadas

Vista previa:

```powershell
uv run gamdl-lyrics-refresh --folder "D:\Pruebas" --limit 2
```

Aplicar cambios:

```powershell
uv run gamdl-lyrics-refresh --folder "D:\Pruebas" --limit 2 --apply
```

Para reemplazar un sidecar TTML existente se requiere la opción explícita `--overwrite-ttml`. Consulta [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) y el apartado de letras de este README.

## Opciones de las CLI

Consulta siempre la ayuda de la versión instalada:

```powershell
uv run gamdl-credits-refresh --help
uv run gamdl-lyrics-refresh --help
```

Opciones comunes: `--folder`, `--browse`, `--config`, `--no-recursive`, `--limit`, `--apply`, `--version` y `--help`.

Opciones específicas:
- Credits Refresh: `--overwrite-existing` permite reemplazar valores existentes para los campos que Apple devuelva; requiere `--apply`.
- Lyrics Refresh: `--overwrite-ttml` permite reemplazar un sidecar TTML existente; requiere `--apply`.

## Garantías y límites operativos

- Ambas herramientas identifican canciones mediante el ID de catálogo MP4 `cnID`; no adivinan coincidencias por título/artista.
- Ninguna solicita el stream de audio, ejecuta DRM ni recodifica audio.
- Preview no escribe archivos.
- El procesamiento es secuencial y los errores de una pista no detienen el lote completo.
- No se crean backups automáticos. Haz copias antes de usar `--apply`.
- Credits Refresh solicita los créditos que Apple exponga. La relación detallada de créditos no es una API pública estable y no todas las canciones tienen todos los roles disponibles.
- Los reproductores pueden interpretar de manera distinta las letras LRC almacenadas en `©lyr`.

## Arquitectura y documentación

| Documento | Contenido |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Diseño global, componentes, interfaces Gamdl, flujos y pruebas |
| [docs/CREDITS.md](docs/CREDITS.md) | Instalación, opciones, storefront/locale, API, JSON, mapeo de átomos, escritura y limitaciones de Credits Refresh |
| [docs/UNINSTALL.md](docs/UNINSTALL.md) | Desinstalación completa sin borrar Python, uv, Gamdl global ni música |
| [CHANGELOG.md](CHANGELOG.md) | Historial de versiones y cambios |

## Pruebas y construcción

```powershell
uv sync --all-groups
uv run pytest -q
uv build
```

GitHub Actions ejecuta pruebas y smoke tests de ambas CLI en Windows y Ubuntu con Python 3.14. La suite unitaria es offline; las consultas autenticadas a Apple Music requieren credenciales válidas y se validan manualmente con una carpeta de prueba.

## Desinstalación

Consulta [docs/UNINSTALL.md](docs/UNINSTALL.md). La eliminación del clon y su entorno virtual no desinstala uv, Python, Gamdl instalado globalmente ni borra los metadatos ya escritos en los M4A.
