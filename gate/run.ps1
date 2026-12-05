# Shado Tech 1.9.55 - gate + screenshots, one run, no interaction.
# Double-click ShadoTechGate.cmd, or: powershell -NoProfile -ExecutionPolicy Bypass -File run.ps1
param(
  [string]$ExeUrl = 'https://github.com/1500gb/shado-tech/releases/download/1.9.55/ShadoTech-1.9.55.exe',
  [string]$ExePath = '',
  [string]$Out = "$env:TEMP\shado-gate",
  [int]$CdpPort = 9222,
  [switch]$NoCapture
)
$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force -Path $Out, (Join-Path $Out 'shots') | Out-Null
$log = Join-Path $Out 'gate.log'
function Say($m) { $m | Tee-Object -FilePath $log -Append }

Say "== Shado Tech 1.9.55 gate =="
Say ("started : " + (Get-Date -Format s))

# ---- 1. the bytes -----------------------------------------------------------
$exe = if ($ExePath) { $ExePath } else { Join-Path $Out 'ShadoTech-1.9.55.exe' }
if (-not (Test-Path $exe)) {
  Say "downloading from the public release"
  try { Invoke-WebRequest -UseBasicParsing -Uri $ExeUrl -OutFile $exe } catch { Say "FAIL  download: $_" }
}
if (-not (Test-Path $exe)) { Say "FAIL  no installer to test"; exit 2 }
$len = (Get-Item $exe).Length
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower()
$want = '9117b22fed7532a7028f8982f370b46dda3f8b3ce6b379f9087db72000ee4885'
Say ("file    : $exe")
Say ("size    : $len (want 21379584)")
Say ("sha256  : $hash")
if ($hash -eq $want -and $len -eq 21379584) { Say "PASS  installer bytes match the release" } else { Say "FAIL  installer bytes differ" }
Say "certutil:"
Say ((certutil -hashfile $exe SHA256) -join ' ')

# ---- 2. launch, then find the unpacked payload ------------------------------
Say "== launching the app =="
if (-not $NoCapture) { $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=$CdpPort" }
$app = Start-Process $exe -PassThru
Start-Sleep -Seconds 30
$py = Get-ChildItem "$env:LOCALAPPDATA" -Recurse -Depth 6 -Filter python.exe -ErrorAction SilentlyContinue |
      Where-Object { $_.FullName -like '*\ShadoTechInterim*\runtime\python.exe' } | Select-Object -First 1
if (-not $py) { Say "FAIL  payload\runtime\python.exe not found - the app did not unpack"; exit 2 }
$root = Split-Path (Split-Path $py.FullName -Parent) -Parent
Say ("payload : " + $root)

# ---- 3. the verification gate ----------------------------------------------
Say "== verification gate =="
$gateOut = & $py.FullName (Join-Path $here 'gate_update_check.py') $root $exe 2>&1
$gateOut | ForEach-Object { Say $_ }
$gateText = ($gateOut -join "`n")
if ($gateText -match 'RESULT: (\d+) PASS, (\d+) FAIL' -and $Matches[2] -eq '0') { Say "PASS  gate: $($Matches[1]) checks" } else { Say "FAIL  gate did not come back clean" }

# ---- 4. screenshots --------------------------------------------------------
if (-not $NoCapture) {
  Say "== screenshots =="
  Start-Sleep -Seconds 5
  $env:SHADO_CDP_PORT = "$CdpPort"
  $env:SHADO_SHOTS_OUT = (Join-Path $Out 'shots')
  $shotOut = & $py.FullName (Join-Path $here 'shots.py') run (Join-Path $here 'steps.json') 2>&1
  $shotOut | ForEach-Object { Say $_ }
  $shotText = ($shotOut -join "`n")
  if ($shotText -match 'RESULT: (\d+) OK, (\d+) FAIL') { Say "capture: $($Matches[1]) ok, $($Matches[2]) failed" }
}

# ---- 5. summary ------------------------------------------------------------
$png = @(Get-ChildItem (Join-Path $Out 'shots') -Filter *.png -ErrorAction SilentlyContinue)
Say "== summary =="
Say ("screens : " + $png.Count + " in " + (Join-Path $Out 'shots'))
Say ("report  : " + (Join-Path $Out 'shots\report.txt'))
Say ("log     : " + $log)
if ($png.Count -gt 0) { Say ("names   : " + (($png | ForEach-Object { $_.Name }) -join ', ')) }
Say "note    : the version line in Settings > About must read 1.9.55; the gate log is the proof of everything else."
Say "done"
exit 0
