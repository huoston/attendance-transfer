param([string]$Output = '.\dist', [string]$Work = '.\build')
$ErrorActionPreference = 'Stop'
python scripts/build_desktop.py --output $Output --work $Work
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
