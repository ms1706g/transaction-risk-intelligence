param(
    [string]$InputCsv = '',
    [string]$OutputDirectory = '',
    [int]$MaxStep = 24,
    [int]$Buckets = 1,
    [string]$ScratchDirectory = '',
    [switch]$RunTests,
    [switch]$Full
)

$ErrorActionPreference = 'Stop'
if (-not $RunTests -and (-not $InputCsv -or -not $OutputDirectory)) {
    throw 'InputCsv and OutputDirectory are required for a processing run'
}
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$sparkPath = & $python -c 'import pathlib, pyspark; print(pathlib.Path(pyspark.__file__).parent)'
if ($LASTEXITCODE -ne 0) { throw 'Cannot locate PySpark in the project environment' }
if (-not $ScratchDirectory) { $ScratchDirectory = '.venv/tmp' }
New-Item -ItemType Directory -Force -Path $ScratchDirectory | Out-Null
$tempPath = (Resolve-Path $ScratchDirectory).Path
$saved = @{}
foreach ($name in @('SPARK_HOME', 'TEMP', 'TMP', 'SPARK_LOCAL_IP', 'SPARK_LOCAL_DIRS', 'SPARK_SHORT_PATH_TARGET', 'RUN_SPARK_TESTS')) {
    $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
function Get-ShortWorkspacePath([string]$Path) {
    $env:SPARK_SHORT_PATH_TARGET = $Path
    $short = & cmd.exe /d /c 'for %I in ("%SPARK_SHORT_PATH_TARGET%") do @echo %~sI'
    if ($LASTEXITCODE -ne 0 -or $short -match '\s') {
        throw 'Windows short paths are unavailable. Place the project in a path without spaces.'
    }
    return $short.Trim()
}
try {
    $env:SPARK_HOME = Get-ShortWorkspacePath $sparkPath
    $env:TEMP = Get-ShortWorkspacePath $tempPath
    $env:TMP = $env:TEMP
    $env:SPARK_LOCAL_DIRS = $env:TEMP
    $env:SPARK_LOCAL_IP = '127.0.0.1'
    if ($RunTests) {
        $env:RUN_SPARK_TESTS = '1'
        & $python -m pytest -q
    } else {
        $arguments = @('pyspark/transaction_processing.py', '--input', $InputCsv,
                       '--output', $OutputDirectory, '--local-arrow', '--buckets', "$Buckets")
        if ($Full -and -not $PSBoundParameters.ContainsKey('Buckets')) {
            $arguments[-1] = '16'
        }
        if (-not $Full) { $arguments += @('--max-step', "$MaxStep") }
        & $python @arguments
    }
    if ($LASTEXITCODE -ne 0) { throw "Spark exited with code $LASTEXITCODE" }
}
finally {
    foreach ($name in $saved.Keys) {
        [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
    }
}
