param([string]$Report = 'native-verification.txt')

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
if (Get-Command py -ErrorAction SilentlyContinue) {
    $python = 'py'
    $launcherArgs = @('-3')
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $python = 'python'
    $launcherArgs = @()
} else {
    [Console]::Error.WriteLine('PENDING: install Python 3.10 or newer before running this procedure.')
    exit 2
}

& $python @launcherArgs (Join-Path $PSScriptRoot 'homologate.py') --require-os windows --report $Report
exit $LASTEXITCODE
