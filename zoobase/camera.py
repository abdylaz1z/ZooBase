"""Съёмка камерой на Android через MediaStore.

plyer.camera передаёт камере file://, что запрещено с Android 7 (FileUriExposedException).
Здесь камера пишет в content:// из галереи, затем файл копируется в приложение, а запись удаляется.
shortcut: на Android 8–9 вставка в MediaStore требует WRITE_EXTERNAL_STORAGE — добавить, если нужны эти версии.
"""
import logging
import os
import shutil
import uuid

from kivy.clock import Clock

log = logging.getLogger("zoobase")
REQUEST_PHOTO = 4711


def take_photo(dest_dir, on_done):
    """Открывает камеру; on_done(путь или None) вызывается в потоке интерфейса."""
    from android import activity as events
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

    def result(request, code, _intent):
        if request != REQUEST_PHOTO:
            return
        events.unbind(on_activity_result=result)
        path = None
        try:
            if code == -1:  # Activity.RESULT_OK
                os.makedirs(dest_dir, exist_ok=True)
                path = os.path.join(dest_dir, uuid.uuid4().hex + ".jpg")
                fd = resolver.openFileDescriptor(uri, "r").detachFd()
                with os.fdopen(fd, "rb") as src, open(path, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        except Exception:  # noqa: BLE001 — ошибка копирования не должна ронять приложение
            log.exception("copy camera photo")
            path = None
        finally:
            resolver.delete(uri, None, None)
        Clock.schedule_once(lambda *_: on_done(path), 0)

    events.bind(on_activity_result=result)
    try:
        intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        intent.putExtra(MediaStore.EXTRA_OUTPUT, cast("android.os.Parcelable", uri))
        activity.startActivityForResult(intent, REQUEST_PHOTO)
    except Exception:
        events.unbind(on_activity_result=result)
        resolver.delete(uri, None, None)
        raise
