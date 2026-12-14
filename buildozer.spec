[app]
title = Alameeere Scores
package.name = alameeerescores
package.domain = com.alameeere
source.dir = .
source.include_exts = py,kv,png,jpg,json,txt
version = 1.0.2
requirements = python3,kivy,requests,beautifulsoup4,colorama,yt-dlp
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/assets/icon.png

# Network access and Android compatibility
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 35
android.sdk_path = /home/runner/.buildozer/android/platform/android-sdk
android.skip_update = True
android.minapi = 23
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

# python-for-android
p4a.branch = develop

[buildozer]
log_level = 2
warn_on_root = 1
