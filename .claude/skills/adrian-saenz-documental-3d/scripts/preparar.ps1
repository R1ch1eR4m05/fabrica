# Prepara la skill en Windows.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File preparar.ps1 [--comprobar]
#
# Busca un Python 3.10-3.13 de verdad (no el atajo de la Microsoft Store). Si el ordenador no
# tiene ninguno, descarga uno propio para la skill con uv (sin permisos de administrador ni
# instaladores) dentro de su carpeta, y ejecuta instalar.py con los mismos argumentos.
# Con --comprobar no descarga nada: solo informa.

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch {}

$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$instalar = Join-Path $scripts 'instalar.py'
if ($env:DOCUMENTAL_HOME) { $homeSkill = $env:DOCUMENTAL_HOME }
else { $homeSkill = Join-Path $env:LOCALAPPDATA 'adrian-saenz-documental' }
New-Item -ItemType Directory -Force -Path $homeSkill | Out-Null
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$comprobar = $args -contains '--comprobar'
$forzarUv = $env:DOCUMENTAL_FORZAR_UV -eq '1'
$uvVersion = '0.12.22'   # version probada de uv (las opciones --no-bin, --no-registry y --system existen en ella)

function Test-Python([string]$exe, [string[]]$antes) {
    # Un Python vale si es 3.10-3.13, tiene venv y ensurepip y no es el de la Microsoft Store.
    if (-not $exe) { return $false }
    if (-not $antes) { $antes = @() }
    $codigo = "import sys, venv, ensurepip; v = sys.version_info[:2]; ok = (3, 10) <= v <= (3, 13) and 'WindowsApps' not in sys.executable; print('SI' if ok else 'NO')"
    try {
        $salida = & $exe @antes -c $codigo 2>$null
        return ($LASTEXITCODE -eq 0 -and ("$salida".Trim() -eq 'SI'))
    } catch { return $false }
}

function Find-Python {
    # Devuelve @{ exe = ...; antes = @(...) } o $null.
    $venvPy = Join-Path $homeSkill '.venv\Scripts\python.exe'
    if ((Test-Path $venvPy) -and (Test-Python $venvPy @())) { return @{ exe = $venvPy; antes = @() } }
    if (-not $forzarUv) {
        $py = Get-Command py -ErrorAction SilentlyContinue
        if ($py) {
            foreach ($v in '-3.13', '-3.12', '-3.11', '-3.10') {
                if (Test-Python $py.Source @($v)) { return @{ exe = $py.Source; antes = @($v) } }
            }
        }
        $candidatos = @()
        foreach ($n in 'python', 'python3') {
            $candidatos += @(Get-Command $n -All -ErrorAction SilentlyContinue |
                Where-Object { $_.Source -and $_.Source -notlike '*WindowsApps*' } | ForEach-Object { $_.Source })
        }
        foreach ($v in '313', '312', '311', '310') {
            $candidatos += Join-Path $env:LOCALAPPDATA "Programs\Python\Python$v\python.exe"
            $candidatos += "C:\Program Files\Python$v\python.exe"
            $candidatos += "C:\Python$v\python.exe"
        }
        foreach ($c in $candidatos) {
            if ($c -and (Test-Path $c) -and (Test-Python $c @())) { return @{ exe = $c; antes = @() } }
        }
    }
    # El Python propio que dejó uv en una instalación anterior
    $propio = Get-ChildItem -Path (Join-Path $homeSkill 'python') -Filter python.exe -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($propio -and (Test-Python $propio.FullName @())) { return @{ exe = $propio.FullName; antes = @() } }
    return $null
}

function Get-PythonPropio {
    # Descarga uv (un único ejecutable) y con él un Python 3.12 para la skill.
    if ($env:PROCESSOR_ARCHITEW6432 -eq 'ARM64' -or $env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $arq = 'aarch64' }
    else { $arq = 'x86_64' }
    $bin = Join-Path $homeSkill 'bin'
    $uv = Join-Path $bin 'uv.exe'
    if (-not (Test-Path $uv)) {
        Write-Host "[preparar] este ordenador no tiene un Python que valga: descargo uno propio para la skill"
        New-Item -ItemType Directory -Force -Path $bin | Out-Null
        $zip = Join-Path $homeSkill 'uv.zip'
        $tmp = Join-Path $homeSkill 'uv.tmp'
        # La version probada; solo si esa descarga falla, la ultima publicada
        $urls = @("https://github.com/astral-sh/uv/releases/download/$uvVersion/uv-$arq-pc-windows-msvc.zip",
                  "https://github.com/astral-sh/uv/releases/latest/download/uv-$arq-pc-windows-msvc.zip")
        $bajado = $false
        foreach ($url in $urls) {
            for ($i = 1; $i -le 3 -and -not $bajado; $i++) {
                try { Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing; $bajado = $true }
                catch { Start-Sleep -Seconds (3 * $i) }
            }
            if ($bajado) { break }
        }
        if (-not $bajado) { Write-Host "[preparar] ERROR: no se pudo descargar uv ($url)"; return $null }
        if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
        Expand-Archive -Path $zip -DestinationPath $tmp -Force
        $exe = Get-ChildItem -Path $tmp -Filter uv.exe -Recurse | Select-Object -First 1
        if (-not $exe) { Write-Host "[preparar] ERROR: el paquete de uv no trae uv.exe"; return $null }
        Copy-Item $exe.FullName $uv -Force
        Remove-Item -Recurse -Force $tmp, $zip -ErrorAction SilentlyContinue
    }
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $homeSkill 'python'
    $env:UV_CACHE_DIR = Join-Path $homeSkill 'cache\uv'
    $env:UV_PYTHON_PREFERENCE = 'only-managed'
    Write-Host "[preparar] descargando Python 3.12 para la skill"
    # --no-bin y --no-registry: nada fuera de la carpeta de la skill (ni ~/.local/bin ni el registro)
    & $uv python install 3.12 --no-bin --no-registry 2>&1 | ForEach-Object { Write-Host "$_" }
    # --system: que no devuelva el entorno virtual de un proyecto del usuario
    $ruta = & $uv python find 3.12 --system 2>$null | Select-Object -First 1
    if ($ruta) { $ruta = "$ruta".Trim() }
    if ($ruta -and (Test-Path $ruta) -and (Test-Python $ruta @())) { return @{ exe = $ruta; antes = @() } }
    Write-Host "[preparar] ERROR: uv no pudo dejar un Python que funcione"
    return $null
}

$encontrado = Find-Python
if (-not $encontrado) {
    if ($comprobar) {
        $informe = [ordered]@{
            listo = $false; faltan = @('python>=3.10'); home = $homeSkill
            nota = 'No hay un Python 3.10-3.13 que valga. Lanza este mismo comando sin --comprobar: descarga uno propio para la skill.'
        }
        $informe | ConvertTo-Json
        exit 0
    }
    $encontrado = Get-PythonPropio
    if (-not $encontrado) {
        Write-Host "[preparar] No pude conseguir Python. Instala Python 3.12 desde https://www.python.org/downloads/ (marca 'Add python.exe to PATH') y vuelve a intentarlo."
        exit 2
    }
}

$exe = $encontrado.exe
$antes = @($encontrado.antes)
& $exe @antes $instalar @args
exit $LASTEXITCODE
