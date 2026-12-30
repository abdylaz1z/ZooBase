"""Системные панели Android 15+: при targetSdk 35+ приложение рисуется под строкой состояния и навигацией.

SDL2/Kivy сами отступы не делают, поэтому корень приложения получает padding по реальным insets,
а значки панелей красятся под тему (иначе белые значки на светлом фоне не видны).
"""
EDGE_TO_EDGE_SDK = 35  # Android 15: принудительный edge-to-edge
LIGHT_BARS = 8 | 16  # WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | APPEARANCE_LIGHT_NAVIGATION_BARS


def _edge_to_edge():
    from jnius import autoclass
    return autoclass("android.os.Build$VERSION").SDK_INT >= EDGE_TO_EDGE_SDK


def insets():
    """(сверху, снизу) в пикселях под системными панелями; (0, 0) без edge-to-edge; None — окно ещё не готово."""
    from jnius import autoclass
    if not _edge_to_edge():
        return 0, 0
    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    root = activity.getWindow().getDecorView().getRootWindowInsets()
    if root is None:
        return None
    bars = root.getInsets(autoclass("android.view.WindowInsets$Type").systemBars())
    return bars.top, bars.bottom


def set_dark_icons(dark_icons):
    """Тёмные значки в строке состояния и навигации — для светлой темы."""
    from android.runnable import run_on_ui_thread
    from jnius import autoclass

    if not _edge_to_edge():
        return

    @run_on_ui_thread  # WindowInsetsController меняется только из потока интерфейса Android
    def apply():
        window = autoclass("org.kivy.android.PythonActivity").mActivity.getWindow()
        window.getInsetsController().setSystemBarsAppearance(LIGHT_BARS if dark_icons else 0, LIGHT_BARS)

    apply()
