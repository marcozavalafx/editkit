# EditKit setup for Windows. Installs everything into %USERPROFILE%\.editkit (no admin password needed) and creates the
# Studio folder. Safe to run again: it only fetches what's missing, then prints READY.
#   powershell -ExecutionPolicy Bypass -File setup.ps1 [-Studio "C:\path\to\EditKit Studio"] [-SkipModels]
param([string]$Studio = "", [switch]$SkipModels)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$HF_VERSION = "0.9.91"      # pinned so every video renders the same; change only after testing a new version
$GSAP_VERSION = "3.14.2"
$NODE_VERSION = "22.12.0"
$PY_VERSION = "3.11"

$EK = if ($env:EDITKIT_HOME) { $env:EDITKIT_HOME } else { Join-Path $HOME ".editkit" }
$Skill = Split-Path -Parent $PSScriptRoot
$Engine = Join-Path $Skill "engine"
# Claude and Codex (ChatGPT) each install their own copy of EditKit; each gets its own launcher so setting up one app
# never points the other app at its copy. They share the tools, the Studio and the style.
$App = if ($Skill -match '[\\/]\.codex[\\/]' -or ($env:CODEX_HOME -and $Skill.StartsWith($env:CODEX_HOME))) { "codex" } else { "claude" }
$Launcher = if ($App -eq "codex") { "ek-codex.cmd" } else { "ek.cmd" }
$EngineKey = if ($App -eq "codex") { "engine_codex" } else { "engine" }
$Tools = Join-Path $EK "tools"
New-Item -ItemType Directory -Force $EK, $Tools, (Join-Path $EK "fonts") | Out-Null
function Say($m) { Write-Host "[EditKit] $m" }
function Get-File($url, $dest) { Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing }

# 1. certificates: Windows' own trusted roots (this keeps downloads working when antivirus inspects HTTPS)
Say "Reading this computer's trusted certificates..."
$winPem = Join-Path $EK "windows-roots.pem"
$sb = New-Object System.Text.StringBuilder
foreach ($store in "Cert:\LocalMachine\Root", "Cert:\CurrentUser\Root", "Cert:\LocalMachine\CA") {
  Get-ChildItem $store -ErrorAction SilentlyContinue | ForEach-Object {
    [void]$sb.AppendLine("-----BEGIN CERTIFICATE-----")
    [void]$sb.AppendLine([Convert]::ToBase64String($_.RawData, "InsertLineBreaks"))
    [void]$sb.AppendLine("-----END CERTIFICATE-----")
  }
}
[IO.File]::WriteAllText($winPem, $sb.ToString())

# 2. uv (installs Python without admin)
$uvDir = Join-Path $Tools "uv"
$uv = Join-Path $uvDir "uv.exe"
if (-not (Test-Path $uv)) {
  Say "Downloading uv (Python installer)..."
  $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "aarch64" } else { "x86_64" }
  $zip = Join-Path $env:TEMP "ek_uv.zip"
  Get-File "https://github.com/astral-sh/uv/releases/latest/download/uv-$arch-pc-windows-msvc.zip" $zip
  New-Item -ItemType Directory -Force $uvDir | Out-Null
  Expand-Archive -Force $zip $uvDir
  Remove-Item $zip
}
$env:UV_SYSTEM_CERTS = "1"   # use the computer's certificates (antivirus that inspects HTTPS)
$env:UV_PYTHON_INSTALL_DIR = Join-Path $EK "python"

# 3. Python environment (Whisper for transcription, yt-dlp for links, numpy)
$venv = Join-Path $EK "venv"
$py = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $py)) {
  Say "Installing Python $PY_VERSION..."
  & $uv venv --python $PY_VERSION $venv
  if ($LASTEXITCODE -ne 0) { throw "Python install failed" }
}
Say "Installing the transcription tools (first time: a few minutes)..."
& $uv pip install --python $py "faster-whisper==1.2.1" "yt-dlp" "numpy<3" "certifi"
if ($LASTEXITCODE -ne 0) { throw "Python packages failed to install" }
$certifi = (& $py -c "import certifi; print(certifi.where())").Trim()
$bundle = Join-Path $EK "ca-bundle.pem"
[IO.File]::WriteAllText($bundle, [IO.File]::ReadAllText($certifi) + "`n" + [IO.File]::ReadAllText($winPem))
foreach ($k in "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "NODE_EXTRA_CA_CERTS") { Set-Item "env:$k" $bundle }

# 4. ffmpeg (video engine)
$ff = $null
$cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
if ($cmd) { $ff = $cmd.Source }
$wg = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\ffmpeg.exe"
if (-not $ff -and (Test-Path $wg)) { $ff = $wg }
$ffLocal = Join-Path $Tools "ffmpeg\bin\ffmpeg.exe"
if (-not $ff -and (Test-Path $ffLocal)) { $ff = $ffLocal }
if (-not $ff) {
  Say "Downloading ffmpeg..."
  $zip = Join-Path $env:TEMP "ek_ffmpeg.zip"
  Get-File "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" $zip
  $tmp = Join-Path $env:TEMP "ek_ffmpeg"
  if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
  Expand-Archive -Force $zip $tmp
  $bin = Get-ChildItem $tmp -Recurse -Filter ffmpeg.exe | Select-Object -First 1
  New-Item -ItemType Directory -Force (Join-Path $Tools "ffmpeg\bin") | Out-Null
  Copy-Item (Join-Path $bin.DirectoryName "*") (Join-Path $Tools "ffmpeg\bin") -Force
  Remove-Item -Recurse -Force $tmp, $zip
  $ff = $ffLocal
}
$ffprobe = Join-Path (Split-Path $ff) "ffprobe.exe"
if (-not (Test-Path $ffprobe)) { $c = Get-Command ffprobe -ErrorAction SilentlyContinue; if ($c) { $ffprobe = $c.Source } }

# 5. Node.js (runs HyperFrames)
$node = $null
$c = Get-Command node -ErrorAction SilentlyContinue
if ($c) {
  $v = (& $c.Source --version).TrimStart("v").Split(".")[0]
  if ([int]$v -ge 18) { $node = $c.Source }
}
$nodeLocal = Join-Path $Tools "node\node.exe"
if (-not $node -and (Test-Path $nodeLocal)) { $node = $nodeLocal }
if (-not $node) {
  Say "Downloading Node.js $NODE_VERSION..."
  $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "x64" }
  $zip = Join-Path $env:TEMP "ek_node.zip"
  Get-File "https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-win-$arch.zip" $zip
  $tmp = Join-Path $env:TEMP "ek_node"
  if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
  Expand-Archive -Force $zip $tmp
  $inner = Get-ChildItem $tmp | Select-Object -First 1
  if (Test-Path (Join-Path $Tools "node")) { Remove-Item -Recurse -Force (Join-Path $Tools "node") }
  Move-Item $inner.FullName (Join-Path $Tools "node")
  Remove-Item -Recurse -Force $tmp, $zip
  $node = $nodeLocal
}
$npm = Join-Path (Split-Path $node) "npm.cmd"
$env:PATH = (Split-Path $node) + ";" + $env:PATH

# 6. HyperFrames (graphics) + GSAP, pinned
$hfDir = Join-Path $EK "hf"
New-Item -ItemType Directory -Force $hfDir | Out-Null
$pkg = "{`"name`": `"editkit-hf`", `"private`": true, `"dependencies`": {`"hyperframes`": `"$HF_VERSION`", `"gsap`": `"$GSAP_VERSION`"}}"
[IO.File]::WriteAllText((Join-Path $hfDir "package.json"), $pkg)
$hfBin = Join-Path $hfDir "node_modules\.bin\hyperframes.cmd"
$have = Join-Path $hfDir "node_modules\hyperframes\package.json"
$need = $true
if (Test-Path $have) { $need = ((Get-Content $have -Raw | ConvertFrom-Json).version -ne $HF_VERSION) }
if ($need -or -not (Test-Path (Join-Path $hfDir "node_modules\gsap"))) {
  Say "Installing HyperFrames $HF_VERSION (graphics)..."
  & $npm install --prefix $hfDir --no-audit --no-fund --loglevel=error
  if ($LASTEXITCODE -ne 0) { throw "HyperFrames install failed" }
}

# 7. starter fonts (free, SIL Open Font License)
$fonts = Join-Path $EK "fonts"
$fontFiles = @{
  "Anton-Regular.ttf" = "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf";
  "Anton-OFL.txt"     = "https://github.com/google/fonts/raw/main/ofl/anton/OFL.txt";
  "Inter.ttf"         = "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf";
  "Inter-OFL.txt"     = "https://github.com/google/fonts/raw/main/ofl/inter/OFL.txt"
}
foreach ($f in $fontFiles.Keys) {
  $d = Join-Path $fonts $f
  if (-not (Test-Path $d)) { Say "Downloading font $f..."; Get-File $fontFiles[$f] $d }
}

# 8. Whisper models (about 2 GB, once)
if (-not $SkipModels) {
  Say "Downloading the transcription models (about 2 GB the first time)..."
  & $py -c "from faster_whisper import WhisperModel; [WhisperModel(m, device='cpu', compute_type='int8') for m in ('small.en', 'medium.en')]; print('models ready')"
  if ($LASTEXITCODE -ne 0) { throw "Model download failed" }
}

# 9. config, launcher, Studio
$cfgOld = Join-Path $EK "config.json"
$old = if (Test-Path $cfgOld) { Get-Content $cfgOld -Raw | ConvertFrom-Json } else { $null }
if (-not $Studio) {
  if ($old) { $Studio = $old.studio }
  if (-not $Studio) {
    $here = (Get-Location).Path
    if ($here.TrimEnd('') -ne $HOME.TrimEnd('')) { $Studio = $here } else { $Studio = Join-Path $HOME "EditKit Studio" }
  }
}
$cfg = [ordered]@{
  studio = $Studio; python = $py; engine = $null; engine_codex = $null; ca_bundle = $bundle; hyperframes_version = $HF_VERSION
  tools = [ordered]@{ ffmpeg = $ff; ffprobe = $ffprobe; node = $node; npm = $npm; hyperframes = $hfBin }
}
if ($old) { $cfg.engine = $old.engine; $cfg.engine_codex = $old.engine_codex }   # keep the other app's copy
$cfg[$EngineKey] = $Engine
if (-not $cfg.engine_codex) { $cfg.Remove("engine_codex") }
[IO.File]::WriteAllText((Join-Path $EK "config.json"), ($cfg | ConvertTo-Json -Depth 4))
[IO.File]::WriteAllText((Join-Path $EK $Launcher), "@echo off`r`n`"$py`" `"$Engine\ek.py`" %*`r`n")
Say "This copy of EditKit is for $App; its launcher is $Launcher."
& $py (Join-Path $Engine "ek.py") studio $Studio
if ($App -eq "claude") { & $py (Join-Path $Engine "ek.py") autoupdate }
& $py (Join-Path $Engine "ek.py") doctor
