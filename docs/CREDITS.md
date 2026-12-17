# Gamdl Credits Refresh — documentación técnica y operativa

**Estado:** motor Credits integrado en la distribución `3.0.1` de Gamdl M4A Metadata Utilities; conserva su CLI individual `gamdl-credits-refresh`.   
**Objetivo principal:** Windows 10 IoT Enterprise LTSC 2021 x64, `uv` y Python 3.14.  
**Entrada predeterminada:** `D:\Pruebas`.

## 1. Objetivo, alcance y garantías

Desde la versión 2.0.0, Credits Refresh forma parte de la distribución principal junto a Lyrics Refresh. La versión 3.0.1 añade recuperación regional de canciones y tratamiento no fatal de álbumes no disponibles.

`gamdl-credits-refresh` completa metadatos que faltan en archivos `.m4a` ya descargados con Gamdl 4.x. Usa el identificador de catálogo Apple Music almacenado en el átomo MP4 `cnID` y consulta el catálogo para recuperar atributos de canción, metadatos del álbum y, cuando Apple lo proporciona, la relación privada `credits` que alimenta **View Credits**.

La herramienta:
- No vuelve a descargar la pista.
- No solicita URLs de playback, streams, licencias DRM ni segmentos de audio.
- No ejecuta `Downloader`, `Streamer`, decodificación ni transcodificación.
- No modifica deliberadamente los átomos que no forman parte del conjunto de valores devueltos por Apple.
- Por omisión, solo presenta una vista previa; escribir requiere `--apply`.
- Por omisión, completa átomos ausentes/vacíos y conserva los que ya contienen datos.
- No elimina metadatos antiguos cuando Apple ya no devuelve un campo. `--overwrite-existing` reemplaza únicamente los átomos presentes en la respuesta actual; no realiza una limpieza destructiva de otros átomos.

**Límite externo:** Apple no garantiza que todas las canciones tengan créditos detallados. La ausencia de `relationships.credits` no es un error de la herramienta ni se debe fabricar información. La relación `credits` es una extensión privada/no documentada formalmente por Apple y puede cambiar sin aviso. Los atributos públicos de catálogo siguen siendo consultables mediante la API de Gamdl.

## 2. Storefront, locale y autenticación

Se usan dos valores separados:

| Parámetro | Valor fijo | Significado |
|---|---|---|
| Consulta primaria | `us` | Código de país ISO de dos letras para el catálogo de Estados Unidos. |
| Locale primario | `en-US` | Locale para respuestas y etiquetas en inglés estadounidense. |
| Fallback regional | Storefront detectado/configurado por Gamdl | Se utiliza solo cuando el recurso no está disponible en `us`. |
| Locale de fallback | `api.language` de Gamdl | Conserva el idioma configurado para la cuenta en el storefront alternativo. |

No se debe asignar `en-US` a `storefront`: no es un identificador válido de storefront.

La herramienta reutiliza `%USERPROFILE%\.gamdl\config.yml`, salvo que se establezca `GAMDL_CONFIG` o se pase `--config`. El cliente conserva `auth.storefront` y `auth.language`; cuando `auth.storefront` es `null`, Gamdl puede detectar el storefront a partir de la cuenta autenticada. Credits mantiene `us`/`en-US` como primera consulta y utiliza el storefront del cliente únicamente como alternativa. Admite los mismos modos de autenticación de Gamdl 4.x:
- `cookies`: archivo de cookies Netscape que contiene `media-user-token`.
- `wrapper`: instancia local de Wrapper v2.
- `media-user-token`: token configurado por Gamdl.

No se añaden tokens, cookies, claves privadas ni contraseñas a los argumentos de la CLI, al log o al repositorio. La autenticación es la de Gamdl; no se solicita volver a iniciar sesión si la sesión configurada continúa válida.

## 3. Resolución de identidad de cada pista

1. Se localizan archivos `.m4a` en el directorio seleccionado.
2. Gamdl `_native.read_mp4_organize_tags()` lee el valor `title_id`, que representa el átomo `cnID`.
3. El ID se valida como entero decimal positivo. No se trunca a 32 bits; por tanto, IDs modernos como `6805195215` se conservan completos.
4. Si no existe un `cnID` numérico legible, el archivo se omite con `missing_catalog_id`.
5. El `cnID` sigue siendo el identificador primario. No se sustituye por una búsqueda de ISRC: un mismo ISRC puede devolver más de un recurso de catálogo, por ejemplo distintas ediciones o productos. Si el ID no está disponible en el storefront primario, se utiliza `filter[equivalents]` para resolver el equivalente regional del mismo recurso.

El ID ya presente en el M4A es la fuente de identidad. Los metadatos no deben aplicarse a otra canción que solo tenga un título parecido.

## 4. Consulta de catálogo mediante Gamdl 4.x

La aplicación crea un `AppleMusicApi` con el storefront/idioma establecido o detectado por Gamdl. Las solicitudes de Credits se dirigen explícitamente primero a `storefront="us"`, `language="en-US"`; el storefront del cliente se conserva para el fallback regional.

Para obtener View Credits, el adaptador usa el cliente HTTP autenticado de Gamdl y la relación que el sitio de Apple Music solicita en el catálogo:

```python
await api._get(
    f"/v1/catalog/us/songs/{catalog_id}",
    operation="get_song_metadata_and_credits",
    params={
        "include[songs]": "albums,artists,composers,genres,credits",
        "l": "en-US",
    },
)
```

`_get` es un método interno de Gamdl, no una API pública estable. Se usa porque la API pública `get_song()` no declara un método `get_credits()` ni documenta la relación adicional. Si el recurso no se entrega o la relación privada devuelve HTTP 400/404/422, se repite la consulta estándar de la canción sin `credits` en el mismo storefront. Si también devuelve HTTP 404 en `us`, el adaptador sigue este orden:

1. Intenta consultar el mismo ID en el storefront detectado/configurado por Gamdl, usando el locale de ese cliente.
2. Si tampoco existe con ese ID, llama al endpoint documentado `GET /v1/catalog/{storefront}/songs?filter[equivalents]={cnID}` para que Apple resuelva el recurso equivalente en ese storefront.
3. Con el ID regional devuelto por Apple, vuelve a solicitar el recurso individual para recuperar las relaciones de créditos.

Este mecanismo no busca por título ni por artista. Los atributos y créditos se toman del recurso equivalente que Apple devuelve, pero el `cnID` original leído del M4A se conserva en el objeto que recibe el mapeador: no se cambia silenciosamente la identidad que ya tenía el archivo. En la CLI unificada, el cliente compartido mantiene el storefront/idioma de Lyrics; solo la consulta primaria de Credits permanece fijada a `us`/`en-US`.

La consulta complementaria del álbum es enriquecimiento opcional. Si devuelve HTTP 404, se conservan los datos de la canción y sus créditos y simplemente se omiten los campos que dependían del álbum. Otros errores de autenticación, límite de solicitudes, transporte o respuestas no recuperables conservan su contexto: operación, storefront, ID y código HTTP cuando existe.

La relación `credits` se interpreta como:
- `relationships.credits.data`: categorías/conjuntos de créditos.
- `relationships.credit-artists.data`: colaboradores dentro de cada conjunto.
- `attributes.name`: nombre del colaborador.
- `attributes.roleNames`: etiquetas de rol que Apple entrega para ese colaborador.

Se conservan las etiquetas de rol de Apple con su capitalización (por ejemplo, `Producer`, `Mix Engineer`, `Performer`). Si el recurso incluye el álbum relacionado, se utiliza para completar título, artista del álbum, copyright, sello, UPC y totales de pistas/discos. Si la relación viene incompleta, se consulta el recurso del álbum en el mismo storefront desde el que se recuperó la canción. Un 404 de álbum no invalida la canción. Los resultados se almacenan en caché por storefront e ID de álbum para no mezclar ediciones regionales.

No se llama a `MediaResolver.from_song()`, `Song.get_stream()`, `Song.get_streams()`, `get_assets()`, `Downloader` ni endpoints de playback.

## 5. Sanitización de JSON

El catálogo devuelve JSON anidado. Antes de mapearlo a etiquetas, `sanitize_json()` recorre el árbol y:
1. Normaliza texto a Unicode NFC para evitar representaciones distintas de caracteres visualmente idénticos.
2. Elimina caracteres de control y ciertos caracteres de formato no imprimibles.
3. Reduce secuencias de espacios, tabuladores y saltos de línea a espacios simples dentro de valores de texto.
4. Conserva el orden de listas y elimina valores primitivos duplicados.
5. Descarta números no finitos (`NaN`, `Infinity`) y objetos Python no serializables.
6. Mantiene la estructura de relaciones para que el parser pueda encontrar `credits`, `credit-artists`, `artists`, `composers`, `genres` y `albums`.
7. No convierte el objeto JSON completo en un campo de etiqueta. Tampoco crea `Apple Music Credits JSON` ni otro átomo con un blob JSON opaco.

Los nombres de contribuyentes se deduplican sin distinguir mayúsculas/minúsculas. Si un campo contiene una lista de valores, se conservan los valores distintos y se unen mediante `, ` en un único valor textual. Un separador ` / ` rodeado de espacios entre nombres se trata como delimitador; se conserva la barra en nombres que no tienen ese patrón, por ejemplo `AC/DC`.

## 6. Mapeo de átomos

Los siguientes valores son el objetivo de mapeo. Se escriben únicamente cuando Apple devuelve un valor utilizable y la etiqueta de destino está ausente/vacía (salvo `--overwrite-existing`).

| Dato Apple Music | Átomo MP4/M4A | Regla |
|---|---|---|
| Song `name` | `©nam` | Título. |
| Song `artistName` / relación `artists` | `©ART` | Artista de la pista; múltiples artistas se unen con `, `. |
| Song `albumName` / relación `albums` | `©alb` | Álbum. |
| Album `artistName` | `aART` | Artista del álbum. |
| Composer `composerName` / relación `composers` | `©wrt` | Compositor; los nombres múltiples se unen con `, `. |
| `genreNames` / relación `genres` | `©gen` | Géneros distintos. |
| `releaseDate` | `©day` | Fecha de publicación original recibida de Apple. |
| Album `copyright` | `cprt` | Aviso de copyright/fonograma. |
| `comments` / `comment` | `©cmt` | Comentario textual cuando Apple lo devuelve. |
| Editorial notes `short` | `desc` | Descripción breve cuando está disponible. |
| Editorial notes `standard` | `ldes` | Descripción extendida cuando está disponible. |
| `sortName` | `sonm` | Orden de título. |
| `artistSortName` | `soar` | Orden del artista de la pista. |
| `albumSortName` | `soal` | Orden del álbum. |
| Album `artistSortName` | `soaa` | Orden del artista del álbum. |
| `composerSortName` | `soco` | Orden del compositor. |
| `workName` | `©wrk` | Nombre de obra clásica, cuando se entrega. |
| `movementName` | `©mvn` | Nombre del movimiento. |
| `movementNumber` / `movementCount` | `©mvi` / `©mvc` | Número y total de movimientos. No se confunden con `workNumber`. |
| `trackNumber` / Album `trackCount` | `trkn` | Par de número y total. |
| `discNumber` / Album `discCount` | `disk` | Par de disco y total. |
| `isCompilation` | `cpil` | Booleano nativo, incluido `False` si Apple lo declara explícitamente. |
| `isGapless` / `gapless` | `pgap` | Indicador gapless booleano nativo, incluido `False`. |
| `contentRating=explicit` / `clean` | `rtng` | `1` para explícito, `2` para limpio. Otros valores desconocidos se omiten. |
| Tipo de medio musical | `stik` | `1` (Music). |
| ID de catálogo de la pista | `cnID` | Entero positivo, preservando IDs mayores de 32 bits. |
| ID del artista | `atID` | Primer artista relacionado con ID válido. |
| ID del álbum | `plID` | ID de álbum relacionado. |
| ID del compositor | `cmID` | Primer compositor relacionado con ID válido. |
| ID del género | `geID` | Primer género relacionado con ID válido. |
| `storefrontId` | `sfID` | ID numérico de storefront cuando Apple lo devuelve. |
| `xid` | `xid ` | Identificador textual cuando Apple lo entrega. |

`©` en nombres de átomos es el carácter copyright de un átomo de cuatro bytes; no es una cadena de cuatro caracteres ASCII.

### 6.1 Átomos freeform de iTunes

Apple no define un átomo estándar independiente para cada rol de View Credits. En lugar de guardar todos los créditos en `©wrt`, `©ART` o un campo genérico que no representa su función, se guardan en átomos freeform con el espacio de nombres de iTunes:

```text
----:com.apple.iTunes:Producer
----:com.apple.iTunes:Mix Engineer
----:com.apple.iTunes:Performer
----:com.apple.iTunes:Executive Producer
```

El nombre posterior al prefijo se deriva de la etiqueta de rol recibida de Apple. El contenido es una cadena UTF-8 con colaboradores únicos separados por coma y espacio. Esto permite que cada rol se inspeccione separadamente y evita sobrescribir el átomo estándar de compositor.

También se emplean freeform para datos de catálogo sin átomo normalizado equivalente:

```text
----:com.apple.iTunes:ISRC
----:com.apple.iTunes:UPC
----:com.apple.iTunes:Label
```

Los campos escalares adicionales no mapeados se conservan con un nombre explícito `Apple Music ...` o `Apple Music Album ...`. Se excluyen imágenes, URLs, previews, `playParams`, payloads anidados opacos y estructuras completas de relaciones. La lista de roles y atributos disponibles puede cambiar según pista y región.

## 7. Política de escritura y fidelidad

El escritor usa Mutagen `MP4` y `MP4FreeForm`, declara la dependencia directamente en `pyproject.toml` y hace actualización selectiva:
- Si un átomo ya contiene datos, no se toca por defecto.
- `--overwrite-existing` autoriza reemplazar los átomos correspondientes a campos recibidos en la respuesta actual.
- Los átomos que no aparecen en la respuesta se conservan; no se ejecuta `MP4.delete()`.
- Las letras `©lyr`, el artwork `covr` y cualquier otro campo no devuelto no se reescriben.
- `cpil` y `pgap` se escriben como booleanos nativos; el valor `False` no se interpreta como ausencia.
- Los campos freeform se escriben como `MP4FreeForm` con codificación UTF-8.

La herramienta modifica el contenedor/metadata MP4, no recodifica la pista. Una prueba manual de integración con un M4A AAC generado localmente verificó que los hashes SHA-256 de los paquetes de audio reportados por FFprobe permanecieron idénticos antes y después de escribir los átomos de prueba. Esto valida ese caso de prueba; no sustituye la copia de seguridad de los archivos del usuario ni una prueba con cada variante de M4A de origen.

No se crea una copia de seguridad automática. Antes de la primera aplicación sobre un lote, conserva una copia de los archivos originales y comienza con `--limit 2`.

## 8. Instalación y uso con uv

El repositorio selecciona Python 3.14 mediante `.python-version`. La selección no implica instalar un segundo Python: uv puede reutilizar un intérprete administrado o una instalación externa.

Desde PowerShell, en un clon nuevo:

```powershell
git clone https://github.com/TuPapaPendejo/FORKTESTS.git
Set-Location FORKTESTS
uv python pin 3.14
uv sync --all-groups
uv run gamdl-credits-refresh --version
uv run gamdl-credits-refresh --help
```

Para un clon existente:

```powershell
git fetch origin
git switch main
git pull --ff-only origin main
uv sync --all-groups
```

Si Python 3.14 ya está instalado fuera de uv, se puede pasar su ruta exacta en la primera sincronización:

```powershell
$Python314 = py -3.14 -c "import sys; print(sys.executable)"
uv sync --python "$Python314" --all-groups
```

Si no existe una instalación utilizable:

```powershell
uv python install 3.14
uv sync --all-groups
```

Gamdl y la configuración local de autenticación se instalan/consumen dentro del entorno del proyecto. Esto es independiente del `uv tool install gamdl` global del usuario.

### 8.1 Vista previa (no escribe)

```powershell
uv run gamdl-credits-refresh
uv run gamdl-credits-refresh --folder "D:\Pruebas" --limit 2
uv run gamdl-credits-refresh --browse
```

### 8.2 Aplicación de metadatos faltantes

```powershell
uv run gamdl-credits-refresh --folder "D:\Pruebas" --limit 2 --apply
```

Después de verificar las dos pistas, se puede procesar el resto:

```powershell
uv run gamdl-credits-refresh --folder "D:\Pruebas" --apply
```

Para sobrescribir átomos existentes —por ejemplo, para corregir etiquetas previas—:

```powershell
uv run gamdl-credits-refresh --folder "D:\Pruebas" --limit 2 --apply --overwrite-existing
```

La biblioteca `D:\Música\Apple Music` no se toca mientras no se indique expresamente:

```powershell
uv run gamdl-credits-refresh --folder "D:\Música\Apple Music"
```

### 8.3 Opciones

| Opción | Función |
|---|---|
| `--folder PATH` | Carpeta a escanear. Predeterminado `D:\Pruebas`. |
| `--browse` | Selector de carpeta de Windows. |
| `--config PATH` | Ruta alternativa a `config.yml` de Gamdl. |
| `--no-recursive` | No incluir subcarpetas. |
| `--apply` | Habilitar escrituras. Sin esta opción se ejecuta preview. |
| `--overwrite-existing` | Sobrescribir átomos que Apple devuelve; exige `--apply`. |
| `--limit N` | Limitar el número de pistas para pruebas iniciales. |
| `--version`, `--help` | Mostrar versión o ayuda. |

## 9. Estados y registros

| Estado | Significado |
|---|---|
| `missing_catalog_id` | No se encontró un `cnID` válido; no se consulta Apple. |
| `no_catalog_metadata` | No se encontró un recurso utilizable en el storefront primario ni un equivalente en el storefront disponible de la cuenta. |
| `no_metadata` | La respuesta no contenía campos que se pudieran mapear. |
| `planned` | Hay campos candidatos, pero solo se previsualizó. |
| `updated` | Se escribieron uno o más átomos. |
| `unchanged` | Los átomos candidatos ya existían o no hubo valores válidos. |
| `error` | Fallo aislado de lectura, consulta o escritura; el lote continúa. |

Si hay errores por archivo se crea `gamdl-credits-refresh-errors.log` en la raíz de la carpeta seleccionada. Cada entrada contiene la ruta absoluta del M4A y el detalle de la excepción. Las omisiones intencionales no son errores. Un nuevo lote limpio elimina el log anterior para no confundirlo con el resultado actual.

Código de salida: `0` sin errores por archivo; `1` si una o más pistas fallaron; `2` para problemas globales de argumentos, carpeta, autenticación o configuración; `130` al interrumpir con Ctrl+C.

## 10. Pruebas y validación

Desde la raíz del repositorio:

```powershell
uv sync --all-groups
uv run pytest -q
uv run gamdl-credits-refresh --version
uv run gamdl-credits-refresh --help
```

Las pruebas unitarias offline comprueban mapeo de átomos, roles y etiquetas exactas, saneamiento JSON, normalización Unicode, ID largo, locale, fallback por storefront, resolución mediante `filter[equivalents]`, preservación del `cnID` original, 404 de álbum no fatal, caché regional, preview, escritura condicional y aislamiento de errores. El smoke test de contrato comprueba que la instalación resuelta de Gamdl exponga el cliente de catálogo y el lector MP4 usados.

GitHub Actions ejecuta pruebas y comprobaciones CLI en Windows y Ubuntu con Python 3.14. Las pruebas no usan credenciales reales ni consultan canciones de una cuenta de Apple Music.

## 11. Limitaciones conocidas

1. `credits` no es una relación pública estable; puede no existir para una pista o cambiar su forma.
2. La disponibilidad de atributos depende del recurso Apple Music, el storefront y la cuenta.
3. No hay un átomo estándar para cada rol de crédito; los roles se guardan como freeform iTunes.
4. La herramienta procesa `.m4a`; no modifica MP3, FLAC, ALAC fuera de MP4 ni archivos de vídeo.
5. `--overwrite-existing` no elimina campos antiguos que Apple haya dejado de devolver.
6. La actualización in-place no incorpora backup automático.
7. No se ha validado aún una ejecución autenticada sobre la biblioteca real del usuario; esa comprobación corresponde a la primera prueba local en `D:\Pruebas`.


## 12. Uso de Credits Refresh desde la CLI unificada 3.0.1

La CLI independiente gamdl-credits-refresh se conserva. También es posible ejecutar créditos junto con letras mediante gamdl-metadata-refresh.

El comando unificado:
- Escanea una carpeta una sola vez.
- Lee cnID una sola vez por archivo y comparte el valor con Lyrics y Credits.
- Reutiliza una única sesión autenticada AppleMusicApi.
- Mantiene `us`/`en-US` como consulta primaria de Credits; si Apple devuelve 404, utiliza el storefront/locale conservado por Gamdl y el endpoint de equivalencias de Apple antes de declarar que no hay recurso disponible.

Preview conjunto:

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --limit 2
~~~

Aplicación:

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --limit 2 --apply
~~~

--overwrite-existing conserva su alcance y requiere --apply. --overwrite-ttml controla exclusivamente los sidecars de letras. Ambos parámetros pueden combinarse de forma explícita.

Cada M4A muestra resultados separados de Lyrics y Credits. Un error de letras no impide intentar recuperar los créditos ni a la inversa. El comando conjunto genera gamdl-metadata-refresh-errors.log cuando hay errores; las CLI individuales conservan sus propios logs.

Consulta [UNIFIED-CLI.md](UNIFIED-CLI.md) para prerrequisitos, instalación, flujo, política de escritura, códigos de salida y migración.
