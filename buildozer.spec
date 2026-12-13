[app]

# 應用程式顯示名稱
title = 網路收音機 V2.1

# 套件名稱與網域（請保持純英文小寫與數字）
package.name = internetradiov21
package.domain = org.example.internetradiov21

# 原始碼目錄與包含的副檔名
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json

# 應用程式版本號
version = 2.1

# 精簡後的 Python 套件相依項目（含 SSL 憑證以確保 HTTPS 電台連線正常）
requirements = python3,kivy==2.3.0,certifi

# 畫面方向與全螢幕設定
orientation = portrait
fullscreen = 0

# Android 權限（網路連線、網路狀態、防止播放時休眠斷線）
android.permissions = INTERNET,ACCESS_NETWORK_STATE,WAKE_LOCK

# 目標 API 與最低支援版本（API 21 = Android 5.0 Lollipop）
android.api = 33
android.minapi = 21

# 自動接受 Android SDK 授權條款（雲端打包必備）
android.accept_sdk_license = True

# 支援新舊手機架構（64 位元與 32 位元 ARM）
android.archs = arm64-v8a,armeabi-v7a

# 允許透過 HTTP 明文連線播放非加密的傳統廣播串流（關鍵設定）
android.uses_cleartext_traffic = True

[buildozer]

# 建置日誌等級（2 為詳細輸出，方便排查錯誤）
log_level = 2

# 允許在容器環境（如 GitHub Actions）以 root 執行
warn_on_root = 0