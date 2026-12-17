# Gamdl M4A Metadata Utilities

Utilidades para completar letras sincronizadas, metadatos de catálogo y créditos de archivos M4A descargados previamente con Gamdl 4.x, sin volver a descargar ni recodificar el audio.

**Versión 3.0.1** · Python 3.14 recomendado · Windows 10 IoT Enterprise LTSC 2021 x64 como plataforma principal.

## Una sola herramienta para las dos tareas

La versión 3.0.0 incorporó **gamdl-metadata-refresh**, el punto de entrada recomendado para procesar ambas categorías de metadatos en una sola pasada. La versión 3.0.1 corrige el fallback regional de Credits ante HTTP 404.

| Comando | Responsabilidad |
|---|---|
| **gamdl-metadata-refresh** | Ejecuta letras sincronizadas y metadatos/créditos por pista en un solo recorrido de la carpeta. |
| **gamdl-lyrics-refresh** | CLI individual de letras; se conserva por compatibilidad. |
| **gamdl-credits-refresh** | CLI individual de metadatos y View Credits; se conserva por compatibilidad. |

La CLI unificada escanea la carpeta una sola vez, lee el cnID una vez por M4A válido y reutiliza el mismo ID en ambos motores. También reutiliza una única sesión autenticada de Apple Music. Los módulos especializados mantienen el análisis TTML/LRC, el mapeo de metadatos y sus escritores existentes.

## Requisitos

- Windows 10 IoT Enterprise LTSC 2021 x64 (plataforma principal); CI también valida Ubuntu.
- Git y uv.
- Python 3.14 recomendado. Compatibilidad declarada: >=3.10,<3.15.
- Gamdl 4.x y Mutagen, instalados como dependencias del entorno del proyecto.
- Configuración válida de Gamdl y autenticación mediante uno de sus métodos admitidos.
- Conectividad con los endpoints de catálogo y letras de Apple Music.

No se requiere FFmpeg, FFprobe, Rust, DRM ni una segunda descarga de las pistas para las operaciones normales.

## Instalación desde cero

Abre PowerShell:

~~~powershell
git clone https://github.com/TuPapaPendejo/FORKTESTS.git
Set-Location FORKTESTS

uv python pin 3.14
uv python list --only-installed

# Solo si no hay un Python 3.14 utilizable:
# uv python install 3.14

uv sync --all-groups
uv run python --version
uv run gamdl --version
uv run gamdl-metadata-refresh --version
uv run gamdl-metadata-refresh --help
~~~

### Si Python 3.14 ya está instalado fuera de uv

No instales otra copia. Selecciona el ejecutable existente:

~~~powershell
$Python314 = py -3.14 -c "import sys; print(sys.executable)"
uv python pin 3.14
uv sync --python "$Python314" --all-groups
~~~

Si el lanzador py no encuentra Python 3.14, usa la ruta completa a python.exe. uv python pin fija la versión del proyecto; no descarga por sí mismo el intérprete.

### Autenticación

Se reutiliza la configuración habitual de Gamdl (%USERPROFILE%\.gamdl\config.yml, salvo que se haya definido GAMDL_CONFIG). Si aún no está configurada:

~~~powershell
uv run gamdl auth
~~~

No introduzcas cookies, tokens ni claves en los argumentos ni los publiques en el repositorio.

## Primera ejecución: carpeta de pruebas

Empieza con copias de M4A en D:\Pruebas. La biblioteca principal D:\Música\Apple Music no se modifica salvo que la selecciones explícitamente.

### 1. Preview de dos pistas

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --limit 2
~~~

Preview recupera los datos necesarios para preparar ambos resultados, pero no escribe metadatos ni crea/reemplaza TTML. Revisa por separado los resultados de Lyrics y Credits.

### 2. Aplicar a las dos pistas

Después de revisar el preview y respaldar los archivos:

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --limit 2 --apply
~~~

### 3. Procesar el resto de la carpeta

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --apply
~~~

No es necesario ejecutar primero Lyrics Refresh y después Credits Refresh.

### Sobrescritura controlada

Las opciones son independientes:

- **--overwrite-ttml** permite reemplazar un sidecar TTML existente.
- **--overwrite-existing** permite reemplazar los átomos de catálogo/créditos que Apple devuelva; exige --apply.

Ejemplo para autorizar expresamente ambas sobrescrituras:

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --limit 2 --apply --overwrite-ttml --overwrite-existing
~~~

No uses opciones de sobrescritura en la biblioteca principal antes de validar los resultados sobre copias de prueba.

## Opciones de la CLI unificada

| Opción | Función |
|---|---|
| --folder PATH | Carpeta que se escaneará. Predeterminado: D:\Pruebas. |
| --browse | Abre el selector gráfico de carpeta. |
| --config PATH | Ruta alternativa al YAML de Gamdl. |
| --no-recursive | No incluye subcarpetas. |
| --limit N | Procesa como máximo N archivos M4A. |
| --apply | Habilita las escrituras. Sin esta opción se ejecuta preview. |
| --overwrite-ttml | Autoriza reemplazar sidecars TTML existentes. |
| --overwrite-existing | Autoriza reemplazar átomos de metadatos/créditos existentes; requiere --apply. |
| --version, --help | Muestra la versión o la ayuda. |

Consulta siempre la ayuda de la versión instalada:

~~~powershell
uv run gamdl-metadata-refresh --help
~~~

## Uso de las CLI individuales

Los dos comandos anteriores se mantienen para automatizaciones o flujos que requieran ejecutar solo una operación:

~~~powershell
uv run gamdl-lyrics-refresh --folder "D:\Pruebas" --limit 2
uv run gamdl-credits-refresh --folder "D:\Pruebas" --limit 2
~~~

## Comportamiento y límites operativos

- Ambas operaciones identifican la canción mediante el ID de catálogo MP4 cnID; no se deducen coincidencias por título o artista.
- Credits consulta primero el catálogo `us`/`en-US`. Si la canción no está disponible allí, prueba el storefront detectado/configurado por Gamdl y el mecanismo Apple `filter[equivalents]` para localizar el recurso regional equivalente.
- El ISRC no sustituye al `cnID` como identificador primario: puede devolver varios recursos para una misma grabación. El fallback usa equivalencias de catálogo y conserva el `cnID` original del M4A.
- Un 404 al consultar datos complementarios del álbum no cancela los metadatos válidos de la canción.
- Se escanea el directorio una vez y se comparte el ID leído entre ambos motores.
- La ejecución unificada crea una sola sesión autenticada de Apple Music.
- Gamdl escribe únicamente el átomo ©lyr y el posible sidecar TTML; Mutagen actualiza selectivamente los átomos de catálogo/créditos.
- No se solicita el stream de audio, no se ejecuta DRM y no se recodifican muestras.
- Preview no escribe archivos, pero sí requiere autenticación y conectividad para consultar los datos.
- El procesamiento es secuencial. Un error de una operación no impide intentar la otra.
- Las dos escrituras no forman una transacción atómica conjunta: puede completarse Lyrics y fallar Credits, o viceversa. Ambos resultados se muestran por separado.
- No se crean backups automáticos. Haz copias antes de ejecutar --apply.
- Apple no expone todos los roles de créditos en todas las pistas; la relación detallada credits no es una API pública estable.
- El soporte de LRC incrustado en ©lyr depende del reproductor.

## Documentación

| Documento | Contenido |
|---|---|
| [docs/UNIFIED-CLI.md](docs/UNIFIED-CLI.md) | Guía operativa de la CLI unificada, prerrequisitos, flujo, opciones, resultados y migración. |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Diseño técnico, adaptadores Gamdl, escritores, arquitectura y pruebas. |
| [docs/CREDITS.md](docs/CREDITS.md) | API de catálogo, storefront/locale, sanitización JSON, mapeo de átomos y limitaciones. |
| [docs/UNINSTALL.md](docs/UNINSTALL.md) | Desinstalación sin borrar Python, uv, Gamdl global, credenciales ni música. |
| [CHANGELOG.md](CHANGELOG.md) | Historial de cambios. |

## Pruebas y construcción

~~~powershell
uv sync --all-groups
uv run pytest -q
uv run gamdl-metadata-refresh --version
uv run gamdl-metadata-refresh --help
uv run gamdl-lyrics-refresh --version
uv run gamdl-credits-refresh --version
uv build
~~~

GitHub Actions ejecuta la suite de pruebas, los smoke tests de las tres CLI y la construcción de los artefactos en Windows y Ubuntu con Python 3.14. Las pruebas automáticas son offline; la consulta autenticada en vivo depende de la configuración de Apple Music del usuario y debe validarse con un lote pequeño.

## Desinstalación

Consulta [docs/UNINSTALL.md](docs/UNINSTALL.md). Eliminar el clon y su entorno virtual no desinstala uv, Python ni Gamdl instalado globalmente, y tampoco revierte los metadatos ya escritos en los M4A.
