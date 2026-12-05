[app]
title = ZooBase
package.name = zoobase
package.domain = kg.zoobase
source.dir = .
source.include_exts = py,kv,png,jpg,ttf,txt
version = 0.2.0
source.exclude_dirs = .buildozer, .git, .venv, venv, venv313, bin, __pycache__, tests, article, founder
requirements = python3==3.11.9,hostpython3==3.11.9,kivy==2.3.0,kivymd==1.2.0,pillow,fpdf2,plyer,sqlite3,peewee
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png
presplash.color = #FFFFFF
orientation = portrait
fullscreen = 0
android.minapi = 26
android.accept_sdk_license = True
android.permissions = READ_EXTERNAL_STORAGE,READ_MEDIA_IMAGES
android.api = 33
android.ndk = 25b
android.archs = arm64-v8a

[buildozer]
log_level = 2
