# Changelog

## [Unreleased]

### Added
- Log `gamdl-lyrics-refresh-errors.log` solo cuando uno o más archivos presentan errores de procesamiento; cada entrada incluye la ruta absoluta completa y el detalle del fallo.
- Pruebas para verificar que el log excluye archivos actualizados u omitidos y que se elimina cuando la ejecución actual no contiene errores.

### Changed
- Python 3.14 queda fijado como versión predeterminada en `.python-version` y en GitHub Actions para Windows y Ubuntu; el rango de compatibilidad del paquete permanece en `>=3.10,<3.15`.
- Los fallos del renderizador LRC se clasifican como errores de archivo, no como una omisión por falta de sincronización.

## [0.1.0] - 2026-12-02

### Added
- Herramienta `gamdl-lyrics-refresh` para reetiquetar M4A existentes sin descargar el audio.
- Lectura de `title_id` / átomo MP4 `cnID` mediante el lector nativo de Gamdl.
- Consulta TTML mediante `MediaResolver` y `Song.get_lyrics()`.
- Conversión estricta TTML→LRC y actualización exclusiva del metadato de letras mediante `Muxer.tag()`.
- Creación condicional del sidecar TTML y protección contra sobrescritura accidental.
- Reutilización de la autenticación y configuración YAML de Gamdl.
- Selector de carpeta, modo de previsualización, límites de lote y opciones de ejecución.
- Pruebas unitarias, prueba de contrato Gamdl y workflow GitHub Actions para Windows/Linux.
- Documentación en español de instalación, uso, arquitectura, riesgos y pruebas.
