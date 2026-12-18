param(
    [string]$Name = 'AIbook Studio'
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Target = Join-Path $Root 'AIbook Studio.exe'

if (-not (Test-Path $Target)) {
    & (Join-Path $PSScriptRoot 'build-launcher.ps1')
    if (-not (Test-Path $Target)) { exit 1 }
}

$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop ($Name + '.lnk')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $Target
$shortcut.WorkingDirectory = $Root
$shortcut.Description = 'AIbook Studio - Editor de audio por texto'
$icon = Join-Path $Root 'assets\aibook-logo.ico'
if (-not (Test-Path $icon)) {
    $icon = Join-Path $Root 'qwen3-tts-frontend\public\favicon.ico'
}
if (Test-Path $icon) {
    $shortcut.IconLocation = "$icon,0"
}
$shortcut.Save()
Write-Host "Acceso directo creado: $shortcutPath"
