param(
    [switch]$Stop,
    [switch]$NoBrowser,
    [switch]$NoZonos,
    [switch]$NoFrontend,
    [int]$ApiPort = 8787,
    [int]$WebPort = 5173,
    [int]$ZonosPort = 9931
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$RunDir = Join-Path $Root 'studio\data\run'
$LogDir = Join-Path $Root 'studio\data\logs'
New-Item -ItemType Directory -Force -Path $RunDir, $LogDir | Out-Null

function Test-Port {
    param([int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        $ok = $iar.AsyncWaitHandle.WaitOne(400)
        if ($ok) { $client.EndConnect($iar) }
        return [bool]$ok
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Test-Http {
    param([string]$Url)
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 4
        return ([int]$response.StatusCode -ge 200 -and [int]$response.StatusCode -lt 500)
    } catch {
        return $false
    }
}

function Wait-ForHttp {
    param([string]$Url, [int]$Seconds)
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-Http $Url) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Stop-FromPidFile {
    param([string]$Name)
    $file = Join-Path $RunDir "$Name.pid"
    if (-not (Test-Path $file)) { return $false }
    $processId = (Get-Content $file -ErrorAction SilentlyContinue | Select-Object -First 1)
    Remove-Item $file -Force -ErrorAction SilentlyContinue
    if ($processId -match '^\d+$') {
        & taskkill.exe /PID $processId /T /F *> $null
        return ($LASTEXITCODE -eq 0)
    }
    return $false
}

function Start-Detached {
    param(
        [string]$FilePath,
        [string[]]$ArgumentList,
        [string]$WorkingDirectory,
        [string]$LogName,
        [string]$PidName
    )
    $outLog = Join-Path $LogDir "$LogName.out.log"
    $errLog = Join-Path $LogDir "$LogName.err.log"
    $process = Start-Process -FilePath $FilePath -ArgumentList $ArgumentList `
        -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Set-Content -Path (Join-Path $RunDir "$PidName.pid") -Value $process.Id -Encoding ascii
    return $process
}

if ($Stop) {
    Write-Host 'Deteniendo AIbook Studio...'
    $stopped = $false
    if (Stop-FromPidFile 'frontend') { Write-Host '  Frontend detenido'; $stopped = $true }
    if (Stop-FromPidFile 'api') { Write-Host '  API detenida'; $stopped = $true }
    if (-not $stopped) { Write-Host '  No habia procesos iniciados por el lanzador.' }
    exit 0
}

Write-Host 'AIbook Studio'
Write-Host "  Carpeta: $Root"

# Optional local director. Offline rules remain available.
$directionFile = Join-Path $env:LOCALAPPDATA 'AIbook\direction.json'
if (-not $env:AIBOOK_OLLAMA_MODEL -and (Test-Path -LiteralPath $directionFile)) {
    try {
        $direction = Get-Content -Raw -LiteralPath $directionFile | ConvertFrom-Json
        if ($direction.ollama -and -not (Test-Port 11434)) {
            $env:OLLAMA_HOST = '127.0.0.1:11434'
            $env:OLLAMA_NO_CLOUD = '1'
            Start-Process -FilePath $direction.ollama -ArgumentList 'serve' -WindowStyle Hidden
        }
        $env:AIBOOK_OLLAMA_MODEL = $direction.model
    } catch { Write-Warning 'Se usaran reglas locales de direccion.' }
}

# 1) ZONOS3-Mini (opcional, se abre en su propia ventana)
if (-not $NoZonos) {
    if (Test-Port $ZonosPort) {
        Write-Host "  ZONOS3-Mini ya activo en http://127.0.0.1:$ZonosPort"
    } else {
        $zonosScript = $null
        foreach ($candidate in @(
            $env:AIBOOK_ZONOS_SCRIPT,
            (Join-Path $PSScriptRoot 'start-zonos.ps1'),
            (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Projects\TTS\scripts\start-zonos.ps1')
        )) {
            if ($candidate -and (Test-Path $candidate)) { $zonosScript = $candidate; break }
        }
        if ($zonosScript) {
            Write-Host '  Iniciando ZONOS3-Mini en una ventana nueva...'
            Start-Process -FilePath 'powershell.exe' -ArgumentList @(
                '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $zonosScript + '"')
            ) | Out-Null
        } else {
            Write-Host '  AVISO: ZONOS3-Mini no esta activo y no se encontro start-zonos.ps1.'
            Write-Host '         Define AIBOOK_ZONOS_SCRIPT con la ruta del script si lo tienes en otra carpeta.'
        }
    }
}

# 2) API del Studio
$apiReady = $false
if (Test-Port $ApiPort) {
    Write-Host "  API ya activa en http://127.0.0.1:$ApiPort"
    $apiReady = Test-Http "http://127.0.0.1:$ApiPort/api/ping"
} else {
    $python = Join-Path $Root '.venv-studio\Scripts\python.exe'
    if (-not (Test-Path $python)) {
        $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
        if ($pythonCmd) {
            $python = $pythonCmd.Source
        } else {
            Write-Host 'ERROR: no se encontro Python del Studio (.venv-studio).'
            Write-Host '  python -m venv .venv-studio'
            Write-Host '  .venv-studio\Scripts\python.exe -m pip install -r studio\requirements.txt'
            exit 1
        }
    }
    Write-Host "  Iniciando API en http://127.0.0.1:$ApiPort ..."
    Start-Detached -FilePath $python -ArgumentList @(
        'studio/cli.py', 'serve', '--host', '127.0.0.1', '--port', "$ApiPort"
    ) -WorkingDirectory $Root -LogName 'api' -PidName 'api' | Out-Null
    $apiReady = Wait-ForHttp "http://127.0.0.1:$ApiPort/api/ping" 30
}

# 3) Frontend (Vite) con AIbook Studio
$frontendReady = $false
if (-not $NoFrontend) {
    $frontendDir = Join-Path $Root 'qwen3-tts-frontend'
    if (Test-Port $WebPort) {
        Write-Host "  Frontend ya activo en http://127.0.0.1:$WebPort"
        $frontendReady = Test-Http "http://127.0.0.1:$WebPort/studio"
    } elseif (-not (Test-Path (Join-Path $frontendDir 'node_modules'))) {
        Write-Host '  AVISO: falta qwen3-tts-frontend\node_modules.'
        Write-Host '         Ejecuta: cd qwen3-tts-frontend && npm install'
    } else {
        $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
        if (-not $npm) { $npm = Get-Command npm -ErrorAction SilentlyContinue }
        if (-not $npm) {
            Write-Host '  AVISO: no se encontro npm; el frontend no se inicia.'
        } else {
            $shell = $env:ComSpec
            if (-not $shell) { $shell = 'cmd.exe' }
            Write-Host "  Iniciando frontend en http://127.0.0.1:$WebPort ..."
            Start-Detached -FilePath $shell -ArgumentList @(
                '/d', '/c', 'npm', 'run', 'dev', '--', '--host', '127.0.0.1', '--port', "$WebPort"
            ) -WorkingDirectory $frontendDir -LogName 'frontend' -PidName 'frontend' | Out-Null
            $frontendReady = Wait-ForHttp "http://127.0.0.1:$WebPort/studio" 45
        }
    }
}

# 4) Abrir el Studio en el navegador
if (-not $NoBrowser) {
    if ($frontendReady) {
        Write-Host "  Abriendo http://127.0.0.1:$WebPort/studio"
        Start-Process "http://127.0.0.1:$WebPort/studio" | Out-Null
    } elseif ($apiReady) {
        Write-Host "  AVISO: el frontend no esta listo; la API responde en http://127.0.0.1:$ApiPort/docs"
    }
}

Write-Host ''
Write-Host 'Estado:'
if ($apiReady) {
    Write-Host "  API     : http://127.0.0.1:$ApiPort  (docs: http://127.0.0.1:$ApiPort/docs)"
} else {
    Write-Host "  API     : sin respuesta (revisa $LogDir\api.*.log)"
}
if ($frontendReady) {
    Write-Host "  Studio  : http://127.0.0.1:$WebPort/studio"
} else {
    Write-Host '  Studio  : no disponible'
}
Write-Host "  Logs    : $LogDir"
Write-Host '  Detener : powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch-aibook.ps1 -Stop'

if (-not $apiReady -and -not $frontendReady) { exit 1 }
exit 0
