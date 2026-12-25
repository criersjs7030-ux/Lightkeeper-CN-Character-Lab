$ErrorActionPreference = 'Stop'
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$libs = @('WPF\PresentationFramework.dll','WPF\PresentationCore.dll','WPF\WindowsBase.dll','System.Xaml.dll','System.Web.Extensions.dll') |
    ForEach-Object { '/reference:' + (Join-Path $framework $_) }
& (Join-Path $framework 'csc.exe') /nologo /target:winexe /platform:x64 /codepage:65001 /optimize+ $libs "/out:$PSScriptRoot\Relic113.exe" "$PSScriptRoot\Relic113.cs"
if ($LASTEXITCODE -ne 0) { throw 'Could not build Relic113' }
