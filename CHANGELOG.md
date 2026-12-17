# Changelog

## [2.0.0] - 2026-12-17

### Added
- Integración de **Gamdl Credits Refresh** en la distribución principal junto a **Gamdl Lyrics Refresh**.
- Nuevo comando `gamdl-credits-refresh` para completar metadatos y roles de créditos disponibles en Apple Music View Credits.
- Consulta por `cnID`, storefront `us` y locale `en-US`; sanitización JSON y escritura de átomos Apple/iTunes/QuickTime.
- Documentación unificada de instalación, uso, arquitectura, pruebas y desinstalación.

### Changed
- La distribución pasa a llamarse `gamdl-metadata-refresh`; se mantiene el nombre del comando `gamdl-lyrics-refresh` para no romper los flujos existentes.
- Se conserva sin cambios la implementación funcional de Lyrics Refresh 1.0.0.
- Se publica la versión del paquete como 2.0.0; ambos comandos informan la misma versión de distribución.
- Se fija Python 3.14 en `.python-version`, en coherencia con la documentación y CI.

### Compatibility
- Se mantienen los comandos, argumentos, formato de TTML, uso de `©lyr`, política preview/`--apply`, `--overwrite-ttml`, logging y autenticación de Lyrics Refresh.
- Se conserva el rango Python `>=3.10,<3.15`, Gamdl `>=4.1.3,<5.0` y la configuración compartida de Gamdl.

### Validation
- Suite completa de pytest y smoke tests de ambas CLI en Windows y Ubuntu.
- Construcción de wheel y verificación de que contiene ambos paquetes.
- La validación de catálogo en vivo requiere la autenticación Apple Music del usuario.

## [1.0.0] - 2026-12-02

### Added
- Primera versión estable de Gamdl Lyrics Refresh.
- Actualización de letras sincronizadas en M4A existentes sin volver a descargar ni recodificar audio.
- Lectura de `cnID`, recuperación TTML, renderizado LRC estricto y creación condicional de sidecars TTML.
- Preview predeterminado, `--apply`, `--overwrite-ttml`, procesamiento secuencial y logs por archivo.
- Instrucciones para reutilizar, seleccionar o instalar Python 3.14 mediante uv.
- Guía de desinstalación completa.

### Validated
- GitHub Actions con Python 3.14 en Windows y Ubuntu.
