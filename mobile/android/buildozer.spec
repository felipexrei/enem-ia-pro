[app]
title = ENEM IA PRO
package.name = enemiapro
package.domain = org.enemiapro
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 2.2
icon.filename = icon.png
presplash.filename = icon.png
android.presplash_color = #0b1120
requirements = python3,kivy,pyjnius,plyer,requests
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,RECORD_AUDIO
android.api = 33
android.build_tools_version = 33.0.2
android.ndk_api = 24
android.minapi = 24
android.archs = arm64-v8a,armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
