# Changelog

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
