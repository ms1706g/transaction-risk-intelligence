param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [Parameter(Mandatory = $true)]
    [ValidateSet('Init', 'Load', 'Schema', 'Query', 'DryRun', 'Export')]
    [string]$Action,
    [ValidateSet('quality', '01', '02', '03', '04', '05', '06', '07', '08', '09', '10')]
    [string]$Query = 'quality',
    [string]$ParquetDirectory = 'D:\TransactionRiskIntelligence-Spark\parquet',
    [string]$ExportPath = '',
    [string]$Location = 'US'
)

$ErrorActionPreference = 'Stop'
if ($ProjectId -notmatch '^[a-z][a-z0-9-]{4,28}[a-z0-9]$') {
    throw 'Provide a valid Google Cloud project ID'
}
if (-not (Get-Command bq -ErrorAction SilentlyContinue)) {
    throw 'Install the Google Cloud CLI and ensure bq is on PATH'
}
$prefix = @("--project_id=$ProjectId", "--location=$Location")
$dataset = $ProjectId + ':risk_analytics'
$table = $dataset + '.transactions_raw'
$queries = @{
    quality = 'sql/data_quality.sql'
    '01' = 'sql/transaction_analysis.sql'
    '02' = 'sql/analysis/02_amount_distribution.sql'
    '03' = 'sql/analysis/03_origin_frequency.sql'
    '04' = 'sql/analysis/04_recent_activity.sql'
    '05' = 'sql/analysis/05_unusual_amounts.sql'
    '06' = 'sql/analysis/06_account_behaviour.sql'
    '07' = 'sql/analysis/07_balance_checks.sql'
    '08' = 'sql/analysis/08_time_trends.sql'
    '09' = 'sql/analysis/09_risk_concentration.sql'
    '10' = 'sql/analysis/10_hourly_sequence.sql'
}

function Invoke-Bq([string[]]$Arguments) {
    & bq @prefix @Arguments
    if ($LASTEXITCODE -ne 0) { throw "bq exited with code $LASTEXITCODE" }
}

switch ($Action) {
    'Init' {
        Invoke-Bq @('mk', '--dataset', '--description=PaySim synthetic transaction analytics', $dataset)
    }
    'Load' {
        $parts = @(Get-ChildItem -LiteralPath $ParquetDirectory -Filter 'part-*.parquet' -File | Sort-Object Name)
        if ($parts.Count -eq 0) { throw 'No Parquet parts found' }
        $summaryPath = $ParquetDirectory.TrimEnd('\', '/') + '_summary.json'
        if (-not (Test-Path -LiteralPath $summaryPath)) {
            throw 'Successful Spark summary is required before loading'
        }
        $summary = Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
        if ($parts.Count -ne $summary.buckets) {
            throw 'Parquet part count does not match the Spark summary'
        }
        & bq @prefix show $table 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            throw 'Destination table already exists. Inspect it before loading again.'
        }
        foreach ($part in $parts) {
            Write-Host "Loading $($part.Name)"
            Invoke-Bq @('load', '--source_format=PARQUET', $table, $part.FullName)
        }
    }
    default {
        $sqlPath = if ($Action -eq 'Schema') { 'sql/schema.sql' } else { $queries[$Query] }
        $sql = (Get-Content -Raw -LiteralPath $sqlPath).Replace('__PROJECT__', $ProjectId)
        $flags = @('query', '--use_legacy_sql=false')
        if ($Action -eq 'DryRun') { $flags += '--dry_run' }
        if ($Action -eq 'Export') {
            if (-not $ExportPath -or (Test-Path -LiteralPath $ExportPath)) {
                throw 'Provide a new export file path'
            }
            $result = $sql | & bq @prefix '--format=csv' @flags '--max_rows=100000'
            if ($LASTEXITCODE -ne 0) { throw "bq exited with code $LASTEXITCODE" }
            $result | Set-Content -LiteralPath $ExportPath -Encoding utf8
        } else {
            $sql | & bq @prefix @flags '--max_rows=100000'
            if ($LASTEXITCODE -ne 0) { throw "bq exited with code $LASTEXITCODE" }
        }
    }
}
