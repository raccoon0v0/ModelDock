#requires -Version 5.1
<#
Build a portable, single-folder Windows release of ModelDock.

Example:
  powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1 -Python "D:\dsh-home\python\python.exe"

Only the UI and its runtime are packaged. Models, llama-server binaries and
user configuration are not placed in the release directory.
#>
[CmdletBinding()]
param(
    [string]$Python = 'python',
    [string]$Version = '1.1.1'
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$release = Join-Path $project 'release'
$distDir = Join-Path $release 'ModelDock'
$archive = Join-Path $release "ModelDock-v$Version-win64.zip"
$specDir = Join-Path $project 'build'
$workDir = Join-Path $project 'build\pyinstaller-work'
$icon = Join-Path $project 'assets\app.ico'
$assets = Join-Path $project 'assets'
$entry = Join-Path $project 'main.py'

foreach ($required in @($Python, (Join-Path $project 'main.py'), $icon)) {
    if ($required -ne 'python' -and -not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Required input is missing: $required"
    }
}
if (Get-Process -Name 'ModelDock' -ErrorAction SilentlyContinue) {
    throw 'ModelDock is running. Close its window before rebuilding so release files are not locked.'
}

New-Item -ItemType Directory -Force -Path $release, $specDir | Out-Null
if (Test-Path -LiteralPath $archive) {
    Remove-Item -LiteralPath $archive -Force
}
if (Test-Path -LiteralPath $distDir) {
    # Files copied from a read-only artifact can keep that attribute; clear it
    # so PyInstaller can recreate its own output directory cleanly.
    Get-ChildItem -LiteralPath $distDir -Recurse -Force | ForEach-Object { $_.Attributes = 'Normal' }
    (Get-Item -LiteralPath $distDir -Force).Attributes = 'Directory'
    Remove-Item -LiteralPath $distDir -Recurse -Force
}

# PyInstaller removes/recreates the onedir output with --noconfirm.
& $Python -m PyInstaller `
    --noconfirm --clean --onedir --windowed `
    --name 'ModelDock' `
    --icon $icon `
    --add-data "$assets;assets" `
    --paths $project `
    --distpath $release `
    --workpath $workDir `
    --specpath $specDir `
    $entry
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$exe = Join-Path $distDir 'ModelDock.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw 'PyInstaller completed without producing ModelDock.exe'
}

# Keep user data from ever being swept into a redistributable archive.
$forbidden = Join-Path $distDir 'data'
if (Test-Path -LiteralPath $forbidden) {
    Remove-Item -LiteralPath $forbidden -Recurse -Force
}
foreach ($name in @('README.md', 'LICENSE', 'THIRD_PARTY_NOTICES.txt')) {
    Copy-Item -LiteralPath (Join-Path $project $name) -Destination (Join-Path $distDir $name) -Force
}
$licenseOut = Join-Path $distDir 'licenses'
New-Item -ItemType Directory -Force -Path $licenseOut | Out-Null
Copy-Item -Path (Join-Path $project 'licenses\*') -Destination $licenseOut -Force
$docsOut = Join-Path $distDir 'docs'
New-Item -ItemType Directory -Force -Path $docsOut | Out-Null
foreach ($name in @('preview.webp', 'VERIFICATION.md')) {
    $docFile = Join-Path $project "docs\$name"
    if (-not (Test-Path -LiteralPath $docFile -PathType Leaf)) {
        throw "Release document is missing: $docFile"
    }
    Copy-Item -LiteralPath $docFile -Destination (Join-Path $docsOut $name) -Force
}

Compress-Archive -LiteralPath $distDir -DestinationPath $archive -CompressionLevel Optimal -Force
if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
    throw 'Release archive was not created'
}

$hash = Get-FileHash -Algorithm SHA256 -LiteralPath $archive
$size = [math]::Round((Get-Item -LiteralPath $archive).Length / 1MB, 2)
Write-Host "Built: $archive"
Write-Host "Archive size: $size MB"
Write-Host "SHA256: $($hash.Hash)"
