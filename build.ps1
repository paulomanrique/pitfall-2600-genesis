# build.ps1 — builds the ROM with SGDK (Windows / PowerShell).
# Usage:  .\build.ps1                         (build)
#         .\build.ps1 -Playtest               (build with infinite lives)
#         .\build.ps1 -GdkPath C:\SGDK        (override SGDK path)
#         .\build.ps1 clean                   (clean)

param([string]$target = "", [switch]$Playtest, [string]$GdkPath = "")

$ErrorActionPreference = "Stop"
$repo = $PSScriptRoot
$runningWindows = ($PSVersionTable.PSEdition -eq "Desktop") -or ($IsWindows -eq $true)

if ([string]::IsNullOrWhiteSpace($GdkPath)) {
    $GdkPath = $env:GDK
}
if ([string]::IsNullOrWhiteSpace($GdkPath)) {
    $GdkPath = if ($runningWindows) { "C:\SGDK" } else { "/opt/sgdk" }
}
$GdkPath = (Resolve-Path -LiteralPath $GdkPath -ErrorAction SilentlyContinue).Path
if ([string]::IsNullOrWhiteSpace($GdkPath)) {
    throw "SGDK path was not found. Set GDK or pass -GdkPath. Expected default: $(if ($runningWindows) { 'C:\SGDK' } else { '/opt/sgdk' })"
}

$makefile = Join-Path $GdkPath "makefile.gen"
if (-not (Test-Path -LiteralPath $makefile)) {
    throw "SGDK makefile was not found: $makefile"
}

$makeCandidates = @(
    (Join-Path (Join-Path $GdkPath "bin") "make.exe"),
    (Join-Path (Join-Path $GdkPath "bin") "make")
)
$makeExe = $makeCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $makeExe) {
    throw "SGDK make executable was not found under $GdkPath\bin"
}

function Invoke-SgdkMake {
    param([string[]]$ArgsList)
    & $makeExe -f $makefile @ArgsList
    if ($LASTEXITCODE -ne 0) {
        throw "SGDK make failed with exit code $LASTEXITCODE"
    }
}

# fetch the disassembly + regenerate assets when missing
if ($target -eq "") {
    if (-not (Test-Path "$repo\third_party\pitfall.asm")) {
        & "$repo\tools\fetch_asm.ps1"
        if ($LASTEXITCODE -ne 0) { exit 1 }
    }
    $gen = "$repo\src\gen\assets.c"
    $needGen = -not (Test-Path $gen)
    if (-not $needGen) {
        $genTime = (Get-Item $gen).LastWriteTime
        $deps = @("$repo\tools\gen_assets.py") + `
                (Get-ChildItem "$repo\remaster\harry\*.png", "$repo\remaster\bgskin\*.png", `
                               "$repo\remaster\props\*.png", "$repo\remaster\objects\*.png" `
                               -ErrorAction SilentlyContinue).FullName
        foreach ($d in $deps) {
            if ($d -and (Get-Item $d).LastWriteTime -gt $genTime) { $needGen = $true }
        }
    }
    if ($needGen) {
        python "$repo\tools\gen_assets.py"
        if ($LASTEXITCODE -ne 0) { throw "asset generation failed with exit code $LASTEXITCODE" }
        $forceClean = $true   # rebuild everything coherently against new assets
    }
}

$env:GDK = $GdkPath.Replace('\', '/')
if ($runningWindows) {
    $env:GDK_WIN = $GdkPath
    $jdk = Get-ChildItem "$env:ProgramFiles\Eclipse Adoptium\jdk-21*\bin\java.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($jdk) { $env:JAVA_HOME = $jdk.Directory.Parent.FullName }
}
$toolPath = Join-Path $GdkPath "bin"
$pathSep = [IO.Path]::PathSeparator
$env:Path = if ($env:JAVA_HOME) {
    "$toolPath$pathSep$(Join-Path $env:JAVA_HOME 'bin')$pathSep$env:Path"
} else {
    "$toolPath$pathSep$env:Path"
}

# -Playtest: deaths don't consume lives, for exploring the map. Released
# builds keep the original 3-life rule; host tests never see the flag.
$extraFlags = if ($Playtest) { "EXTRA_FLAGS=-DINFINITE_LIVES=1" } else { "EXTRA_FLAGS=" }

if ($forceClean) {
    Invoke-SgdkMake @("clean")
}
$buildArgs = @($extraFlags)
if (-not [string]::IsNullOrWhiteSpace($target)) {
    $buildArgs += $target
}
try {
    Invoke-SgdkMake $buildArgs
} catch {
    if ($target -ne "") { throw }
    # make sometimes dies with "empty string invalid as file name" on stale
    # out/ state; a clean retry recovers it
    Write-Host "make failed; retrying after clean"
    Invoke-SgdkMake @("clean")
    Invoke-SgdkMake $buildArgs
}
if ($target -eq "") {
    $r = Get-Item out\rom.bin
    Write-Host ("OK -> out/rom.bin ({0} KB)" -f [math]::Round($r.Length/1KB))
}
exit 0
