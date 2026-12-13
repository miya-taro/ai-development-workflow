#Requires -Version 5.1
<# Copy tool sources into a project; never put Copilot settings in its .github. #>
[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$ProjectPath)
$ErrorActionPreference = 'Stop'
$sourceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$projectRoot = [IO.Path]::GetFullPath($ProjectPath)
$targetRoot = Join-Path $projectRoot '.ai-workflow'
$manifestPath = Join-Path $targetRoot 'source-install.json'
$encoding = New-Object Text.UTF8Encoding($false)
function Get-FileDigest([byte[]]$Bytes) {
    $hasher = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($hasher.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $hasher.Dispose() }
}
$previousFiles = @{}
if (Test-Path -LiteralPath $manifestPath) {
    if ((Get-Item -LiteralPath $manifestPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked source manifest: $manifestPath" }
    $previous = [IO.File]::ReadAllText($manifestPath, $encoding) | ConvertFrom-Json
    if ($previous.schema -ne 1 -or $previous.kind -ne 'source') { throw "Unsupported source manifest: $manifestPath" }
    foreach ($property in $previous.files.PSObject.Properties) { $previousFiles[$property.Name] = $property.Value }
}
$folders = @('config', 'scripts', 'docs', 'templates', 'benchmarks', 'tests', 'examples')
$names = @('README.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md', 'TOOL-SELECTION.md', 'OUTPUT-TOOL-SELECTION.md', 'setup.ps1', 'env.ps1', '.gitignore', '.gitattributes')
$files = @()
foreach ($folder in $folders) {
    $files += Get-ChildItem -LiteralPath (Join-Path $sourceRoot $folder) -File -Recurse |
        Where-Object { $_.FullName -notmatch '[\\/](__pycache__|\.pytest_cache|build)[\\/]' -and $_.Name -ne 'cases_generated.h' }
}
foreach ($name in $names) { $files += Get-Item -LiteralPath (Join-Path $sourceRoot $name) }
$planned = @(); $hashes = [ordered]@{}
foreach ($file in ($files | Sort-Object FullName)) {
    $relative = $file.FullName.Substring($sourceRoot.Length + 1).Replace('\', '/')
    $destination = [IO.Path]::GetFullPath((Join-Path $targetRoot $relative))
    if (-not $destination.StartsWith($targetRoot.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw "Unexpected destination: $destination" }
    $ancestor = $destination
    while ($ancestor) {
        if (Test-Path -LiteralPath $ancestor) {
            $item = Get-Item -LiteralPath $ancestor -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked destination: $ancestor" }
            if (($ancestor -eq $destination -and $item.PSIsContainer) -or ($ancestor -ne $destination -and -not $item.PSIsContainer)) { throw "Destination conflict: $ancestor" }
        }
        $ancestor = [IO.Path]::GetDirectoryName($ancestor)
    }
    $bytes = [IO.File]::ReadAllBytes($file.FullName); $hash = Get-FileDigest $bytes; $hashes[$relative] = $hash
    if (Test-Path -LiteralPath $destination) {
        $existing = Get-FileDigest ([IO.File]::ReadAllBytes($destination))
        if ($existing -eq $hash) { continue }
        if ($existing -ne $previousFiles[$relative]) { throw "Existing source differs: $destination. No files changed." }
    }
    $planned += [PSCustomObject]@{Path = $destination; Bytes = $bytes}
}
foreach ($file in $planned) {
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file.Path)) | Out-Null
    [IO.File]::WriteAllBytes($file.Path, $file.Bytes)
}
[IO.Directory]::CreateDirectory($targetRoot) | Out-Null
$manifest = [ordered]@{schema = 1; kind = 'source'; files = $hashes}
[IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 5) + "`n", $encoding)
Write-Host "Workflow tool sources ready: $targetRoot"
