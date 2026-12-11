param(
    [string]$Distro = 'Ubuntu',
    [ValidateSet('all', 'openabc', 'epfl')][string]$Dataset = 'all',
    [switch]$ListCircuits,
    [string[]]$Circuit = @(),
    [string]$Manifest = '',
    [int[]]$Patterns = @(4096, 65536),
    [int[]]$Threads = @(8),
    [int[]]$TileWords = @(8),
    [int[]]$Groups = @(4),
    [ValidateSet('fixed', 'adaptive', 'autotune')][string]$CpuPolicy = 'fixed',
    [ValidateRange(1,9)][int]$CpuTuneRepeats = 3,
    [ValidateRange(1,1073741824)][int]$CpuMinGateWords = 131072,
    [string[]]$MpiConfig = @(),
    [int]$Warmup = 3,
    [int]$Repeat = 10,
    [string]$RunId = '',
    [switch]$IncludeOriginalScalar,
    [switch]$NoBuild
)
$ErrorActionPreference = 'Stop'
$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$arguments = @('-d', $Distro, '--cd', $repoRoot, '--', 'python3', 'benchmarks/compare_with_abc.py', '--dataset', $Dataset)
if ($ListCircuits) {
    $arguments += '--list-circuits'
} else {
    if (-not $Circuit.Count -and -not $Manifest) { throw 'Use -Circuit, -Manifest or -ListCircuits.' }
    if ($Circuit.Count) { $arguments += '--circuit'; $arguments += $Circuit }
    if ($Manifest) { $arguments += @('--manifest', $Manifest) }
    $arguments += '--patterns'; $arguments += @($Patterns | ForEach-Object { [string]$_ })
    $arguments += '--threads'; $arguments += @($Threads | ForEach-Object { [string]$_ })
    $arguments += '--tile-words'; $arguments += @($TileWords | ForEach-Object { [string]$_ })
    $arguments += '--groups'; $arguments += @($Groups | ForEach-Object { [string]$_ })
    $arguments += @('--cpu-policy', $CpuPolicy)
    $arguments += @('--cpu-tune-repeats', [string]$CpuTuneRepeats)
    $arguments += @('--cpu-min-gate-words', [string]$CpuMinGateWords)
    if ($MpiConfig.Count) { $arguments += '--mpi-config'; $arguments += $MpiConfig }
    $arguments += @('--warmup', [string]$Warmup, '--repeat', [string]$Repeat)
    if ($RunId) { $arguments += @('--run-id', $RunId) }
    if ($IncludeOriginalScalar) { $arguments += '--include-original-scalar' }
    if ($NoBuild) { $arguments += '--no-build' }
}
# Circuit/manifest filesystem paths supplied here must be Linux/WSL paths or
# repository-relative paths. Catalog IDs such as openabc:i10 work directly.
& wsl.exe @arguments
if ($LASTEXITCODE -ne 0) { throw "Comparison exited with status $LASTEXITCODE" }
