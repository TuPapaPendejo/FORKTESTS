# Gamdl Lyrics Refresh

Herramienta para **actualizar las letras sincronizadas de archivos M4A descargados previamente con Gamdl 4.x**, sin volver a descargar el audio. Lee el identificador de catálogo del átomo MP4 `cnID`, consulta únicamente el recurso TTML de letras de Apple Music, incrusta LRC de línea sincronizada en el metadato `©lyr` y crea el TTML lateral si falta.

> **Seguridad por defecto:** la ejecución normal solo previsualiza. Para modificar archivos se requiere `--apply`. Los TTML existentes se conservan; para reemplazarlos se requiere `--overwrite-ttml`.

## Qué hace

1. Localiza archivos `.m4a` en una carpeta, con opción de incluir subcarpetas.
2. Lee `title_id` (`cnID`) mediante el lector MP4 nativo de Gamdl. Admite IDs mayores de 32 bits.
3. Reutiliza el TTML local cuando contiene sincronización por línea.
4. Cuando hace falta, obtiene el TTML con `MediaResolver.from_song(catalog_id)` y `Song.get_lyrics()`.
5. Convierte con `Lyrics.render(LyricsFormat.LRC)`, sin degradar texto plano a LRC falso.
6. Actualiza solo `Tags(lyrics=lrc)` con `Muxer.tag()` y crea el TTML lateral cuando no existe.

No llama a `Downloader.download()`, no solicita ni descarga flujos de audio y no ejecuta transcodificación. El contenedor MP4 puede modificarse para publicar el átomo de metadatos. No se reescribe intencionalmente el contenido de audio.

No intenta adivinar la pista por nombre, artista o álbum. Los M4A sin un `cnID` numérico legible se omiten.

## Requisitos

- Windows 10 IoT Enterprise LTSC 2021 x64 (objetivo principal).
- [uv](https://docs.astral.sh/uv/) en `PATH`.
- Python 3.14 administrado por uv (seleccionado por `.python-version`).
- Gamdl 4.x y sus dependencias nativas instaladas dentro del entorno del proyecto.
- Autenticación Apple Music configurada con Wrapper v2, Cookies Netscape o Media User Token.
- Conectividad a Apple Music.

Gamdl 4.x requiere Python 3.10 o posterior. El proyecto conserva el rango de compatibilidad `>=3.10,<3.15`, pero selecciona Python 3.14 como versión predeterminada mediante `.python-version`. GitHub Actions también valida Python 3.14 en Windows y Ubuntu. No se fuerza Python 3.13 ni se necesita instalarlo para este proyecto. El entorno local del proyecto es independiente de cualquier `uv tool install gamdl` existente.

### Python 3.14: Opción B. Mi recomendación: adaptar el proyecto a Python 3.14.

Esta es la configuración recomendada para este repositorio. El archivo `.python-version` selecciona Python 3.14 para `uv sync` y `uv run`; el workflow de CI usa esa misma versión para evitar diferencias entre el entorno local y la validación automática.

Si Python 3.14 ya está instalado y administrado por uv, no necesitas volver a instalarlo. En PowerShell ejecuta:

```powershell
uv python pin 3.14
uv sync --all-groups
uv run python --version
uv run gamdl --version
```

La restricción `requires-python = ">=3.10,<3.15"` se conserva para no limitar el paquete a una sola versión de Python. La versión fijada por el repositorio es 3.14; el rango de compatibilidad del paquete sigue siendo más amplio.

Para el flujo habitual no se requiere FFmpeg, FFprobe, Rust ni DRM. Si uv no consigue una rueda binaria y compila Gamdl desde fuentes, aplican los requisitos de compilación del propio Gamdl.

## Instalación en Windows

En PowerShell:

```powershell
git clone https://github.com/TuPapaPendejo/FORKTESTS.git
Set-Location FORKTESTS

uv python install 3.14
uv sync --all-groups

uv run gamdl --version
uv run gamdl config path
uv run gamdl-lyrics-refresh --help
```

La herramienta lee la configuración normal de Gamdl: `%USERPROFILE%\.gamdl\config.yml`, salvo que se haya definido `GAMDL_CONFIG`. Si todavía no configuraste la autenticación, ejecuta una sola vez:

```powershell
uv run gamdl auth
```

Selecciona el mismo método que utilizas habitualmente. No agregues tokens o cookies a este repositorio.

## Ejecución

La carpeta inicial predeterminada es `D:\Pruebas`. El primer comando consulta y previsualiza, pero no escribe:

```powershell
uv run gamdl-lyrics-refresh
```

Para elegir una carpeta en el explorador:

```powershell
uv run gamdl-lyrics-refresh --browse
```

O indica una ruta manualmente:

```powershell
uv run gamdl-lyrics-refresh --folder "D:\Pruebas" --limit 2
```

Después de revisar IDs y letras, aplica un lote pequeño:

```powershell
uv run gamdl-lyrics-refresh --folder "D:\Pruebas" --limit 2 --apply
```

Para procesar toda la carpeta de pruebas:

```powershell
uv run gamdl-lyrics-refresh --folder "D:\Pruebas" --apply
```

La biblioteca principal `D:\Música\Apple Music` no se toca salvo que la indiques explícitamente:

```powershell
uv run gamdl-lyrics-refresh --folder "D:\Música\Apple Music" --apply
```

### Opciones

| Opción | Función |
|---|---|
| `--folder PATH` | Carpeta a inspeccionar. Por defecto, `D:\Pruebas`. |
| `--browse` | Selector de carpetas de Windows. |
| `--config PATH` | Configuración YAML alternativa de Gamdl. |
| `--no-recursive` | No inspecciona subcarpetas. |
| `--apply` | Habilita las escrituras. Sin esta opción, preview. |
| `--overwrite-ttml` | Permite reemplazar sidecars TTML existentes. |
| `--limit N` | Limita el número de archivos procesados. |
| `--version`, `--help` | Versión y ayuda. |

## Política de archivos

| Caso | Resultado |
|---|---|
| Hay `cnID` y TTML sincronizado válido | Reutiliza el TTML local, genera LRC y actualiza `©lyr`. |
| Hay `cnID`, falta TTML | Consulta Apple; incrusta LRC y crea el sidecar TTML si Apple lo devuelve. |
| TTML existente inválido/no sincronizado | Lo conserva y trata de recuperar TTML nuevo para el LRC. No reemplaza el sidecar sin `--overwrite-ttml`. |
| Apple no devuelve letras | No modifica el M4A. |
| TTML sin timestamps de línea | Puede guardarse como TTML, pero no se incrusta como LRC sincronizado. |
| Falta `cnID` | Omite el archivo; no usa matching textual. |
| Falla una pista | Informa el error y continúa el lote. |

El LRC se almacena en el átomo de letras `©lyr`. La interpretación de sus marcas temporales depende del soporte del reproductor; conviene probar primero en el reproductor de destino.

El TTML lateral conserva el XML original devuelto por Apple/Gamdl, no se reconstruye desde LRC.

### Registro de errores por archivo

Cuando uno o más archivos terminan con estado `error`, la herramienta crea `gamdl-lyrics-refresh-errors.log` en la raíz de la carpeta seleccionada. Cada entrada incluye el estado, el detalle de la excepción y la **ruta absoluta completa** del M4A afectado. El archivo de log solo se crea si la ejecución contiene errores de procesamiento; si una ejecución posterior termina sin errores, se elimina el log anterior para que no se confunda con el resultado actual.

El registro incluye errores aislados por archivo, por ejemplo fallos al leer metadatos, escribir el TTML o actualizar el tag. Los estados de omisión previstos —como `missing_catalog_id`, `lyrics_unavailable` o `unsynchronized`— no se registran como errores. Los errores globales de autenticación o configuración ocurren antes del procesamiento por archivo, se muestran en la consola y terminan con código de salida `2`; los errores de archivo producen código de salida `1`. Si no hay errores por archivo, no se conserva ningún log de errores.

## Pruebas y documentación

Ejecuta:

```powershell
uv sync --all-groups
uv run pytest -q
```

La suite contiene pruebas offline del escaneo, IDs largos, reuso/creación de TTML, preview, sobrescritura y LRC sincronizado. El smoke test de contrato importa las interfaces reales de Gamdl; se omite localmente cuando Gamdl no está instalado. GitHub Actions lo ejecuta en Windows y Ubuntu instalando las dependencias reales.

La documentación técnica ampliada está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). El historial de cambios está en [CHANGELOG.md](CHANGELOG.md).

## Limitaciones y precauciones

- Esta primera versión procesa solo M4A; no MP3, MP4 genérico ni vídeo.
- No intenta recuperar el ID desde el título o el nombre de archivo.
- La disponibilidad de TTML, locale y sincronización depende de Apple Music y del storefront.
- `©lyr` puede contener timestamps LRC, pero no todos los reproductores muestran ese átomo como letras sincronizadas.
- No crea backup M4A automático. Haz una copia de las pistas de prueba antes de la primera ejecución con `--apply`.
- El escritor de etiquetas puede modificar la estructura del contenedor MP4, aunque no se solicita recodificación de audio.
