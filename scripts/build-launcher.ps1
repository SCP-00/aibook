param()

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Source = Join-Path $PSScriptRoot 'AIbookLauncher.cs'
$Output = Join-Path $Root 'AIbook Studio.exe'

$candidates = @(
    (Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'),
    (Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe')
)
$csc = $null
foreach ($candidate in $candidates) {
    if (Test-Path $candidate) { $csc = $candidate; break }
}
if (-not $csc) {
    Write-Host 'ERROR: no se encontro csc.exe (.NET Framework 4).'
    exit 1
}
if (-not (Test-Path $Source)) {
    Write-Host "ERROR: falta $Source"
    exit 1
}

$Icon = Join-Path $Root 'assets\aibook-logo.ico'
$buildArgs = @('/nologo', '/target:winexe', "/out:$Output", '/r:System.Windows.Forms.dll')
if (Test-Path $Icon) { $buildArgs += "/win32icon:$Icon" }
$buildArgs += $Source
& $csc @buildArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: no se pudo compilar el lanzador (codigo $LASTEXITCODE)."
    exit $LASTEXITCODE
}
Write-Host "Aplicacion creada: $Output"
