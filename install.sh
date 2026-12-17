#!/bin/bash
set -e
REPO="VNyMay/Manicule"
SYSTEM="$(uname -s)"
OPEN=1
for argument in "$@"; do
  [ "$argument" = "--no-open" ] && OPEN=0
done

if [ "$SYSTEM" = "Darwin" ]; then
  DATA="$HOME/Library/Application Support/Manicule"
  OLD_DATA="$HOME/Library/Application Support/Essay Builder"
  APP="$HOME/Applications/Manicule.app"
  OLD_APP="$HOME/Applications/Essay Builder.app"
elif [ "$SYSTEM" = "Linux" ]; then
  DATA="${XDG_DATA_HOME:-$HOME/.local/share}/manicule"
  OLD_DATA="${XDG_DATA_HOME:-$HOME/.local/share}/essay-builder"
else
  echo "This installer is for Mac and Linux. On Windows, use Manicule-Setup.exe from the Releases page."
  exit 1
fi
if [ ! -e "$DATA" ] && [ -d "$OLD_DATA" ] && ! mv -n "$OLD_DATA" "$DATA" 2>/dev/null; then
  DATA="$OLD_DATA"
fi

say() {
  printf '\n\033[1;32m%s\033[0m\n' "$1"
}

get() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$1"
  else
    wget -qO- "$1"
  fi
}

HERE="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [ -n "$HERE" ] && [ -f "$HERE/studio/serve.py" ] && [ -f "$HERE/launcher/start.sh" ]; then
  SOURCE="$HERE"
  say "Using Manicule in $SOURCE"
else
  say "Downloading Manicule"
  TEMP="$(mktemp -d)"
  trap 'rm -rf "$TEMP"' EXIT
  if ! get "https://github.com/$REPO/releases/latest/download/Manicule-source.tar.gz" | tar -xz -C "$TEMP" 2>/dev/null; then
    rm -rf "${TEMP:?}"/*
    get "https://github.com/$REPO/archive/refs/heads/main.tar.gz" | tar -xz -C "$TEMP"
  fi
  SOURCE=""
fi

mkdir -p "$DATA"
if [ "$SYSTEM" = "Darwin" ]; then
  KEEP=""
  if [ -d "$APP/Contents/Resources/app/engine/node_modules" ]; then
    KEEP="$(mktemp -d)"
    mv "$APP/Contents/Resources/app/engine/node_modules" "$KEEP/"
  fi
  rm -rf "$APP" "$OLD_APP"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  if [ -z "$SOURCE" ]; then
    mv "$TEMP"/*/ "$APP/Contents/Resources/app"
    ROOT="$APP/Contents/Resources/app"
    [ -n "$KEEP" ] && mv "$KEEP/node_modules" "$ROOT/engine/" && rm -rf "$KEEP"
  else
    ROOT="$SOURCE"
  fi
  cp "$ROOT/launcher/icon.icns" "$APP/Contents/Resources/icon.icns"
  VERSION="$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$ROOT/engine/package.json" | head -n 1)"
  cat >"$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Manicule</string>
  <key>CFBundleDisplayName</key><string>Manicule</string>
  <key>CFBundleIdentifier</key><string>com.vnymay.manicule</string>
  <key>CFBundleExecutable</key><string>Manicule</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>${VERSION:-1.0.0}</string>
  <key>CFBundleVersion</key><string>${VERSION:-1.0.0}</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSApplicationCategoryType</key><string>public.app-category.productivity</string>
</dict>
</plist>
PLIST
  QUOTED="$(printf '%q' "$ROOT")"
  cat >"$APP/Contents/MacOS/Manicule" <<LAUNCH
#!/bin/bash
ROOT="\$(cd "\$(dirname "\$0")/../Resources/app" 2>/dev/null && pwd)"
[ -f "\$ROOT/launcher/start.sh" ] || ROOT=$QUOTED
if [ ! -f "\$ROOT/launcher/start.sh" ]; then
  osascript -e 'display alert "Manicule" message "Manicule was moved or deleted. Run the installer again."'
  exit 1
fi
exec /bin/bash "\$ROOT/launcher/start.sh" "\$@"
LAUNCH
  chmod +x "$APP/Contents/MacOS/Manicule" "$ROOT/launcher/start.sh"
  xattr -dr com.apple.quarantine "$APP" "$ROOT" 2>/dev/null || true
  LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
  [ -x "$LSREGISTER" ] && "$LSREGISTER" -f "$APP" >/dev/null 2>&1 || true
  if [ -d "$HOME/Desktop" ]; then
    rm -f "$HOME/Desktop/Essay Builder" "$HOME/Desktop/Manicule"
    ln -s "$APP" "$HOME/Desktop/Manicule"
  fi
else
  if [ -z "$SOURCE" ]; then
    KEEP=""
    if [ -d "$DATA/app/engine/node_modules" ]; then
      KEEP="$(mktemp -d)"
      mv "$DATA/app/engine/node_modules" "$KEEP/"
    fi
    rm -rf "$DATA/app"
    mv "$TEMP"/*/ "$DATA/app"
    ROOT="$DATA/app"
    [ -n "$KEEP" ] && mv "$KEEP/node_modules" "$ROOT/engine/" && rm -rf "$KEEP"
  else
    ROOT="$SOURCE"
  fi
  chmod +x "$ROOT/launcher/start.sh"
  APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  mkdir -p "$APPS"
  rm -f "$APPS/essay-builder.desktop"
  ENTRY="$APPS/manicule.desktop"
  cat >"$ENTRY" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Manicule
Comment=Write on real pages and export a PDF
Exec="$ROOT/launcher/start.sh" %f
Icon=$ROOT/studio/icon.png
Terminal=false
Categories=Office;WordProcessor;Education;
StartupNotify=true
StartupWMClass=manicule
DESKTOP
  chmod +x "$ENTRY"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
  DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
  if [ -d "$DESK" ]; then
    rm -f "$DESK/essay-builder.desktop"
    cp "$ENTRY" "$DESK/manicule.desktop"
    chmod +x "$DESK/manicule.desktop"
    command -v gio >/dev/null 2>&1 && gio set "$DESK/manicule.desktop" metadata::trusted true >/dev/null 2>&1 || true
  fi
fi

say "Getting Python, Node.js and the libraries (first time only, a few minutes)"
MANICULE_SETUP_ONLY=1 /bin/bash "$ROOT/launcher/start.sh"

say "Manicule is installed"
if [ "$SYSTEM" = "Darwin" ]; then
  echo "Open it from Applications, Launchpad or the Desktop icon."
  [ "$OPEN" = 1 ] && open "$APP"
else
  echo "Open it from your apps menu or the Desktop icon."
  [ "$OPEN" = 1 ] && (nohup /bin/bash "$ROOT/launcher/start.sh" >/dev/null 2>&1 &)
fi
exit 0
