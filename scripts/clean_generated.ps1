[CmdletBinding()]
param([switch]$Execute)
$ErrorActionPreference = 'Stop'
$workspace = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$prefix = $workspace + [System.IO.Path]::DirectorySeparatorChar
$tracked = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
git -C $workspace ls-files | ForEach-Object { [void]$tracked.Add($_.Replace('\','/')) }
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect tracked files' }
$files = @{}
$directories = @{}
function Assert-LocalPath([string]$path) {
    $absolute = [System.IO.Path]::GetFullPath($path)
    if (-not $absolute.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Target outside workspace: $absolute"
    }
    return $absolute
}
function Add-GeneratedFile($file) {
    $absolute = Assert-LocalPath $file.FullName
    if ($file.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { throw "Linked file: $absolute" }
    $relative = $absolute.Substring($prefix.Length).Replace('\','/')
    if ($tracked.Contains($relative)) { throw "Refusing to delete tracked file: $relative" }
    $files[$absolute] = $file.Length
}
$roots = @('build','build-logs','results')
foreach ($parent in @('benchmarks','scripts')) {
    $cacheDirectories = @(Get-ChildItem -LiteralPath (Join-Path $workspace $parent) -Directory -Recurse -Force |
        Where-Object { $_.Name -eq '__pycache__' })
    foreach ($cache in $cacheDirectories) { $roots += $cache.FullName.Substring($prefix.Length) }
}
foreach ($relative in $roots) {
    $absolute = Assert-LocalPath (Join-Path $workspace $relative)
    if (-not (Test-Path -LiteralPath $absolute)) { continue }
    $root = Get-Item -LiteralPath $absolute -Force
    if ($root.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { throw "Linked root: $absolute" }
    $entries = @(Get-ChildItem -LiteralPath $absolute -Force -Recurse)
    if (@($entries | Where-Object { $_.Attributes -band [System.IO.FileAttributes]::ReparsePoint }).Count) {
        throw "Linked entry inside generated directory: $absolute"
    }
    $directories[$absolute] = $true
    foreach ($entry in $entries) {
        if ($entry.PSIsContainer) { $directories[(Assert-LocalPath $entry.FullName)] = $true }
        else { Add-GeneratedFile $entry }
    }
}
# Filter actual FileInfo extensions. Do not combine -LiteralPath and -Include.
if (@(Get-ChildItem -LiteralPath (Join-Path $workspace 'src') -Recurse -Force |
    Where-Object { $_.Attributes -band [System.IO.FileAttributes]::ReparsePoint }).Count) {
    throw 'Linked entry in src; inspect it manually before cleaning objects'
}
$objects = @(Get-ChildItem -LiteralPath (Join-Path $workspace 'src') -Recurse -File |
    Where-Object { $_.Extension.ToLowerInvariant() -in @('.o','.d') })
foreach ($file in $objects) { Add-GeneratedFile $file }
foreach ($name in @('abc','demo','runabc','libabc.a','arch_flags','abc.history','demo.o','runabc.o','result.blif')) {
    $absolute = Assert-LocalPath (Join-Path $workspace $name)
    if (Test-Path -LiteralPath $absolute -PathType Leaf) { Add-GeneratedFile (Get-Item -LiteralPath $absolute -Force) }
}
$total = ($files.Values | Measure-Object -Sum).Sum
if ($Execute) {
    # Each deletion is a verified, untracked file; directories are removed only
    # after they are empty. No recursive deletion command is used.
    foreach ($path in $files.Keys) { Remove-Item -LiteralPath $path -Force }
    foreach ($path in ($directories.Keys | Sort-Object Length -Descending)) {
        if (-not (Get-ChildItem -LiteralPath $path -Force | Select-Object -First 1)) {
            Remove-Item -LiteralPath $path -Force
        }
    }
}
[pscustomobject]@{
    Mode = $(if ($Execute) { 'Deleted' } else { 'Preview' })
    Files = $files.Count
    GiB = [math]::Round($total / 1GB, 3)
    TrackedFilesSelected = 0
}
