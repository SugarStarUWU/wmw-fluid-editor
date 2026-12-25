param([string]$PythonExe = 'python', [switch]$SkipDependencies)
$ErrorActionPreference = 'Stop'
$editorRoot = Split-Path -Parent $PSScriptRoot
$buildRoot = Join-Path $env:TEMP 'wmw-studio-packaging'
if (-not $SkipDependencies) {
& $PythonExe -m pip install -r (Join-Path $editorRoot 'requirements.txt') pyinstaller
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
}
& $PythonExe -m PyInstaller --noconfirm --windowed --onefile --name FluidStudio --icon (Join-Path $editorRoot 'app/assets/studio.ico') --distpath $editorRoot --workpath (Join-Path $buildRoot 'work') --specpath $buildRoot --paths (Join-Path $editorRoot 'tools') --collect-all keystone --collect-all capstone --hidden-import elftools.elf.elffile --hidden-import PIL.Image --hidden-import miniaudio --hidden-import _miniaudio --hidden-import _cffi_backend (Join-Path $editorRoot 'app/editor.py')
if ($LASTEXITCODE -ne 0) { throw 'Editor packaging failed' }
