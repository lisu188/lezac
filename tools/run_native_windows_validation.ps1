param(
    [string]$BuildDir = "build-win-codex-vs3",
    [string]$Configuration = "Debug",
    [string]$VcpkgRoot = "C:\vcpkg",
    [string]$VsDevCmd = "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat",
    [string]$Sdl3Dir = "",
    [string]$Generator = "Visual Studio 17 2022",
    [string]$Platform = "x64",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$env:SDL_AUDIODRIVER = "dummy"
$env:SDL_AUDIO_DRIVER = "dummy"

function Require-Path($Path, $Label) {
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "missing $Label`: $Path"
    }
}

function Set-SinglePathVariable {
    $vars = [System.Environment]::GetEnvironmentVariables("Process")
    $pathValue = $vars["Path"]
    if ([string]::IsNullOrEmpty($pathValue)) {
        $pathValue = $vars["PATH"]
    }
    [System.Environment]::SetEnvironmentVariable("PATH", $null, "Process")
    [System.Environment]::SetEnvironmentVariable("Path", $pathValue, "Process")
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Require-Path $VsDevCmd "Visual Studio developer command"
if ([string]::IsNullOrEmpty($Sdl3Dir)) {
    $Sdl3Dir = Join-Path $VcpkgRoot "installed\$Platform-windows\share\sdl3"
}
Require-Path $Sdl3Dir "SDL3 CMake package directory"
if (-not ((Test-Path -LiteralPath (Join-Path $Sdl3Dir "SDL3Config.cmake")) -or
          (Test-Path -LiteralPath (Join-Path $Sdl3Dir "sdl3-config.cmake")))) {
    throw "No SDL3 CMake config under $Sdl3Dir"
}

Set-SinglePathVariable
$buildPath = if ([System.IO.Path]::IsPathRooted($BuildDir)) { $BuildDir } else { Join-Path $repoRoot $BuildDir }
$vsInstance = (Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $VsDevCmd))).Replace("\", "/")
$sdlConfig = (Resolve-Path -LiteralPath $Sdl3Dir).Path.Replace("\", "/")

Push-Location $repoRoot
try {
    & cmake -S . -B $buildPath -G $Generator -A $Platform -T "host=$Platform" "-DSDL3_DIR=$sdlConfig" "-DCMAKE_GENERATOR_INSTANCE=$vsInstance" -DBUILD_TESTING=ON
    if ($LASTEXITCODE -ne 0) { throw "cmake configure failed ($LASTEXITCODE)" }

    $targets = @()
    if ($SkipTests) { $targets = @("--target", "lezac_cpp") }
    & cmake --build $buildPath --config $Configuration --parallel 2 @targets
    if ($LASTEXITCODE -ne 0) { throw "cmake build failed ($LASTEXITCODE)" }

    $buildOutputDir = Join-Path $buildPath $Configuration
    $builtExe = Join-Path $buildOutputDir "lezac_cpp.exe"
    Require-Path $builtExe "built executable"
    $sourceSdlRuntime = Get-Content -LiteralPath (Join-Path $buildPath "sdl3-runtime-$Configuration.txt") -Raw
    $builtSdlRuntime = Join-Path $buildOutputDir (Split-Path -Leaf $sourceSdlRuntime)
    Require-Path $builtSdlRuntime "built SDL3 runtime copy"
    if ((Get-FileHash -LiteralPath $sourceSdlRuntime).Hash -ne (Get-FileHash -LiteralPath $builtSdlRuntime).Hash) {
        throw "SDL3 runtime differs from linked target"
    }

    if (-not $SkipTests) {
        & ctest --test-dir $buildPath -C $Configuration --output-on-failure --no-tests=error
        if ($LASTEXITCODE -ne 0) {
            throw "ctest failed ($LASTEXITCODE)"
        }
    }

    Write-Output "native_windows_validation=ok build_dir=$BuildDir configuration=$Configuration runnable_exe=`"$builtExe`" sdl3_runtime=1 tests=$([int](-not $SkipTests))"
} finally {
    Pop-Location
}
