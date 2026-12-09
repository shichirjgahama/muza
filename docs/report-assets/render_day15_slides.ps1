$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$pptx = Join-Path $root "presentation\Project_Presentation.pptx"
$out = Join-Path $root "docs\report-assets\slides_day15"
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
New-Item -ItemType Directory -Path $out | Out-Null

$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Open($pptx, $true, $false, $false)
$count = $pres.Slides.Count
for ($i = 1; $i -le $count; $i++) {
    $name = "slide-{0:D2}.png" -f $i
    $pres.Slides.Item($i).Export((Join-Path $out $name), "PNG", 1600, 900)
}
$pres.Close()
$app.Quit()
[System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
Write-Output "rendered=$count"
