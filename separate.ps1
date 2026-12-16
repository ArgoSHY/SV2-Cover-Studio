param(
    [Parameter(Mandatory)][string]$Song,
    [string]$Model,
    [switch]$Plan
)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Song
if ($file.PSIsContainer -or !$file.Length) { throw 'Expected a nonempty audio file.' }
$job = Join-Path $PSScriptRoot ('work/' + [guid]::NewGuid().ToString('N'))
$stems = Join-Path $job 'stems'
$cache = Join-Path $PSScriptRoot 'models'
$options = @($file.FullName,'--output_dir',$stems,'--model_file_dir',$cache)
if ($Model) { $options += @('--model_filename',$Model) }
if ($Plan) { return (@('audio-separator') + $options | ConvertTo-Json) }
$exe = (Get-Command audio-separator -CommandType Application).Source
New-Item -ItemType Directory -Path $stems -Force | Out-Null
New-Item -ItemType Directory -Path $cache -Force | Out-Null
Write-Output $job
& $exe @options
if ($LASTEXITCODE -ne 0) { throw "Separation failed ($LASTEXITCODE)" }
$tracks = @(Get-ChildItem -LiteralPath $stems -File -Filter '*.wav' | Where-Object Length -gt 44)
if ($tracks.Count -lt 2) { throw 'Expected at least two WAV stems.' }
$tracks.FullName
