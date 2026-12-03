# Changelog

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
