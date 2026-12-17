# Changelog

## [3.0.1] - 2026-12-17

### Fixed
- Credits ya no detiene toda la actualización cuando el recurso de canción no existe en el storefront estadounidense: tras el intento principal `us`/`en-US`, prueba el mismo ID en el storefront detectado/configurado por Gamdl.
- Si el ID no existe directamente en el storefront de la cuenta, utiliza el endpoint oficial de Apple Music `filter[equivalents]` para resolver el recurso regional equivalente.
- Conserva el `cnID` original leído del M4A aunque los atributos y créditos se recuperen de un recurso equivalente con otro ID regional.
- Un HTTP 404 al recuperar metadatos complementarios del álbum se trata como enriquecimiento no disponible y no descarta los metadatos válidos de la canción.
- Los errores de catálogo no recuperables incluyen operación, storefront, ID de catálogo y código HTTP para facilitar el diagnóstico.

### Changed
- La autenticación de Credits conserva el storefront y el idioma establecidos o detectados por la configuración de Gamdl para habilitar el fallback regional. La consulta primaria de Credits sigue usando storefront `us` y locale `en-US`.
- El fallback regional usa el storefront y locale del cliente Gamdl compartido; no altera la autenticación ni las consultas de Lyrics.
- La caché de álbumes incluye storefront e ID de álbum para evitar reutilizar datos entre catálogos regionales.

### Validation
- Pruebas de regresión para HTTP 404 en la canción de US, búsqueda de equivalente en el storefront de la cuenta, preservación del `cnID` original y 404 del álbum como enriquecimiento opcional.
- Suite completa, contratos de Gamdl, smoke tests de las tres CLI y construcción wheel en Windows y Ubuntu con Python 3.14.
- Las consultas autenticadas reales de Apple Music siguen requiriendo una cuenta configurada y no forman parte de CI.

## [3.0.0] - 2026-12-17

### Added
- Nueva CLI gamdl-metadata-refresh para ejecutar Lyrics Refresh y Credits Refresh desde una sola invocación.
- Un solo escaneo de carpeta y una sola lectura de cnID por M4A válido; el ID se comparte entre los dos motores.
- Reutilización de una única sesión autenticada de AppleMusicApi.
- Resultado combinado por archivo, con estados separados para Lyrics y Credits y log combinado de errores.
- Guía operativa de la CLI unificada y documentación de arquitectura, instalación, migración, limitaciones y desinstalación.
- Pruebas de regresión del flujo combinado, preview, reutilización de ID e independencia de fallos.

### Changed
- Versión de la distribución y de las tres CLI: 3.0.0.
- gamdl-metadata-refresh pasa a ser el comando recomendado para el flujo conjunto.
- Los motores gamdl_lyrics_refresh y gamdl_credits_refresh permanecen separados y conservan sus parsers, mapeadores y escritores.
- Los núcleos existentes aceptan opcionalmente un catalog_id previamente resuelto; los comandos individuales mantienen la lectura propia y el comportamiento previo.
- CI verifica las tres CLI y construye los artefactos wheel en Windows y Ubuntu.

### Compatibility
- Se mantienen gamdl-lyrics-refresh y gamdl-credits-refresh con sus argumentos y comportamiento individuales.
- Preview sigue siendo el modo predeterminado; --apply habilita escrituras.
- --overwrite-ttml y --overwrite-existing siguen siendo independientes.
- Se conserva Python >=3.10,<3.15, Python 3.14 recomendado y Gamdl >=4.1.3,<5.0.
- El flujo no descarga ni recodifica muestras de audio.

### Validation
- Pruebas de coordinación para lectura única de ID, ambos motores por archivo, preview sin escrituras y tolerancia a fallos individuales.
- CI de Windows y Ubuntu ejecuta suite completa, smoke tests y construcción del wheel.
- Las consultas autenticadas en vivo requieren credenciales Apple Music y validación local con un lote de prueba.

## [2.0.0] - 2026-12-17

### Added
- Integración de Gamdl Credits Refresh en la distribución principal junto a Gamdl Lyrics Refresh.
- Nuevo comando gamdl-credits-refresh para completar metadatos y roles de créditos disponibles en Apple Music View Credits.
- Consulta por cnID, storefront us y locale en-US; sanitización JSON y escritura de átomos Apple/iTunes/QuickTime.
- Documentación unificada de instalación, uso, arquitectura, pruebas y desinstalación.

### Changed
- La distribución pasa a llamarse gamdl-metadata-refresh; se mantiene el nombre del comando gamdl-lyrics-refresh para no romper los flujos existentes.
- Se conserva la implementación funcional de Lyrics Refresh 1.0.0.
- Se publica la versión del paquete como 2.0.0; ambos comandos informan la misma versión de distribución.
- Se fija Python 3.14 en .python-version, en coherencia con la documentación y CI.

### Compatibility
- Se mantienen los comandos, argumentos, formato TTML, uso de ©lyr, política preview/--apply, --overwrite-ttml, logging y autenticación de Lyrics Refresh.
- Se conserva el rango Python >=3.10,<3.15, Gamdl >=4.1.3,<5.0 y la configuración compartida de Gamdl.

### Validation
- Suite completa de pytest y smoke tests de ambas CLI en Windows y Ubuntu.
- Construcción de wheel y verificación de que contiene ambos paquetes.
- La validación de catálogo en vivo requiere autenticación Apple Music del usuario.

## [1.0.0] - 2026-12-02

### Added
- Primera versión estable de Gamdl Lyrics Refresh.
- Actualización de letras sincronizadas en M4A existentes sin volver a descargar ni recodificar audio.
- Lectura de cnID, recuperación TTML, renderizado LRC estricto y creación condicional de sidecars TTML.
- Preview predeterminado, --apply, --overwrite-ttml, procesamiento secuencial y logs por archivo.
- Instrucciones para reutilizar, seleccionar o instalar Python 3.14 mediante uv.
- Guía de desinstalación completa.

### Validated
- GitHub Actions con Python 3.14 en Windows y Ubuntu.
