param(
    [string]$CaCertificate = (Join-Path $env:USERPROFILE 'company-brain-ca.crt'),
    [string]$Python = (Join-Path $PSScriptRoot '.venv\Scripts\python.exe')
)

$ErrorActionPreference = 'Stop'
$certificatePath = (Resolve-Path -LiteralPath $CaCertificate).Path
$certificate = (Get-Content -Raw -LiteralPath $certificatePath).Trim()
if ($certificate -cnotmatch '\A-----BEGIN CERTIFICATE-----\r?\n[A-Za-z0-9+/=\r\n]+-----END CERTIFICATE-----\z') {
    throw 'Supply a PEM file containing only the public lab CA certificate.'
}

$buildDirectory = Join-Path $PSScriptRoot '.windows-build'
$outputDirectory = Join-Path $PSScriptRoot 'dist'
$bundledCa = Join-Path $buildDirectory 'company-brain-ca.crt'
$app = Join-Path $PSScriptRoot 'company_brain_client\app.py'
$deviceFixture = Join-Path $PSScriptRoot 'tests\fixtures\laptop_lt_1042.json'
$opensslDirectory = & $Python -c 'import _ssl; from pathlib import Path; print(Path(_ssl.__file__).parent)'
if ($LASTEXITCODE -ne 0) {
    throw 'The build Python could not load its SSL extension.'
}

$opensslArguments = foreach ($pattern in @('libssl-3*.dll', 'libcrypto-3*.dll')) {
    $libraries = @(Get-ChildItem -LiteralPath $opensslDirectory -Filter $pattern -File)
    if ($libraries.Count -ne 1) {
        throw "Expected one $pattern in the build Python's DLL directory: $opensslDirectory"
    }
    '--add-binary'
    "$($libraries[0].FullName):."
}

New-Item -ItemType Directory -Force -Path $buildDirectory | Out-Null
Copy-Item -LiteralPath $certificatePath -Destination $bundledCa -Force

$originalPath = $env:PATH
try {
    # Prefer the same OpenSSL libraries that Python uses over copies on PATH.
    $env:PATH = "$opensslDirectory;$originalPath"
    & $Python -m PyInstaller --noconfirm --onefile --windowed --name 'Company Brain' `
        --add-data "${bundledCa}:." --add-data "${deviceFixture}:tests/fixtures" `
        @opensslArguments --specpath $buildDirectory `
        --workpath $buildDirectory --distpath $outputDirectory $app
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE."
    }
} finally {
    $env:PATH = $originalPath
}
