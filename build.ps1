# build.ps1 — builds the ROM with SGDK (Windows / PowerShell).
# Usage:  .\build.ps1          (build)
#         .\build.ps1 clean    (clean)

param([string]$target = "")

$repo = $PSScriptRoot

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
        if ($LASTEXITCODE -ne 0) { exit 1 }
        $forceClean = $true   # rebuild everything coherently against new assets
    }
}

$env:GDK     = "C:/SGDK"
$env:GDK_WIN = "C:\SGDK"
$jdk = Get-ChildItem "$env:ProgramFiles\Eclipse Adoptium\jdk-21*\bin\java.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($jdk) { $env:JAVA_HOME = $jdk.Directory.Parent.FullName }
$env:Path = "C:\SGDK\bin;$env:JAVA_HOME\bin;" + $env:Path

# remaster playtest switch: deaths don't consume lives (drop the flag to
# restore the faithful 3-life rule; host tests never see it)
$extraFlags = "EXTRA_FLAGS=-DINFINITE_LIVES=1"

if ($forceClean) {
    & "C:\SGDK\bin\make.exe" -f "C:\SGDK\makefile.gen" clean | Out-Null
}
& "C:\SGDK\bin\make.exe" -f "C:\SGDK\makefile.gen" $extraFlags $target
if ($LASTEXITCODE -ne 0 -and $target -eq "") {
    # make sometimes dies with "empty string invalid as file name" on stale
    # out/ state; a clean retry recovers it
    Write-Host "make failed; retrying after clean"
    & "C:\SGDK\bin\make.exe" -f "C:\SGDK\makefile.gen" clean | Out-Null
    & "C:\SGDK\bin\make.exe" -f "C:\SGDK\makefile.gen" $extraFlags
}
if ($LASTEXITCODE -eq 0 -and $target -eq "") {
    $r = Get-Item out\rom.bin
    Write-Host ("OK -> out/rom.bin ({0} KB)" -f [math]::Round($r.Length/1KB))
}
exit $LASTEXITCODE
