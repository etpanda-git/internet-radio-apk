[app]

title = 網路收音機 V2.1
package.name = internetradiov21
package.domain = org.example.internetradiov21

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 2.1

requirements = python3,kivy==2.3.0,certifi

orientation = portrait
fullscreen = 0

android.permissions = INTERNET,ACCESS_NETWORK_STATE,WAKE_LOCK

android.api = 33
android.minapi = 21
android.ndk = 25b
android.build_tools_version = 33.0.2
android.accept_sdk_license = True
android.archs = arm64-v8a,armeabi-v7a
android.uses_cleartext_traffic = True

[buildozer]

log_level = 2
warn_on_root = 0
