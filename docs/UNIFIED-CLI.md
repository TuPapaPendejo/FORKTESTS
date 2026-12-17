# Guía operativa — Gamdl Metadata Refresh 3.0.1

## 1. Propósito

gamdl-metadata-refresh coordina desde una sola CLI las dos operaciones previamente independientes:

1. Recuperar TTML, generar LRC sincronizado y actualizar el átomo ©lyr, además de crear el sidecar TTML cuando corresponda.
2. Recuperar metadatos de catálogo y roles disponibles en Apple Music View Credits, y completar los átomos MP4/iTunes permitidos por Credits Refresh.

Opera sobre M4A existentes. No vuelve a descargar pistas, no solicita streams de audio, no descifra DRM y no recodifica muestras. La unificación se implementa como una capa de orquestación: los motores especializados mantienen sus parsers, mapeadores y escritores.

## 2. Prerrequisitos

- Windows 10 IoT Enterprise LTSC 2021 x64 como plataforma principal; CI también comprueba Ubuntu.
- Git y uv instalados y accesibles desde PowerShell.
- Python 3.14 recomendado; rango declarado >=3.10,<3.15.
- Gamdl 4.x y Mutagen instalados en el entorno del proyecto.
- Configuración de Gamdl con autenticación mediante cookies, Wrapper v2 o Media User Token.
- Acceso de red a los servicios de catálogo y letras de Apple Music.

No es necesario instalar Python 3.14 dos veces. Para listar intérpretes administrados por uv:

~~~powershell
uv python list --only-installed
~~~

Si ya tienes Python 3.14 administrado por uv:

~~~powershell
uv python pin 3.14
uv sync --all-groups
~~~

Si Python 3.14 ya está instalado fuera de uv:

~~~powershell
$Python314 = py -3.14 -c "import sys; print(sys.executable)"
uv sync --python "$Python314" --all-groups
~~~

Si no existe una instalación utilizable:

~~~powershell
uv python install 3.14
uv sync --all-groups
~~~

Valida el entorno:

~~~powershell
uv run python --version
uv run gamdl --version
uv run gamdl-metadata-refresh --version
~~~

## 3. Instalación y autenticación

Desde PowerShell:

~~~powershell
git clone https://github.com/TuPapaPendejo/FORKTESTS.git
Set-Location FORKTESTS
uv python pin 3.14
uv sync --all-groups
~~~

Si Gamdl aún no está autenticado:

~~~powershell
uv run gamdl auth
~~~

La utilidad respeta GAMDL_CONFIG y, cuando no está definido, utiliza la ruta predeterminada de Gamdl. No copies credenciales al repositorio.

## 4. Una pasada: secuencia técnica

1. La CLI valida opciones, carpeta y modo de escritura.
2. Crea una sola instancia autenticada de AppleMusicApi.
3. Inicializa los adaptadores de letras y catálogo con esa instancia.
4. Escanea la carpeta una sola vez, incluyendo subcarpetas salvo --no-recursive.
5. Ordena los M4A de forma estable y aplica --limit, si se indicó.
6. Lee el cnID mediante el lector nativo de Gamdl una sola vez por M4A.
7. Si falta un ID válido, informa missing_catalog_id para ambas tareas y no consulta Apple.
8. Si el ID existe, entrega ese mismo valor a los dos motores sin volver a leer el archivo.
9. Ejecuta Lyrics y luego Credits. Cada motor mantiene su propio comportamiento.
10. Cierra la sesión API y presenta los resultados por tarea.

La sesión API se crea mediante la autenticación de Lyrics Refresh y conserva el storefront/language configurado o detectado por Gamdl. Credits consulta primero `us`/`en-US`; si Apple devuelve HTTP 404 para la canción, prueba el mismo ID en el storefront de la cuenta y después usa `filter[equivalents]` para resolver el recurso regional equivalente. El fallback solo afecta a Credits; las consultas y el comportamiento de Lyrics permanecen intactos.

## 5. Primer lote de prueba

Utiliza copias de M4A en D:\Pruebas.

### Preview de dos pistas

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --limit 2
~~~

Comprueba para cada pista el ID, estado Lyrics, estado Credits, disponibilidad de TTML/LRC y átomos candidatos.

### Aplicar a esas pistas

Después de revisar el preview y respaldar las copias:

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --limit 2 --apply
~~~

Tras verificar los resultados:

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --apply
~~~

No hay copia de seguridad automática.

## 6. Opciones

| Opción | Comportamiento |
|---|---|
| --folder PATH | Carpeta raíz. Predeterminado: D:\Pruebas. |
| --browse | Abre el selector de carpeta ya utilizado por Lyrics Refresh. |
| --config PATH | Usa otro YAML de Gamdl. |
| --no-recursive | Limita el escaneo a la carpeta raíz. |
| --limit N | Procesa como máximo N M4A después de ordenar la lista. Debe ser mayor que cero. |
| --apply | Habilita las escrituras. Si se omite, ejecuta preview. |
| --overwrite-ttml | Permite reemplazar un sidecar TTML existente durante apply. |
| --overwrite-existing | Permite reemplazar átomos de catálogo/créditos existentes que Apple devuelva. Requiere --apply. |
| --version | Muestra la versión. |
| --help | Muestra la ayuda. |

Las opciones de sobrescritura son independientes. --overwrite-ttml no habilita --overwrite-existing, ni viceversa.

## 7. Preview frente a Apply

### Preview

- Lee los M4A para obtener el ID de catálogo.
- Puede leer y parsear sidecars TTML existentes.
- Consulta Apple Music para evaluar letras y metadatos disponibles.
- Calcula resultados LRC y átomos candidatos.
- No escribe etiquetas M4A.
- No crea ni reemplaza sidecars TTML.

Preview no es offline: requiere autenticación y conectividad.

### Apply

Ejecuta las mismas consultas y validaciones. Después:
- Escribe TTML faltante o reemplazable, sujeto a --overwrite-ttml.
- Invoca el escritor Gamdl solo para el campo ©lyr.
- Invoca Mutagen para los átomos devueltos por el mapeador de catálogo/créditos.
- No realiza operaciones sobre las muestras de audio.

## 8. Orden de escritura y actualizaciones parciales

El orden deliberado es:

1. Lyrics Refresh: Gamdl Muxer.tag() con Tags(lyrics=...). Los demás campos permanecen sin suministrar.
2. Credits Refresh: Mutagen MP4 actualiza únicamente los átomos devueltos y permitidos por la política de sobrescritura.

Las operaciones no forman una transacción atómica. Si Lyrics falla, Credits se intenta igualmente. Si Lyrics tiene éxito y Credits falla, el primer resultado no se revierte. La consola y el log identifican cada estado por separado. El usuario debe revisar resultados parciales antes de repetir un lote.

## 9. Salida, logs y códigos

Cada M4A muestra ID de catálogo y dos bloques separados: Lyrics y Credits. El resumen agrega los estados de ambos motores.

Cuando una o ambas operaciones fallan para algún archivo, se crea gamdl-metadata-refresh-errors.log en la carpeta raíz seleccionada. Registra ruta absoluta y detalle de cada operación cuyo estado sea error. Los resultados normales, como missing_catalog_id, lyrics_unavailable, unsynchronized, no_catalog_metadata o unchanged, no se registran como error. Un lote limpio elimina el log anterior.

| Código | Significado |
|---:|---|
| 0 | Finalizó sin errores por archivo. Puede haber omisiones normales por falta de datos. |
| 1 | Una o más operaciones por archivo terminaron en error. El lote continúa. |
| 2 | Error global de argumentos, carpeta, autenticación, configuración o ejecución. |
| 130 | Interrupción del usuario con Ctrl+C. |

## 10. Migración desde las CLI individuales

Antes:

~~~powershell
uv run gamdl-lyrics-refresh --folder "D:\Pruebas" --apply
uv run gamdl-credits-refresh --folder "D:\Pruebas" --apply
~~~

Ahora:

~~~powershell
uv run gamdl-metadata-refresh --folder "D:\Pruebas" --apply
~~~

Los comandos individuales se conservan para automatizaciones previas, para ejecutar una sola función o para aislar un fallo.

## 11. Pruebas

Desde la raíz del clon:

~~~powershell
uv sync --all-groups
uv run pytest -q
uv run gamdl-metadata-refresh --version
uv run gamdl-metadata-refresh --help
uv build
~~~

Las pruebas del coordinador comprueban lectura única de cnID, ID compartido entre ambos motores, preview sin escrituras, aislamiento de fallos en ambas direcciones y omisión de servicios cuando falta el ID. La CI comprueba suite completa, tres entry points y construcción de wheel en Windows y Ubuntu con Python 3.14.

Las pruebas automatizadas no usan credenciales reales ni consultan canciones autenticadas. La primera validación con Apple Music debe hacerse en una carpeta de prueba y con un lote pequeño.

## 12. Limitaciones

- Letras y créditos dependen de disponibilidad de Apple Music, storefront, cuenta y pista.
- Si una pista no existe ni tiene equivalente en el storefront de la cuenta, Credits informa que no encontró un recurso de catálogo; esto no implica necesariamente que el `cnID` esté mal.
- Los metadatos complementarios del álbum son opcionales: un 404 del álbum no cancela la escritura de los datos válidos de canción/créditos.
- La relación detallada credits no es una interfaz pública estable de Apple.
- Los M4A sin cnID legible se omiten.
- El soporte de ©lyr depende del reproductor.
- No se crean backups automáticos.
- Solo se procesan archivos M4A.
