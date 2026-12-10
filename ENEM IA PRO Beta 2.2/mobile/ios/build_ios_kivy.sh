#!/bin/bash
set -e
# Gera o projeto Xcode iOS 100% Python (Kivy) com nome "ENEM IA PRO" e ícone AppIcon
python3 -m pip install --upgrade pip kivy-ios
toolchain build python3 kivy pyobjus plyer
toolchain create ENEMIAPRO "$(pwd)/app_src"

PLIST="ENEMIAPRO-ios/ENEMIAPRO-Info.plist"
if [ -f "$PLIST" ]; then
  /usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName ENEM IA PRO" "$PLIST" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :CFBundleDisplayName string ENEM IA PRO" "$PLIST"
  /usr/libexec/PlistBuddy -c "Set :CFBundleName ENEM IA PRO" "$PLIST" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :CFBundleName string ENEM IA PRO" "$PLIST"
fi

if [ -d "AppIcon.appiconset" ] && [ -d "ENEMIAPRO-ios/Images.xcassets" ]; then
  rm -rf "ENEMIAPRO-ios/Images.xcassets/AppIcon.appiconset"
  cp -R "AppIcon.appiconset" "ENEMIAPRO-ios/Images.xcassets/AppIcon.appiconset"
fi

echo "Projeto Xcode criado com nome ENEM IA PRO e ícone oficial!"
