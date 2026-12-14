[app]
title = Alameeere Scores
package.name = alameeerescores
package.domain = com.alameeere
source.dir = .
source.include_exts = py,kv,png,ttf,txt
source.exclude_dirs = .github,__pycache__,bin,.buildozer
source.exclude_patterns = core_original.py,README*,assets/icon-source.png
version = 1.0.2
requirements = python3,kivy,requests,urllib3,certifi,charset-normalizer,idna,beautifulsoup4,soupsieve,arabic-reshaper==3.0.0,python-bidi==0.4.2,six,yt-dlp
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/assets/icon.png
android.presplash_color = #070708

android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True
android.skip_update = True
android.enable_androidx = True

# Stable python-for-android release that matches NDK 25b.
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
