# Changelog

## [Unreleased] — Credits Refresh 0.1.0

### Added
- Nueva utilidad `gamdl-credits-refresh` para completar metadatos faltantes y los roles disponibles de Apple Music View Credits en archivos M4A existentes.
- Recuperación por ID de catálogo MP4 `cnID`, sin matching por nombres ni descarga/reproducción de audio.
- Storefront fijo `us` y locale `en-US`; autenticación reutilizada desde la configuración existente de Gamdl 4.x.
- Sanitización JSON, mapeo de átomos estándar Apple/iTunes/QuickTime y átomos freeform por rol.
- Vista previa predeterminada, modo explícito `--apply`, opción `--overwrite-existing`, logs por archivo y pruebas offline.
- Documentación específica en `docs/CREDITS.md`.

### Changed
- Mutagen se incorpora como dependencia directa para escritura M4A.
- Se publica el entry point `gamdl-credits-refresh` y se empaquetan ambos módulos.
- README, arquitectura, desinstalación y GitHub Actions se actualizan para las dos utilidades.

### Validated
- Pruebas unitarias locales: 23 pasaron; el smoke test que requiere Gamdl real se omitió en el contenedor de desarrollo.
- Prueba manual de integración con M4A AAC: FFprobe reportó las mismas propiedades de audio y hashes de paquetes antes y después de escribir metadata.

## [1.0.0] - 2026-12-02

### Added
- Primera versión estable publicada como release `v1.0.0`.
- Guía completa de desinstalación en `docs/UNINSTALL.md`.
- Instrucciones diferenciadas para reutilizar Python 3.14 administrado por uv, seleccionar un Python 3.14 instalado externamente o instalar Python 3.14 con uv.
- Reglas `.gitignore` para evitar que configuraciones locales, cookies, claves y archivos de autenticación se agreguen al repositorio.

### Changed
- Se actualiza la versión del paquete y `__version__` a `1.0.0`.
- El README indica cómo instalar directamente desde el tag `v1.0.0` y aclara que `uv python pin` no descarga Python.
- La documentación de arquitectura refleja los tres escenarios de selección del intérprete.
- GitHub Actions usa `actions/checkout@v5` y `astral-sh/setup-uv@v10.4.0`, con invalidación de caché según `pyproject.toml` y `.python-version`.

### Validated
- GitHub Actions: pruebas con Python 3.14 y Gamdl 4.1.3 en Windows y Ubuntu.
