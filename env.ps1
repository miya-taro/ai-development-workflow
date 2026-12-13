#Requires -Version 5.1
# Dot-source this script: . .\env.ps1
$workflowRoot = $PSScriptRoot
$workflowStatePath = Join-Path $workflowRoot '.tools/environment.json'
if (-not (Test-Path -LiteralPath $workflowStatePath)) { throw 'Run .\setup.ps1 first.' }
$workflowState = Get-Content -LiteralPath $workflowStatePath -Raw | ConvertFrom-Json
$workflowPaths = @((Join-Path $workflowRoot '.venv/Scripts'), (Join-Path $workflowRoot '.tools/uv'))
foreach ($workflowRelative in $workflowState.path) {
    $workflowPaths += Join-Path $workflowRoot $workflowRelative
}
$env:PATH = (($workflowPaths + ($env:PATH -split ';') | Select-Object -Unique) -join ';')
$env:VIRTUAL_ENV = Join-Path $workflowRoot '.venv'
$env:PYTHONPATH = $null
$env:PYTHONHOME = $null
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:ORT_DISABLE_TELEMETRY = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:DO_NOT_TRACK = '1'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $workflowRoot '.tools/python'
$env:UV_CACHE_DIR = Join-Path $workflowRoot '.tools/cache/uv'
$env:QUARTO_CHROMIUM = $null
if ($workflowState.profile -eq 'all') {
    $env:UNITY_ROOT = Join-Path $workflowRoot '.tools/unity'
    $env:ZIG = Join-Path $workflowRoot $workflowState.zig
    $env:NODE = Join-Path $workflowRoot $workflowState.node
    $env:NODE_PATH = Join-Path $workflowRoot '.tools/node_modules'
    $env:PLAYWRIGHT_CLI = Join-Path $workflowRoot '.tools/node_modules/@playwright/test/cli.js'
    $env:WORKFLOW_HEADLESS_SHELL = Join-Path $workflowRoot $workflowState.headless_shell
    $env:ZIG_GLOBAL_CACHE_DIR = Join-Path $workflowRoot '.tools/cache/zig'
    $env:C_TEST_TARGET = $workflowState.c_target
}
Write-Host 'Workflow environment ready for this terminal.'
