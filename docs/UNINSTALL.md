# Desinstalación completa — Gamdl M4A Metadata Utilities 3.0.1

Esta guía elimina las tres CLI (**Gamdl Metadata Refresh**, **Gamdl Lyrics Refresh** y **Gamdl Credits Refresh**) del equipo sin borrar por accidente Python, uv, Gamdl global, credenciales compartidas ni archivos de música.

## 1. Identifica la carpeta del repositorio

La herramienta no se instala como un ejecutable global: se ejecuta desde el clon de GitHub mediante `uv run`. Su entorno virtual predeterminado está en la carpeta `.venv` dentro del repositorio.

Abre PowerShell y entra en la carpeta del clon. Por ejemplo:

```powershell
Set-Location "D:\Projects\FORKTESTS"
```

Cambia la ruta del ejemplo por la ubicación real de tu copia. Antes de borrarla, verifica que estás en el repositorio correcto:

```powershell
Get-Location
Test-Path .\pyproject.toml
Test-Path .\src\gamdl_lyrics_refresh
Test-Path .\src\gamdl_credits_refresh
Test-Path .\src\gamdl_metadata_refresh
```

Las tres comprobaciones deben devolver `True`.

## 2. Elimina el entorno virtual y el clon local

Cierra cualquier proceso que esté ejecutando la herramienta. Guarda fuera del repositorio cualquier archivo que quieras conservar. Después, desde la raíz del repositorio:

```powershell
$RepoPath = (Resolve-Path ".").Path
Set-Location $HOME
Remove-Item -LiteralPath $RepoPath -Recurse -Force
```

Esto elimina:
- El código de los tres módulos (Lyrics Refresh, Credits Refresh y Metadata Refresh).
- El entorno virtual `.venv` y la copia de Gamdl instalada como dependencia de este proyecto.
- El directorio `.git`, los archivos de documentación y las pruebas del clon local.
- Archivos temporales locales que estuvieran dentro del repositorio.

No elimina el repositorio remoto de GitHub ni los releases publicados (`v1.0.0`, `v2.0.0`, `v3.0.0` y `v3.0.1`).

Si tenías cambios locales sin publicar, esta operación también los elimina. Haz una copia antes cuando corresponda.

## 3. Elimina los logs generados por la herramienta (opcional)

El registro se crea en la raíz de la carpeta que procesaste. Para eliminar el log del directorio de pruebas predeterminado:

```powershell
Remove-Item -LiteralPath "D:\Pruebas\gamdl-lyrics-refresh-errors.log" -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath "D:\Pruebas\gamdl-credits-refresh-errors.log" -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath "D:\Pruebas\gamdl-metadata-refresh-errors.log" -Force -ErrorAction SilentlyContinue
```

Si ejecutaste cualquiera de las CLI en otras carpetas, revisa cada una y elimina manualmente los logs correspondientes (`gamdl-lyrics-refresh-errors.log`, `gamdl-credits-refresh-errors.log` o `gamdl-metadata-refresh-errors.log`) cuando estés seguro de que ya no los necesitas.

## 4. Decide qué hacer con los sidecars TTML (opcional)

La herramienta puede crear archivos `.ttml` junto a los M4A cuando faltan. No los borres de forma automática: algunos pueden existir desde antes o contener letras que quieras conservar.

Para revisar los TTML de una carpeta sin eliminarlos:

```powershell
Get-ChildItem -LiteralPath "D:\Pruebas" -Filter "*.ttml" -File -Recurse |
    Select-Object -ExpandProperty FullName
```

Elimina únicamente los sidecars que hayas identificado y confirmado que ya no necesitas. La desinstalación del programa no los elimina. Los metadatos y créditos añadidos a los M4A tampoco se revierten al quitar el software.

## 5. Qué no debes eliminar como parte de esta desinstalación

Los siguientes componentes son independientes y pueden ser utilizados por Gamdl u otros proyectos:

| Componente | Acción recomendada |
|---|---|
| **Python 3.14 administrado por uv** | Conservar. Otros entornos virtuales y herramientas de uv pueden depender de él. |
| **uv** | Conservar. Es el gestor de proyectos y herramientas Python del equipo, no parte de esta aplicación. |
| **Gamdl instalado con `uv tool install gamdl`** | Conservar si lo utilizas en otros flujos. Es independiente de la copia instalada dentro del `.venv` de este repositorio. |
| **`%USERPROFILE%\.gamdl\config.yml`** | Conservar. Es la configuración compartida de Gamdl, incluida la autenticación. |
| Cookies, Media User Token y configuración de Wrapper v2 | Conservar salvo que quieras retirar también esos métodos de autenticación de Gamdl. |
| Archivos M4A y sus TTML | Conservar; son datos de tu biblioteca musical. |

**No ejecutes `uv python uninstall 3.14` como parte de este procedimiento.** Quitar el intérprete puede romper otros entornos de uv que lo utilicen.

La instalación independiente de Gamdl puede desinstalarse por separado, únicamente si has decidido dejar de usarla en todos tus proyectos:

```powershell
uv tool uninstall gamdl
```

Ese comando no es necesario para quitar Gamdl Lyrics Refresh; elimina la herramienta global Gamdl, no solo la dependencia alojada en el `.venv` que ya borraste.

Tampoco ejecutes `uv cache clean` para desinstalar esta aplicación. La caché de uv es compartida con otros proyectos y su limpieza no es necesaria para eliminar el clon ni su entorno virtual.

## 6. Los cambios ya escritos en la música no se revierten al desinstalar

Las herramientas pueden haber:
- Escrito letras LRC en el metadato MP4 `©lyr`.
- Creado sidecars TTML.
- Añadido o actualizado átomos estándares y freeform de metadata/créditos.

Eliminar el programa **no restaura los metadatos originales de los M4A ni borra esos TTML**. La aplicación no mantiene copias de seguridad automáticas. Para revertir un M4A modificado, utiliza la copia de seguridad que hayas creado antes de usar `--apply`, o restaura manualmente los metadatos con una herramienta compatible.

## 7. Comprobación final

Verifica que la carpeta del clon y su entorno virtual ya no existan:

```powershell
Test-Path "D:\Projects\FORKTESTS"
Test-Path "D:\Projects\FORKTESTS\.venv"
```

Sustituye `D:\Projects\FORKTESTS` por tu ruta real. Ambos resultados deben ser `False`.

La herramienta queda desinstalada del equipo. Python, uv, Gamdl global y los datos de la biblioteca permanecen intactos salvo que los hayas retirado deliberadamente por separado.


## 8. Log de la versión unificada

La versión 3.0.1 puede crear gamdl-metadata-refresh-errors.log en la raíz de la carpeta procesada. El log registra por separado los fallos de Lyrics y Credits y permanece fuera del clon. Si ya no lo necesitas, elimínalo después de revisar el contenido:

~~~powershell
Remove-Item -LiteralPath "D:\Pruebas\gamdl-metadata-refresh-errors.log" -Force -ErrorAction SilentlyContinue
~~~

Eliminar el log no modifica los M4A ni los sidecars TTML.
