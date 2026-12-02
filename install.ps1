[CmdletBinding()]
param([string]$Destination = (Join-Path $env:LOCALAPPDATA 'Programs\Game Studio'), [switch]$SkipShortcut)
$ErrorActionPreference = 'Stop'
$runtime = (Get-Command python -CommandType Application | Select-Object -First 1).Source
& $runtime -c 'import sys, tkinter, sqlite3; sys.exit(0 if sys.version_info >= (3,11) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 or later with Tcl/Tk support.' }
$windowed = Join-Path (Split-Path $runtime) 'pythonw.exe'
if (-not (Test-Path -LiteralPath $windowed)) { throw 'The Python installation needs pythonw.exe.' }
$package = Join-Path $Destination 'atelier'
New-Item -ItemType Directory -Force -Path $package | Out-Null
Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'atelier') -File |
    Where-Object { $_.Extension -in '.py', '.png', '.cs', '.xaml' } |
    Copy-Item -Destination $package -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'game_studio.py') -Destination $Destination -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'README.md') -Destination $Destination -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'atelier/web') -Destination $package -Recurse -Force
foreach ($launcher in 'Launch Game Studio.cmd', 'Launch Studio.cmd') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $launcher) -Destination $Destination -Force
}
if (-not $SkipShortcut) {
    $programs = [Environment]::GetFolderPath('Programs')
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut((Join-Path $programs 'Game Studio.lnk'))
    $shortcut.TargetPath = $windowed
    $shortcut.Arguments = '-m game_studio'
    $shortcut.WorkingDirectory = $Destination
    $shortcut.Save()
}
Write-Output "Installed Game Studio in $Destination"


