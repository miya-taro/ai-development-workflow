#Requires -Version 5.1
<# Install one user-scoped Copilot instruction block; keep existing preferences. #>
[CmdletBinding()]
param([string]$CopilotHome = (Join-Path ([Environment]::GetFolderPath('UserProfile')) '.copilot'))
$ErrorActionPreference = 'Stop'
$sourceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$configRoot = [IO.Path]::GetFullPath($CopilotHome)
$encoding = New-Object Text.UTF8Encoding($false)
$instructionsPath = Join-Path $configRoot 'copilot-instructions.md'
$manifestPath = Join-Path $configRoot 'ai-workflow-user-install.json'
function Get-ContentHash([string]$Text) {
    $hasher = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($hasher.ComputeHash($encoding.GetBytes($Text.Replace("`r`n", "`n"))))).Replace('-', '').ToLowerInvariant() }
    finally { $hasher.Dispose() }
}
# Refuse linked destinations and parent-directory conflicts before any write.
if ((Test-Path -LiteralPath $configRoot) -and -not (Test-Path -LiteralPath $configRoot -PathType Container)) { throw "A file occupies the Copilot directory: $configRoot" }
foreach ($destination in @($instructionsPath, $manifestPath)) {
    $ancestor = $destination
    while ($ancestor) {
        if (Test-Path -LiteralPath $ancestor) {
            $item = Get-Item -LiteralPath $ancestor -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked destination is unsupported: $ancestor" }
            if ($ancestor -eq $destination -and $item.PSIsContainer) { throw "A directory occupies the file path: $destination" }
            if ($ancestor -ne $destination -and -not $item.PSIsContainer) { throw "A file occupies a parent directory: $ancestor" }
        }
        $ancestor = [IO.Path]::GetDirectoryName($ancestor)
    }
}
$previousBlockHash = $null
if (Test-Path -LiteralPath $manifestPath) {
    $previous = [IO.File]::ReadAllText($manifestPath, $encoding) | ConvertFrom-Json
    if ($previous.schema -ne 1 -or $previous.scope -ne 'user') { throw "Unsupported user install manifest: $manifestPath" }
    $previousBlockHash = $previous.instructions_block_sha256
}
$block = [IO.File]::ReadAllText((Join-Path $sourceRoot 'config/copilot/copilot-instructions.md'), $encoding).TrimEnd()
$blockHash = Get-ContentHash $block
$current = ''
if (Test-Path -LiteralPath $instructionsPath) { $current = [IO.File]::ReadAllText($instructionsPath, $encoding) }
$pattern = '(?s)<!-- ai-development-workflow:user:start -->.*?<!-- ai-development-workflow:user:end -->'
$blocks = [regex]::Matches($current, $pattern)
if ($blocks.Count -gt 1) { throw "Multiple workflow instruction blocks: $instructionsPath" }
if ($blocks.Count -eq 0) {
    if ($current.Contains('<!-- ai-development-workflow:user:')) { throw "Incomplete instruction markers: $instructionsPath" }
    $separator = if ($current.Length -gt 0) { "`n`n" } else { '' }
    $instructions = $current + $separator + $block + "`n"
} else {
    $currentHash = Get-ContentHash $blocks[0].Value
    if ($currentHash -ne $blockHash -and $currentHash -ne $previousBlockHash) { throw "Locally edited workflow instructions: $instructionsPath. Merge them before retrying. No files changed." }
    $instructions = if ($currentHash -eq $blockHash) { $current } else { $current.Substring(0, $blocks[0].Index) + $block + $current.Substring($blocks[0].Index + $blocks[0].Length) }
}
# All conflicts have been checked; only these two owned files can be written.
[IO.Directory]::CreateDirectory($configRoot) | Out-Null
if ($instructions -cne $current) { [IO.File]::WriteAllText($instructionsPath, $instructions, $encoding) }
$manifest = [ordered]@{ schema = 1; scope = 'user'; instructions_block_sha256 = $blockHash }
$manifestText = ($manifest | ConvertTo-Json -Depth 3) + "`n"
if (-not (Test-Path -LiteralPath $manifestPath) -or [IO.File]::ReadAllText($manifestPath, $encoding) -cne $manifestText) { [IO.File]::WriteAllText($manifestPath, $manifestText, $encoding) }
Write-Host "User Copilot instructions ready: $instructionsPath"
Write-Host 'Scope: this user across Copilot projects. No project settings, custom Skills or Agents installed.'
