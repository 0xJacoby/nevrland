#!/usr/bin/env pwsh
# Uninstalls nevrland, for testing installs on a machine made clean again.
# Dev tooling: lives in scripts/, never served, never advertised. The
# PowerShell half of uninstall.sh.
#
# Removes only what uv owns. A nevrland installed by pipx, Scoop or
# Chocolatey is reported with its owner's own uninstall command instead.
# Stories and settings in ~\.nevrland are never touched.
#
#   scripts\uninstall.ps1        remove nevrland
#   scripts\uninstall.ps1 -Uv    also remove uv itself: binaries, managed
#                                pythons, tools, cache -- any OTHER uv
#                                tools on the machine go with it
#
# ASCII ONLY, on purpose: Windows PowerShell 5.1 reads a .ps1 file as the
# system ANSI codepage unless the file carries a BOM.

[CmdletBinding()]
param(
    [switch]$Uv
)

$ErrorActionPreference = 'Stop'
if (Test-Path variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}

function Say {
    param([string]$Text = '')
    Write-Host $Text
}

function Die {
    param([string]$Text)
    Write-Host "error: $Text" -ForegroundColor Red
    exit 1
}

function Find-Tool {
    param([string]$Name)
    $found = Get-Command -Name $Name -CommandType Application -ErrorAction SilentlyContinue
    if (-not $found) { return $null }
    return @($found)[0].Source
}

# Reading what a program said, safely: capturing a native command's
# stderr while $ErrorActionPreference is 'Stop' turns any ordinary remark
# into a terminating error. The exit code comes back in $script:LastCode.
function Read-Program {
    param([string]$Program, [string[]]$Arguments)
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = & $Program @Arguments 2>$null
        $script:LastCode = $LASTEXITCODE
    } catch {
        $output = $null
        $script:LastCode = -1
    } finally {
        $ErrorActionPreference = $previous
    }
    return $output
}

# Foreign owners keep their nevrland: removing it is their command's job.
$nevrland = Find-Tool 'nevrland'
if ($nevrland) {
    switch -Wildcard ($nevrland) {
        '*\scoop\shims\*' { Die 'Scoop owns this nevrland - remove it with: scoop uninstall nevrland' }
        '*\pipx\*'        { Die 'pipx owns this nevrland - remove it with: pipx uninstall nevrland' }
        '*\chocolatey\*'  { Die 'Chocolatey owns this nevrland - remove it with: choco uninstall nevrland' }
    }
}

# NOT $uv: PowerShell tells two variables apart by name and not by case,
# so `$uv` and the `-Uv` switch above are one variable, and the path
# would be assigned straight into the switch.
$uvPath = Find-Tool 'uv'
$installed = $false
if ($uvPath) {
    $tools = Read-Program $uvPath @('tool', 'list')
    $installed = $script:LastCode -eq 0 -and (@($tools) -match '^nevrland ').Count -gt 0
}

if ($installed) {
    & $uvPath tool uninstall nevrland
    Say 'nevrland removed'
} else {
    Say 'no uv-installed nevrland found'
}

if ($Uv) {
    if ($uvPath) {
        # The order uv's own docs give: cache, managed pythons, tools,
        # then the binaries.
        Read-Program $uvPath @('cache', 'clean') | Out-Null
        foreach ($command in @('python', 'tool')) {
            $answer = Read-Program $uvPath @($command, 'dir')
            $directory = ($answer | Select-Object -First 1)
            if ($script:LastCode -eq 0 -and $directory -and (Test-Path -LiteralPath $directory.Trim())) {
                Remove-Item -LiteralPath $directory.Trim() -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
        $binDir = Split-Path -Parent $uvPath
        foreach ($name in @('uv.exe', 'uvx.exe')) {
            Remove-Item -LiteralPath (Join-Path $binDir $name) -Force -ErrorAction SilentlyContinue
        }
        Say 'uv removed'
    } else {
        Say 'no uv found'
    }
}

$userHome = if ($HOME) { $HOME } else { $env:USERPROFILE }
Say "Stories and settings in $(Join-Path $userHome '.nevrland') are untouched."
