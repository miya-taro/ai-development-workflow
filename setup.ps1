#Requires -Version 5.1
<#
.SYNOPSIS
Prepare the local workflow and register a per-user command. No administrator access.
.EXAMPLE
.\setup.ps1 -Profile All
.EXAMPLE
.\setup.ps1 -CheckOnly
#>
[CmdletBinding()]
param(
    [ValidateSet('Core', 'Pdf', 'All')][string]$Profile = 'Pdf',
    [switch]$CheckOnly,
    [string]$CopilotHome = (Join-Path ([Environment]::GetFolderPath('UserProfile')) '.copilot'),
    [string]$ProjectPath,
    [switch]$AiOnly,
    [switch]$CommandsOnly,
    [switch]$RemoveCommands,
    [ValidateSet('native', 'wasi')][string]$CTarget = 'wasi'
)
$ErrorActionPreference = 'Stop'
if ([Environment]::OSVersion.Platform -ne 'Win32NT' -or -not [Environment]::Is64BitOperatingSystem -or
    $env:PROCESSOR_ARCHITECTURE -eq 'ARM64') {
    throw 'This setup supports Windows x64. See docs/setup.md.'
}
$root = $PSScriptRoot
function Update-WorkflowCommand([switch]$Remove) {
    $commandPython = Join-Path $root '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $commandPython)) { throw 'Run .\setup.ps1 first.' }
    $commandArgs = @('-I', '-B', '-X', 'utf8', (Join-Path $root 'scripts/install_commands.py'))
    if ($Remove) { $commandArgs += '--uninstall' }
    & $commandPython @commandArgs
    if ($LASTEXITCODE -ne 0) { throw 'Command registration failed.' }
    $commandBin = Join-Path $env:LOCALAPPDATA 'ai-development-workflow/bin'
    $userCommandHome = [Environment]::GetEnvironmentVariable('AI_DEVELOPMENT_WORKFLOW_HOME', 'User')
    [Environment]::SetEnvironmentVariable('AI_DEVELOPMENT_WORKFLOW_HOME', $userCommandHome, 'Process')
    $entries = @($env:Path -split ';')
    if ($Remove) {
        $userEntries = @([Environment]::GetEnvironmentVariable('Path', 'User') -split ';')
        if ($userEntries -notcontains $commandBin) {
            $env:Path = ($entries | Where-Object { $_ -ne $commandBin }) -join ';'
        }
    } elseif ($entries -notcontains $commandBin) {
        $env:Path += ';' + $commandBin
    }
}
if ($CommandsOnly -or $RemoveCommands) {
    if (($CommandsOnly -and $RemoveCommands) -or $CheckOnly -or $AiOnly -or $ProjectPath -or
        $PSBoundParameters.ContainsKey('CopilotHome') -or $PSBoundParameters.ContainsKey('Profile') -or
        $PSBoundParameters.ContainsKey('CTarget')) { throw 'Use -CommandsOnly or -RemoveCommands on its own.' }
    Update-WorkflowCommand -Remove:$RemoveCommands
    return
}
if ($CheckOnly -and ($AiOnly -or $ProjectPath -or $PSBoundParameters.ContainsKey('CopilotHome'))) { throw '-CheckOnly cannot be combined with configuration or copy destinations.' }
if ($AiOnly -and $ProjectPath) { throw 'Copilot settings are user-scoped. Use -AiOnly with optional -CopilotHome, without -ProjectPath.' }
if (-not $ProjectPath) { $ProjectPath = $root }
if (-not $CheckOnly) {
    & (Join-Path $root 'scripts/install-ai-config.ps1') -CopilotHome $CopilotHome
    if ($AiOnly) { return }
    $targetRoot = [IO.Path]::GetFullPath($ProjectPath)
    if ($targetRoot.TrimEnd('\', '/') -ne $root.TrimEnd('\', '/')) {
        & (Join-Path $root 'scripts/install-workflow-source.ps1') -ProjectPath $targetRoot
        & (Join-Path $targetRoot '.ai-workflow/setup.ps1') -Profile $Profile -CTarget $CTarget -CopilotHome $CopilotHome
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        return
    }
}
$tools = Join-Path $root '.tools'
$ownershipPath = Join-Path $tools '.ai-workflow-managed.json'
if (Test-Path -LiteralPath $tools) {
    if (-not (Test-Path -LiteralPath $ownershipPath)) {
        throw "Existing .tools is not managed by this setup: $tools. No tools have been changed."
    }
    $ownership = Get-Content -LiteralPath $ownershipPath -Raw | ConvertFrom-Json
    if ($ownership.owner -ne 'ai-development-workflow' -or $ownership.schema -ne 1) {
        throw "Unsupported tool directory ownership marker: $ownershipPath"
    }
} else {
    New-Item -ItemType Directory -Path $tools | Out-Null
    [IO.File]::WriteAllText($ownershipPath, '{"owner":"ai-development-workflow","schema":1}', (New-Object Text.UTF8Encoding($false)))
}
$uv = Join-Path $tools 'uv/uv.exe'
$setupEnvironmentNames = @('UV_PYTHON_INSTALL_DIR', 'UV_CACHE_DIR', 'UV_NO_CONFIG', 'UV_LINK_MODE', 'PYTHONUTF8')
$setupPreviousEnvironment = @{}
foreach ($setupName in $setupEnvironmentNames) {
    $setupPreviousEnvironment[$setupName] = [Environment]::GetEnvironmentVariable($setupName, 'Process')
}
$setupPreviousTls = [Net.ServicePointManager]::SecurityProtocol
$env:UV_PYTHON_INSTALL_DIR = Join-Path $tools 'python'
$env:UV_CACHE_DIR = Join-Path $tools 'cache/uv'
$env:UV_NO_CONFIG = '1'
$env:UV_LINK_MODE = 'copy'
$env:PYTHONUTF8 = '1'
try {
    if ($CheckOnly) {
        $python = Join-Path $root '.venv/Scripts/python.exe'
        if (-not (Test-Path -LiteralPath $python)) { throw 'Run .\setup.ps1 first.' }
        & $python -B (Join-Path $root 'scripts/setup_environment.py') --check-only
    } else {
        if (-not (Test-Path -LiteralPath $uv)) {
            $manifest = Get-Content -LiteralPath (Join-Path $root 'scripts/environment/tools.json') -Raw | ConvertFrom-Json
            $asset = $manifest.uv
            $cache = Join-Path $tools 'downloads'
            New-Item -ItemType Directory -Path $cache -Force | Out-Null
            $archive = Join-Path $cache $asset.filename
            if (-not (Test-Path -LiteralPath $archive)) {
                Write-Host 'Downloading uv...'
                [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                Invoke-WebRequest -UseBasicParsing -Uri $asset.url -OutFile ($archive + '.part')
                Move-Item -LiteralPath ($archive + '.part') -Destination $archive
            }
            if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $asset.sha256) {
                throw "Checksum mismatch: $archive"
            }
            Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $tools 'uv') -Force
        }
        & $uv python install 3.12.16 --no-bin --no-registry --no-progress
        if ($LASTEXITCODE -ne 0) { throw 'Python installation failed.' }
        $python = & $uv python find 3.12.16 --managed-python
        if ($LASTEXITCODE -ne 0) { throw 'Python was not found.' }
        & $python -B (Join-Path $root 'scripts/setup_environment.py') --profile $Profile.ToLowerInvariant() --c-target $CTarget
    }
    if ($LASTEXITCODE -ne 0) { throw "Setup/check failed (exit $LASTEXITCODE). See .tools/checks/." }
    if (-not $CheckOnly) { Update-WorkflowCommand }
} catch {
    Write-Error $_
    exit 1
} finally {
    foreach ($setupName in $setupEnvironmentNames) {
        if ($null -eq $setupPreviousEnvironment[$setupName]) {
            [Environment]::SetEnvironmentVariable($setupName, [NullString]::Value, 'Process')
        } else {
            [Environment]::SetEnvironmentVariable($setupName, $setupPreviousEnvironment[$setupName], 'Process')
        }
    }
    [Net.ServicePointManager]::SecurityProtocol = $setupPreviousTls
}
