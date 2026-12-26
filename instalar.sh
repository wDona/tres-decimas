#!/bin/sh
# Compila Tres Décimas y la añade al menú de aplicaciones, solo para este usuario.
set -e
cd "$(dirname "$0")"
for x in cargo npm uv ffmpeg; do command -v $x >/dev/null || { echo "Falta $x. Instálalo y vuelve a probar."; exit 1; }; done
npm ci
npx tauri build --no-bundle
datos="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$HOME/.local/bin" "$datos/applications" "$datos/icons/hicolor/scalable/apps"
install -m755 src-tauri/target/release/tres-decimas "$HOME/.local/bin/tres-decimas"
install -m644 icono.svg "$datos/icons/hicolor/scalable/apps/tres-decimas.svg"
cat > "$datos/applications/tres-decimas.desktop" <<FIN
[Desktop Entry]
Type=Application
Name=Tres Décimas
Comment=Adivina la canción con tres décimas de segundo
Exec="$HOME/.local/bin/tres-decimas"
Icon=tres-decimas
Categories=Game;
FIN
echo "Listo: busca «Tres Décimas» en el menú."
