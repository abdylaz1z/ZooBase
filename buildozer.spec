[app]
title = ZooBase
package.name = zoobase
package.domain = kg.zoobase
source.dir = .
source.include_exts = py,kv,png,jpg,ttf,txt
version = 0.3.0
source.exclude_dirs = .buildozer, .git, .venv, venv, venv313, bin, __pycache__, tests, article, founder
requirements = python3==3.11.9,hostpython3==3.11.9,kivy==2.3.1,kivymd==1.2.0,pillow,fpdf2,plyer,sqlite3,peewee
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png
presplash.color = #FFFFFF
orientation = portrait
fullscreen = 0
android.minapi = 26
android.accept_sdk_license = True
# Фото выбираются системным окном без разрешений (правило Google Play о фото).
# Запись в MediaStore для камеры требует разрешения только на Android 8–9.
android.permissions = (name=android.permission.WRITE_EXTERNAL_STORAGE;maxSdkVersion=28)
android.api = 36
# r28+ выравнивает .so по 16 КБ — обязательно для Google Play при targetSdk 35+
android.ndk = 28c
android.archs = arm64-v8a
# Android 16 при targetSdk 36 не передаёт кнопку «Назад» как клавишу; навигация на ней построена
android.extra_manifest_application_arguments = ./android/application_arguments.xml
android.release_artifact = aab
android.debug_artifact = apk

[buildozer]
log_level = 2
