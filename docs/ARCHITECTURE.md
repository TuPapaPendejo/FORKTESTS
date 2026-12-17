# Diseño técnico — Gamdl M4A Metadata Utilities

## 1. Objetivo y límites de la primera entrega

El objetivo de la versión estable 1.0.0 es completar metadatos de letras de canciones ya descargadas, sin volver a recuperar segmentos ni solicitar el stream de audio. El programa procesa archivos `.m4a` existentes y se basa exclusivamente en los identificadores de catálogo guardados en los metadatos MP4.

El alcance se limita a:

- Leer el ID de canción de cada M4A.
- Recuperar TTML de Apple Music, o reutilizar TTML lateral si ya es válido y sincronizado.
- Renderizar LRC estándar con marcas de tiempo por línea.
- Escribir el campo de letras del MP4.
- Conservar el TTML fuente como archivo lateral cuando falta.

No descarga pistas, no intenta DRM, no recupera artwork ni reemplaza los demás tags.

## 2. Interfaces de Gamdl utilizadas

El análisis se realizó sobre la rama estable de Gamdl 4.x, rama upstream `4.0`, cuyo `pyproject.toml` declara Gamdl 4.1.3 y Python >=3.10.

Referencias de código upstream:

- [README — Python API](https://github.com/glomatico/gamdl/blob/4.0/README.md#python-api)
- [MediaResolver](https://github.com/glomatico/gamdl/blob/4.0/src/gamdl/media/resolver.py)
- [Song.get_lyrics](https://github.com/glomatico/gamdl/blob/4.0/src/gamdl/media/song/media.py)
- [Lyrics / render](https://github.com/glomatico/gamdl/blob/4.0/src/gamdl/media/song/lyrics.py)
- [Muxer.tag](https://github.com/glomatico/gamdl/blob/4.0/src/gamdl/muxer/muxer.py)
- [Native MP4 tag reader and cnID](https://github.com/glomatico/gamdl/blob/4.0/native/src/tags.rs)
- [Gamdl auth config models](https://github.com/glomatico/gamdl/blob/4.0/src/gamdl/cli/config/models.py)

### 2.1 Recuperación de letras, no de audio

El API documentado permite crear un cliente Apple Music autenticado, un `MediaResolver` y un `Song` perezoso:

```python
api = await AppleMusicApi.from_cookies("cookies.txt")
resolver = MediaResolver(api)

async for song in resolver.from_song("CATALOG_ID"):
    lyrics = await song.get_lyrics()
```

`MediaResolver.from_song()` no carga un stream. `Song.get_lyrics()` consulta el endpoint de letras del catálogo y obtiene TTML. Su implementación no llama a `get_stream()`, a `SongStreamResolver`, a `Downloader.download()` ni a `Streamer`.

El endpoint puede devolver 404 o un recurso vacío para canciones sin letras. El objeto `Song` devuelve `None` en esos casos conocidos; fallos de autenticación, transporte o límite de solicitudes siguen propagándose.

### 2.2 Identificador guardado en el M4A

Gamdl representa el ID de catálogo mediante `Tags.title_id`, que su código nativo vincula al átomo MP4 `cnID`. La aplicación usa:

```python
metadata = _native.read_mp4_organize_tags(str(path))
catalog_id = metadata.get("title_id")
```

El lector nativo admite identificadores mayores de 32 bits. Se normaliza el ID a decimal positivo. Si no se puede leer, el archivo se omite; nunca se adivina el ID mediante nombre, álbum o artista.

Existe una función nativa auxiliar `read_mp4_title_id` en algunas compilaciones. Se usa solo como fallback si el lector extendido falla.

### 2.3 Conversión TTML a LRC estricto

Gamdl proporciona `Lyrics.from_ttml()`, `Lyrics.is_synced`, `Lyrics.to_ttml()` y `Lyrics.render(LyricsFormat.LRC)`.

La aplicación exige marcas de tiempo por línea antes de incrustar LRC. No utiliza `render(..., embedded=True)`, ya que esa modalidad permite fallback a LRC sencillo o texto dependiendo de la sincronización; para esta tarea es preferible omitir letras no sincronizadas antes que dar una falsa impresión de sincronización.

El sidecar se escribe desde `Lyrics.to_ttml()`, que conserva el XML original. No se genera TTML a partir de LRC.

### 2.4 Escritura exclusiva del campo de letras

Gamdl ofrece `Muxer.tag(path, tags=...)`. La llamada queda restringida a:

```python
Muxer().tag(path, tags=Tags(lyrics=lrc))
```

Los demás campos del dataclass permanecen `None`; el contrato del muxer preserva los átomos de los campos no suministrados. No se llama a `Muxer.remux()` ni `Muxer.mux()`.

La escritura de etiquetas puede modificar la estructura de metadatos del contenedor MP4. No solicita ni transcodifica muestras de audio. Debido a las diferencias entre reproductores, el soporte de `©lyr` con timestamps debe validarse en el reproductor de destino.

## 3. Componentes

```text
src/gamdl_lyrics_refresh/
├── __init__.py
├── __main__.py
├── auth.py
├── cli.py
├── core.py
└── gamdl_adapter.py

tests/
├── test_core.py
├── test_cli.py
└── test_gamdl_contract.py

.github/workflows/tests.yml
```

- `auth.py`: lee el YAML de Gamdl y crea `AppleMusicApi` con cookies, Wrapper v2 o Media User Token. Los secretos no se imprimen ni se serializan.
- `gamdl_adapter.py`: adapta `MediaResolver`/`Song.get_lyrics()` y `Muxer.tag()`.
- `core.py`: descubrimiento M4A, lectura de IDs, reglas TTML/LRC, escrituras atómicas y manejo por archivo.
- `cli.py`: argumentos, selector de carpeta, ejecución async y resumen.
- `tests/test_core.py`: pruebas deterministas con dependencias falsas.
- `tests/test_cli.py`: pruebas de creación, contenido y limpieza del log por archivo.
- `tests/test_gamdl_contract.py`: smoke test de los imports y métodos upstream.

## 4. Flujo de procesamiento

1. La CLI valida el directorio.
2. Se enumeran archivos `.m4a` y se ordenan por ruta.
3. Por pista, se lee `title_id`/ `cnID`.
4. Si falta ID, se informa `missing_catalog_id`.
5. Si existe TTML lateral válido y sincronizado, se parsea y se reutiliza.
6. Si no existe TTML utilizable, se solicita `Song.get_lyrics()` mediante el adaptador.
7. Se obtiene el XML original con `to_ttml()`; se crea el sidecar solo si falta, salvo reemplazo explícito.
8. Se verifica `is_synced`; se convierte a LRC estricto.
9. Sin `--apply`, se devuelve `planned`, sin escrituras.
10. Con `--apply`, se llama a `Muxer.tag()` con el campo `lyrics` únicamente.
11. Los errores de cada pista se aíslan y el lote continúa.
12. Al terminar, la CLI escribe un log únicamente para resultados con estado `error`, incluyendo la ruta absoluta de cada M4A afectado.

## 5. Política de escritura

- Preview es el modo predeterminado.
- `--apply` habilita la actualización del M4A y creación de TTML.
- El sidecar TTML existente no se sobrescribe por defecto, incluso si no puede parsearse.
- `--overwrite-ttml` permite reemplazar el sidecar con el XML descargado en esa ejecución.
- El TTML faltante se escribe en temporal en el mismo directorio y se publica sin reemplazo accidental; para reemplazo explícito se usa `os.replace()`.
- La actualización del M4A es in-place y no crea copia de seguridad automática.

Antes de usar sobre una biblioteca de gran tamaño, se recomienda hacer backup/copia de prueba y ejecutar `--limit 2` para revisar el reproductor de destino.

## 6. Autenticación y configuración

Se respeta `GAMDL_CONFIG` y, de lo contrario, `gamdl.cli.config.models.config_path()`. No se crean archivos paralelos de credenciales.

Métodos admitidos:

- `cookies`: archivo Netscape con `media-user-token`.
- `wrapper`: Wrapper v2 local.
- `media-user-token`: token almacenado en la configuración de Gamdl.

La clave privada de Wrapper debe permanecer accesible solo desde el equipo local. No debe exponerse a redes no confiables. Esta herramienta nunca requiere ingresar contraseña de Apple en sus propios argumentos.

## 7. uv y versiones

`pyproject.toml` declara:

- Python `>=3.10,<3.15`.
- `gamdl>=4.1.3,<5.0`.
- `pytest` en el grupo de desarrollo.
- Punto de entrada `gamdl-lyrics-refresh`.

`.python-version` selecciona Python 3.14 y GitHub Actions valida esa misma versión en Windows y Ubuntu. El entorno `.venv` del proyecto es independiente de los entornos de herramientas que el usuario ya pueda tener en uv.

Selección del intérprete e instalación:

`.python-version` fija Python 3.14, pero `uv python pin 3.14` solo escribe esa selección; no descarga Python.

**Si Python 3.14 ya está administrado por uv**, ejecuta:

```powershell
uv python list --only-installed
uv python pin 3.14
uv sync --all-groups
```

**Si ya está instalado por fuera de uv**, selecciónalo por su ruta real:

```powershell
$Python314 = py -3.14 -c "import sys; print(sys.executable)"
uv python pin 3.14
uv sync --python "$Python314" --all-groups
```

**Si no existe una instalación utilizable**, instala Python 3.14 con uv:

```powershell
uv python install 3.14
uv sync --all-groups
```

En los tres casos, valida con `uv run python --version` y `uv run pytest -q`. El paquete mantiene `requires-python = ">=3.10,<3.15"`.

Guía de desinstalación: [UNINSTALL.md](UNINSTALL.md).

## 8. Pruebas y CI

Las pruebas unitarias simulan lector nativo, proveedor de TTML y etiquetador. No incluyen canciones, no contactan a Apple y no necesitan DRM. Verifican ID largo, preview, sidecar existente/faltante, rechazo de LRC no sincronizado, y fallback del lector.

El smoke test real se omite únicamente cuando no existe Gamdl en el entorno. CI instala el proyecto en `windows-latest` y `ubuntu-latest` y ejecuta las pruebas y `--help`.

## 9. Registro de errores por archivo

El componente CLI crea el archivo `gamdl-lyrics-refresh-errors.log` en la carpeta raíz seleccionada únicamente cuando la lista de resultados contiene uno o más estados `error`.

Cada bloque de error contiene:
- Estado `ERROR`.
- Ruta absoluta del M4A (`Path.resolve()`).
- Detalle concreto de la excepción o del fallo.

El informe se crea mediante archivo temporal en el mismo directorio y publicación atómica con `os.replace()`, para evitar dejar un log parcialmente escrito. Al iniciar una ejecución se elimina un informe previo; al terminar, si no hubo errores de archivo, el log no existe. Los estados de omisión normales (`missing_catalog_id`, `lyrics_unavailable` y `unsynchronized`) no se consideran fallos y no aparecen en este log. Los fallos de renderizado y el resultado LRC vacío sí se clasifican como `error`, ya que impiden completar el trabajo sobre esa pista.

La ejecución continúa con las demás pistas. Si hubo errores por archivo, el programa termina con código `1`; los fallos globales de autenticación/configuración terminan con código `2` y se informan en consola, no en el log por archivo.

## 10. Limitaciones conocidas

1. Solo M4A en esta versión.
2. Sin `cnID` legible no se puede garantizar la identidad del recurso; se omite el archivo.
3. Disponibilidad TTML y localización dependen de Apple Music, storefront y cuenta.
4. El LRC incrustado depende de que el reproductor interprete timestamps en `©lyr`.
5. La API privada de letras puede cambiar independientemente de Gamdl.
6. No se realiza backup automático; es esencial comenzar con copias y lote pequeño.

## 11. Cambios incluidos en la versión estable 1.0.0

- Proyecto independiente gestionado por uv y entry point de consola.
- Lector de catálogo MP4 e integración con Gamdl 4.x.
- Recuperación TTML sin descargar audio.
- LRC sincronizado estricto y escritura solo de `©lyr`.
- Creación TTML condicional y política explícita de reemplazo.
- Autenticación reutilizada desde la configuración de Gamdl.
- Selector gráfico, preview, límites de lote, pruebas y CI Windows/Linux.

## 12. Gamdl Credits Refresh

La versión 2.0.0 incorpora `src/gamdl_credits_refresh/` sin sustituir ni modificar el comportamiento de `gamdl_lyrics_refresh`. El segundo punto de entrada se declara como `gamdl-credits-refresh`; Mutagen es dependencia directa para los átomos MP4 y ambas utilidades comparten el entorno uv y el requisito de Gamdl 4.x.

### 12.1 Flujo de catálogo

- `core.py` descubre M4A y obtiene `title_id`/MP4 `cnID` mediante `gamdl._native.read_mp4_organize_tags()`.
- `auth.py` lee la configuración existente de Gamdl y conserva el storefront/idioma configurado o detectado por la cuenta. Las solicitudes primarias de Credits siguen apuntando a `us`/`en-US`.
- `catalog.py` invoca el transporte autenticado `AppleMusicApi._get()` con `include[songs]=albums,artists,composers,genres,credits`. La relación `credits` no está documentada como método público estable de Gamdl ni como relación pública estable de Apple.
- Ante HTTP 400/404/422 de la relación privada o un payload inválido, el adaptador repite la consulta estándar sin `credits` en el mismo storefront. Si la canción no existe en `us`, prueba el storefront de la cuenta y usa el endpoint documentado `filter[equivalents]` de Apple para resolver un ID regional equivalente. El recurso alternativo conserva la relación de créditos; el `cnID` original del M4A se mantiene en los metadatos escritos.
- Los datos del álbum se completan mediante `_get()` en el storefront desde el que se obtuvo la canción y con su locale correspondiente. Un HTTP 404 del álbum se trata como enriquecimiento ausente, no como fallo de la canción. La caché utiliza storefront e ID de álbum.
- No se llama a `MediaResolver`, `Song.get_stream()`, playback, DRM, `Downloader` ni `Streamer`.

### 12.2 Sanitización y metadatos

`metadata.py` limpia Unicode y caracteres de control, deduplica, mantiene la estructura JSON de relaciones y filtra valores no finitos/objetos no serializables. Los campos estándar se enrutan a sus átomos nativos. Cada rol de View Credits se escribe por separado como `----:com.apple.iTunes:<Role>`; ISRC, UPC, sello y atributos escalares adicionales se escriben como freeform. No se almacena un blob `Apple Music Credits JSON`.

El mapa principal incluye título, artista, álbum, artista de álbum, compositor, género, fecha, copyright, comentario, sort fields, work/movement, track/disc, compilation/gapless, content rating, IDs de catálogo/artista/álbum/compositor/género/storefront, ISRC, UPC, sello y roles de crédito. El detalle completo y las excepciones se documentan en [CREDITS.md](CREDITS.md).

### 12.3 Escritura segura

`writer.py` usa `mutagen.mp4.MP4` y `MP4FreeForm`. Por defecto solo añade valores cuando el átomo está vacío o ausente; `--overwrite-existing` requiere `--apply` y afecta únicamente átomos que Apple devolvió en esa consulta. Nunca borra todas las etiquetas ni intenta reemplazar campos ausentes de la respuesta. Los átomos no relacionados (incluyendo `©lyr` y artwork) se conservan.

El modo preview no llama al escritor. El procesamiento es secuencial, captura fallos por pista y continúa. El log se escribe en la carpeta de entrada; las rutas son absolutas.

### 12.4 Componentes y pruebas

```text
src/
├── gamdl_lyrics_refresh/       # herramienta estable para letras sincronizadas
└── gamdl_credits_refresh/      # nueva herramienta para metadata y créditos
tests/
├── test_credits_*.py
├── test_gamdl_credits_contract.py
└── pruebas de Gamdl Lyrics Refresh ya existentes
docs/
├── CREDITS.md
├── ARCHITECTURE.md
└── UNINSTALL.md
```

La suite Credits cubre storefront/locale, auth, contrato de la API, fallback, caché de álbum, IDs grandes, JSON, roles, sanitización, preview, overwrite, escritura de átomos y aislamiento por archivo. CI comprueba ambas CLI en Windows y Ubuntu con Python 3.14.

La API de créditos es privada y Apple no publica todos los créditos para todas las canciones. Una ejecución de red autenticada y la disponibilidad real deben verificarse en el equipo con la configuración de Apple del usuario y un lote pequeño.

## 13. Orquestador unificado — versión 3.0.1

La versión 3.0.0 incorporó src/gamdl_metadata_refresh/ como capa de coordinación. La versión 3.0.1 añade recuperación regional de Credits y tolerancia a la ausencia de metadatos complementarios del álbum. El orquestador no reemplaza los módulos gamdl_lyrics_refresh ni gamdl_credits_refresh, y tampoco modifica sus parsers, mapeadores o escritores especializados.

### 13.1 Punto de entrada y componentes

El proyecto declara el entry point gamdl-metadata-refresh = gamdl_metadata_refresh.cli:main.

El paquete nuevo contiene:
- cli.py: argumentos, selector de carpeta reutilizado, creación/cierre del cliente API, resumen y log combinado.
- core.py: escaneo único, lectura única del identificador y ejecución de ambos motores.
- __init__.py y __main__.py: versión y ejecución mediante módulo Python.

### 13.2 Contrato del coordinador

MetadataRefreshResult agrega un RefreshResult de Lyrics y un CreditsResult de Credits por M4A. Conserva los estados internos de cada motor.

El coordinador:
1. Ejecuta scan_m4a_files() una sola vez.
2. Lee title_id/cnID una sola vez mediante el lector nativo de Lyrics Refresh.
3. Si falta el ID, devuelve missing_catalog_id para ambas operaciones, sin consultas de red.
4. Si el ID existe, lo pasa explícitamente a refresh_file() y update_file(). Los parámetros opcionales catalog_id evitan una segunda lectura. Las CLI individuales no pasan ese parámetro y conservan su comportamiento.
5. Ejecuta Lyrics y después Credits. Una excepción de una operación se convierte en su resultado error y no cancela la otra.

### 13.3 Cliente API compartido

La CLI crea una instancia AppleMusicApi mediante la autenticación existente de Lyrics Refresh. El cliente conserva el storefront/language configurado o detectado para la cuenta. AppleMusicMetadataFetcher usa esa misma instancia; catalog.py mantiene `us`/`en-US` como consulta primaria de Credits y utiliza el storefront del cliente únicamente como fallback regional.

Adaptadores utilizados:
- AppleMusicLyricsFetcher(api) y GamdlMp4TagWriter().
- AppleMusicMetadataFetcher(api) y Mp4TagWriter().

No se crean dos sesiones ni se invocan dos constructores de autenticación.

### 13.4 Orden de escritura y consistencia

Se conserva el orden:
1. TTML/LRC mediante Gamdl Muxer.tag() con Tags(lyrics=...), suministrando únicamente el campo de letras.
2. Metadatos/créditos mediante Mutagen, actualizando solo átomos incluidos en la respuesta y permitidos por la política de sobrescritura.

La operación combinada no es una transacción atómica. Un motor puede completar sus cambios aunque el otro falle. El CLI conserva ambos estados y crea un log combinado cuando hay errores. No revierte automáticamente una operación válida.

### 13.5 Pruebas añadidas

- tests/test_metadata_refresh_core.py: lectura de cnID una vez, ID compartido, preview sin escrituras, aislamiento de fallos en ambas direcciones y omisión de consultas cuando falta el ID.
- tests/test_metadata_refresh_cli.py: opciones de sobrescritura independientes y log combinado.
- tests/test_gamdl_unified_contract.py: contrato mínimo común de cliente API, resolver de letras, muxer, Tags y Mutagen.

La CI ejecuta el conjunto completo, smoke tests de las tres CLI y construcción del wheel en Windows y Ubuntu. Las pruebas offline no sustituyen una prueba autenticada real en Apple Music.
