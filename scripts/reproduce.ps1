[CmdletBinding()]
param(
    [string]$Blender = "blender.exe",
    [string]$RenderState = $env:KAISER_RENDER_STATE
)
$ErrorActionPreference = "Stop"
function Assert-RenderSlot {
    if (-not $RenderState -or -not (Test-Path -LiteralPath $RenderState -PathType Container)) {
        throw "Provide the local render coordination directory with -RenderState."
    }
    if (Test-Path -LiteralPath (Join-Path $RenderState 'gpu_render.lock')) {
        throw "GPU render lock is present."
    }
    $queue = Join-Path $RenderState 'render_queue.json'
    if (Test-Path -LiteralPath $queue) {
        $slot = (Get-Content -LiteralPath $queue -Raw -Encoding UTF8 | ConvertFrom-Json).active_render_slot
        if ($slot.problem_id -or ($slot.phase -and $slot.phase -notmatch 'closed|idle|free')) {
            throw "Another render slot is active."
        }
    }
    if (Get-Process -Name blender -ErrorAction SilentlyContinue) {
        throw "A Blender process is already running. Check its render status."
    }
}
function Invoke-WorkstationStep {
    param([string]$Program, [string[]]$Options)
    & $Program @Options
    if ($LASTEXITCODE -ne 0) {
        throw "Build step failed with exit code $LASTEXITCODE"
    }
    Write-Output "Step passed ($LASTEXITCODE)"
}

Push-Location (Split-Path -Parent $PSScriptRoot)
$prior = @{}
$gate = [Threading.Mutex]::new($false,'Local\KaiserStudioRender')
$acquired = $false
try {
    $work = (New-Item -ItemType Directory -Force -Path work).FullName
    $localSettings = @{
        TEMP=$work
        TMP=$work
        BLENDER_USER_CONFIG=(Join-Path $work 'config')
        BLENDER_USER_DATAFILES=(Join-Path $work 'data')
        CUDA_CACHE_PATH=(Join-Path $work 'cuda')
        OPTIX_CACHE_PATH=(Join-Path $work 'optix')
        PYTHONDONTWRITEBYTECODE='1'
        PYTHONNOUSERSITE='1'
    }
    foreach ($name in $localSettings.Keys) {
        $prior[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name,$localSettings[$name])
    }
    $python = '.\.venv\Scripts\python.exe'
    $flags = @('--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python')
    $acquired = $gate.WaitOne(0)
    if (-not $acquired) { throw 'Another workstation batch is running.' }
    foreach ($variant in 'v1_nordic_slate','v2_warm_walnut','v3_lab_brushed') {
        Invoke-WorkstationStep $Blender ($flags + @('scripts/build_workstation.py','--','--variant',$variant,'--export-all'))
        Invoke-WorkstationStep $python @('scripts/verify_mujoco.py','--variant',$variant)
    }
    Assert-RenderSlot
    Invoke-WorkstationStep $Blender ($flags + @('scripts/export_synthetic_dataset.py','--','--samples','32','--no-sheet'))
    Assert-RenderSlot
    Invoke-WorkstationStep $Blender ($flags + @('scripts/render_showcase.py','--','--samples','160','--no-sheet'))
    Invoke-WorkstationStep $python @('scripts/sheets.py')
    Invoke-WorkstationStep $Blender ($flags + @('scripts/verify_workstation.py','--','--full'))
}
finally {
    if ($acquired) { $gate.ReleaseMutex() }
    $gate.Dispose()
    foreach ($name in $prior.Keys) {
        [Environment]::SetEnvironmentVariable($name,$prior[$name])
    }
    Pop-Location
}
