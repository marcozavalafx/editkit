#!/bin/sh
# EditKit setup for Mac. Installs everything into ~/.editkit (no admin password needed) and creates the Studio folder.
# Safe to run again: it only fetches what's missing, then prints READY.
#   sh setup.sh [--studio "/path/to/EditKit Studio"] [--skip-models]
set -e
HF_VERSION="0.9.91"     # pinned so every video renders the same; change only after testing a new version
GSAP_VERSION="3.14.2"
NODE_VERSION="22.12.0"
PY_VERSION="3.11"

STUDIO=""
SKIP_MODELS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --studio) STUDIO="$2"; shift 2 ;;
    --skip-models) SKIP_MODELS=1; shift ;;
    *) shift ;;
  esac
done

EK="${EDITKIT_HOME:-$HOME/.editkit}"
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(dirname "$HERE")"
ENGINE="$SKILL/engine"
# Claude and Codex (ChatGPT) each install their own copy of EditKit; each gets its own launcher so setting up one app
# never points the other app at its copy. They share the tools, the Studio and the style.
APP=claude
case "$SKILL" in */.codex/*) APP=codex ;; esac
if [ -n "$CODEX_HOME" ]; then case "$SKILL" in "$CODEX_HOME"/*) APP=codex ;; esac; fi
if [ "$APP" = codex ]; then LAUNCHER="ek-codex"; ENGINE_KEY="engine_codex"; else LAUNCHER="ek"; ENGINE_KEY="engine"; fi
TOOLS="$EK/tools"
mkdir -p "$EK" "$TOOLS" "$EK/fonts"
say() { echo "[EditKit] $*"; }
ARCH="$(uname -m)"

# 1. certificates: the Mac's own trusted roots (keeps downloads working when antivirus inspects HTTPS)
say "Reading this computer's trusted certificates..."
security find-certificate -a -p /System/Library/Keychains/SystemRootCertificates.keychain > "$EK/system-roots.pem" 2>/dev/null || true
security find-certificate -a -p /Library/Keychains/System.keychain >> "$EK/system-roots.pem" 2>/dev/null || true

# 2. uv (installs Python without admin)
UV="$TOOLS/uv/uv"
if [ ! -x "$UV" ]; then
  say "Downloading uv (Python installer)..."
  if [ "$ARCH" = "arm64" ]; then UA="aarch64"; else UA="x86_64"; fi
  mkdir -p "$TOOLS/uv"
  curl -fsSL "https://github.com/astral-sh/uv/releases/latest/download/uv-$UA-apple-darwin.tar.gz" | tar -xz -C "$TOOLS/uv" --strip-components 1
fi
export UV_SYSTEM_CERTS=1
export UV_PYTHON_INSTALL_DIR="$EK/python"

# 3. Python environment
VENV="$EK/venv"
PY="$VENV/bin/python"
if [ ! -x "$PY" ]; then
  say "Installing Python $PY_VERSION..."
  "$UV" venv --python "$PY_VERSION" "$VENV"
fi
say "Installing the transcription tools (first time: a few minutes)..."
"$UV" pip install --python "$PY" "faster-whisper==1.2.1" "yt-dlp" "numpy<3" "certifi"
CERTIFI="$("$PY" -c 'import certifi; print(certifi.where())')"
BUNDLE="$EK/ca-bundle.pem"
cat "$CERTIFI" "$EK/system-roots.pem" > "$BUNDLE"
export SSL_CERT_FILE="$BUNDLE" REQUESTS_CA_BUNDLE="$BUNDLE" CURL_CA_BUNDLE="$BUNDLE" NODE_EXTRA_CA_CERTS="$BUNDLE"

# 4. ffmpeg
FF="$(command -v ffmpeg || true)"
[ -z "$FF" ] && [ -x "$TOOLS/ffmpeg/ffmpeg" ] && FF="$TOOLS/ffmpeg/ffmpeg"
if [ -z "$FF" ]; then
  if command -v brew >/dev/null 2>&1; then
    say "Installing ffmpeg with Homebrew..."
    brew install ffmpeg
    FF="$(command -v ffmpeg)"
  else
    say "Downloading ffmpeg..."
    if [ "$ARCH" = "arm64" ]; then FA="arm64"; else FA="amd64"; fi
    mkdir -p "$TOOLS/ffmpeg"
    for b in ffmpeg ffprobe; do
      curl -fsSL -o "$TOOLS/ffmpeg/$b.zip" "https://ffmpeg.martin-riedl.de/redirect/latest/macos/$FA/release/$b.zip"
      unzip -o -q "$TOOLS/ffmpeg/$b.zip" -d "$TOOLS/ffmpeg" && rm "$TOOLS/ffmpeg/$b.zip"
      chmod +x "$TOOLS/ffmpeg/$b"
      xattr -d com.apple.quarantine "$TOOLS/ffmpeg/$b" 2>/dev/null || true
    done
    FF="$TOOLS/ffmpeg/ffmpeg"
  fi
fi
FFPROBE="$(dirname "$FF")/ffprobe"
[ -x "$FFPROBE" ] || FFPROBE="$(command -v ffprobe || true)"

# 5. Node.js
NODE="$(command -v node || true)"
if [ -n "$NODE" ]; then
  NV="$("$NODE" --version | tr -d v | cut -d. -f1)"
  [ "$NV" -ge 18 ] || NODE=""
fi
[ -z "$NODE" ] && [ -x "$TOOLS/node/bin/node" ] && NODE="$TOOLS/node/bin/node"
if [ -z "$NODE" ]; then
  say "Downloading Node.js $NODE_VERSION..."
  if [ "$ARCH" = "arm64" ]; then NA="arm64"; else NA="x64"; fi
  mkdir -p "$TOOLS/node"
  curl -fsSL "https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-darwin-$NA.tar.gz" | tar -xz -C "$TOOLS/node" --strip-components 1
  NODE="$TOOLS/node/bin/node"
fi
NPM="$(dirname "$NODE")/npm"
export PATH="$(dirname "$NODE"):$PATH"

# 6. HyperFrames + GSAP, pinned
HFD="$EK/hf"
mkdir -p "$HFD"
printf '{"name": "editkit-hf", "private": true, "dependencies": {"hyperframes": "%s", "gsap": "%s"}}' "$HF_VERSION" "$GSAP_VERSION" > "$HFD/package.json"
HAVE=""
[ -f "$HFD/node_modules/hyperframes/package.json" ] && HAVE="$("$NODE" -p "require('$HFD/node_modules/hyperframes/package.json').version")"
if [ "$HAVE" != "$HF_VERSION" ] || [ ! -d "$HFD/node_modules/gsap" ]; then
  say "Installing HyperFrames $HF_VERSION (graphics)..."
  "$NPM" install --prefix "$HFD" --no-audit --no-fund --loglevel=error
fi
HFBIN="$HFD/node_modules/.bin/hyperframes"

# 7. starter fonts (free, SIL Open Font License)
F="$EK/fonts"
[ -f "$F/Anton-Regular.ttf" ] || curl -fsSL -o "$F/Anton-Regular.ttf" "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf"
[ -f "$F/Anton-OFL.txt" ] || curl -fsSL -o "$F/Anton-OFL.txt" "https://github.com/google/fonts/raw/main/ofl/anton/OFL.txt"
[ -f "$F/Inter.ttf" ] || curl -fsSL -o "$F/Inter.ttf" "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf"
[ -f "$F/Inter-OFL.txt" ] || curl -fsSL -o "$F/Inter-OFL.txt" "https://github.com/google/fonts/raw/main/ofl/inter/OFL.txt"

# 8. Whisper models
if [ -z "$SKIP_MODELS" ]; then
  say "Downloading the transcription models (about 2 GB the first time)..."
  "$PY" -c "from faster_whisper import WhisperModel; [WhisperModel(m, device='cpu', compute_type='int8') for m in ('small.en', 'medium.en')]; print('models ready')"
fi

# 9. config, launcher, Studio
if [ -z "$STUDIO" ] && [ -f "$EK/config.json" ]; then
  STUDIO="$("$PY" -c "import json; print(json.load(open('$EK/config.json')).get('studio') or '')")"
fi
if [ -z "$STUDIO" ]; then
  if [ "$(pwd)" != "$HOME" ]; then STUDIO="$(pwd)"; else STUDIO="$HOME/EditKit Studio"; fi
fi
"$PY" - "$EK/config.json" "$STUDIO" "$PY" "$ENGINE" "$BUNDLE" "$HF_VERSION" "$FF" "$FFPROBE" "$NODE" "$NPM" "$HFBIN" "$ENGINE_KEY" <<'EOF'
import json, os, sys
p, studio, py, engine, bundle, hfv, ff, ffp, node, npm, hf, key = sys.argv[1:]
old = json.load(open(p)) if os.path.exists(p) else {}
cfg = {"studio": studio, "python": py, "engine": old.get("engine"), "ca_bundle": bundle, "hyperframes_version": hfv,
       "tools": {"ffmpeg": ff, "ffprobe": ffp, "node": node, "npm": npm, "hyperframes": hf}}
if old.get("engine_codex"):
    cfg["engine_codex"] = old["engine_codex"]   # keep the other app's copy
cfg[key] = engine
json.dump(cfg, open(p, "w"), indent=2)
EOF
printf '#!/bin/sh\nexec "%s" "%s/ek.py" "$@"\n' "$PY" "$ENGINE" > "$EK/$LAUNCHER"
chmod +x "$EK/$LAUNCHER"
say "This copy of EditKit is for $APP; its launcher is $LAUNCHER."
"$PY" "$ENGINE/ek.py" studio "$STUDIO"
if [ "$APP" = claude ]; then "$PY" "$ENGINE/ek.py" autoupdate; fi
"$PY" "$ENGINE/ek.py" doctor
