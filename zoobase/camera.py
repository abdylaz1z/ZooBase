"""Камера и выбор фото на Android через системные окна — приложению не нужны разрешения на галерею.

plyer.camera передаёт камере file://, что запрещено с Android 7 (FileUriExposedException).
Здесь камера пишет в content:// из галереи, затем файл копируется в приложение, а запись удаляется.
Выбор фото — системный Photo Picker (Android 13+) или окно «Открыть» на старых версиях:
Google Play разрешает READ_MEDIA_IMAGES только приложениям-галереям.
На Android 8–9 вставка в MediaStore требует WRITE_EXTERNAL_STORAGE (maxSdkVersion=28 в buildozer.spec).
"""
import logging
import os
import shutil
import uuid

from kivy.clock import Clock

log = logging.getLogger("zoobase")
REQUEST_PHOTO = 4711
REQUEST_PICK = 4712


def _copy(resolver, uri, dest_dir):
    """Копирует content:// в dest_dir; возвращает путь."""
    os.makedirs(dest_dir, exist_ok=True)
    path = os.path.join(dest_dir, uuid.uuid4().hex + ".jpg")
    fd = resolver.openFileDescriptor(uri, "r").detachFd()
    with os.fdopen(fd, "rb") as src, open(path, "wb") as dst:
        shutil.copyfileobj(src, dst)
    return path


def _start(intent, request, handle, on_done, cleanup=lambda: None):
    """Запускает системное окно; handle(intent ответа) -> путь или None; on_done(путь) — через Clock."""
    from android import activity as events
    from jnius import autoclass

    activity = autoclass("org.kivy.android.PythonActivity").mActivity

    def result(req, code, data):
        if req != request:
            return
        events.unbind(on_activity_result=result)
        path = None
        try:
            if code == -1:  # Activity.RESULT_OK
                path = handle(data)
        except Exception:  # noqa: BLE001 — ошибка копирования не должна ронять приложение
            log.exception("copy picked photo")
            path = None
        finally:
            cleanup()
        Clock.schedule_once(lambda *_: on_done(path), 0)

    events.bind(on_activity_result=result)
    try:
        activity.startActivityForResult(intent, request)
    except Exception:
        events.unbind(on_activity_result=result)
        cleanup()
        raise


def take_photo(dest_dir, on_done):
    """Открывает камеру; on_done(путь или None) вызывается в потоке интерфейса."""
    from jnius import autoclass, cast

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    Intent = autoclass("android.content.Intent")
    MediaStore = autoclass("android.provider.MediaStore")
    Images = autoclass("android.provider.MediaStore$Images$Media")
    values = autoclass("android.content.ContentValues")()
    values.put("_display_name", f"zoobase_{uuid.uuid4().hex}.jpg")
    values.put("mime_type", "image/jpeg")
    resolver = activity.getContentResolver()
    uri = resolver.insert(Images.EXTERNAL_CONTENT_URI, values)
    intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
    intent.putExtra(MediaStore.EXTRA_OUTPUT, cast("android.os.Parcelable", uri))
    _start(intent, REQUEST_PHOTO, lambda _data: _copy(resolver, uri, dest_dir), on_done,
           cleanup=lambda: resolver.delete(uri, None, None))


def pick_photo(dest_dir, on_done):
    """Системный выбор одного фото; on_done(путь к копии или None) — в потоке интерфейса."""
    from jnius import autoclass

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    Intent = autoclass("android.content.Intent")
    if autoclass("android.os.Build$VERSION").SDK_INT >= 33:
        intent = Intent(autoclass("android.provider.MediaStore").ACTION_PICK_IMAGES)
    else:
        intent = Intent(Intent.ACTION_GET_CONTENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
    intent.setType("image/*")
    resolver = activity.getContentResolver()
    _start(intent, REQUEST_PICK, lambda data: _copy(resolver, data.getData(), dest_dir) if data else None, on_done)
