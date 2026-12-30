[app]
title = Nebula Runner
package.name = nebularunner
package.domain = org.nebula
source.dir = .
source.include_exts = py,bin
icon.filename = %(source.dir)s/icon.png
version = 1.0
requirements = python3==3.10.12,hostpython3==3.10.12,pygame
orientation = portrait
fullscreen = 1
android.api = 34
android.release_artifact = apk
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 0
