"""ZooBase — учёт племенных овец (Арашан, Ала-Тоо). Запуск: python main.py"""
import logging
import os
import sys

# fontTools (нужен fpdf2) поставляется в vendor/ как чистый Python: pip-колесо для ПК
# не работает на Android (нативные .so не той архитектуры).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

from kivy.config import Config

Config.set("kivy", "exit_on_escape", "0")

from kivy.core.text import LabelBase  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.lang import Builder  # noqa: E402
from kivy.metrics import dp  # noqa: E402
from kivy.properties import ListProperty, StringProperty  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.utils import platform  # noqa: E402
from kivymd.app import MDApp  # noqa: E402
from kivymd.uix.label import MDLabel  # noqa: E402
from kivymd.uix.screenmanager import MDScreenManager  # noqa: E402
from kivymd.uix.snackbar import MDSnackbar  # noqa: E402
from kivymd.uix.toolbar import MDTopAppBar  # noqa: E402

from zoobase.config import DB_FILENAME  # noqa: E402
from zoobase.controllers import (AnimalController, DocumentController, FarmController,  # noqa: E402
                                 GradingController, HealthController, ReproController, SettingsController, TaskController)
from zoobase.glass_nav import GlassNav  # noqa: E402
from zoobase.i18n import tr  # noqa: E402
from zoobase.models import init_db  # noqa: E402
from zoobase.views.screens import (DetailScreen, DocsScreen, DocViewScreen, FormScreen,  # noqa: E402
                                   GradingScreen,
                                   HealthScreen, HomeScreen, PassportScreen, PassportsScreen,
                                   RegisterScreen,
                                   ReproScreen, TaskScreen)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("zoobase")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
Window.softinput_mode = "below_target"  # клавиатура не перекрывает поля ввода

# Open Sans вместо Roboto: KivyMD берёт шрифты по этим именам.
FONT = os.path.join(BASE_DIR, "zoobase", "assets", "fonts", "OpenSans-%s.ttf")
for _name, _weight in (("Roboto", "Regular"), ("RobotoThin", "Regular"), ("RobotoLight", "Regular"),
                       ("RobotoMedium", "SemiBold"), ("RobotoBlack", "Bold")):
    LabelBase.register(_name, fn_regular=FONT % _weight, fn_bold=FONT % "Bold")


class ZooBaseApp(MDApp):
    lang = StringProperty("ru")
    canvas_color = ListProperty([0.95, 0.97, 0.99, 1])
    surface_color = ListProperty([1, 1, 1, 1])
    brand_color = ListProperty([0.055, 0.13, 0.27, 1])
    brand_text_color = ListProperty([1, 1, 1, 1])
    link_color = ListProperty([0.055, 0.13, 0.27, 1])
    accent_color = ListProperty([0.78, 0.88, 0.97, 1])
    ink_color = ListProperty([0.08, 0.12, 0.20, 1])
    muted_color = ListProperty([0.43, 0.49, 0.58, 1])
    border_color = ListProperty([0.84, 0.88, 0.93, 1])

    def build(self):
        self.title = "ZooBase"
        init_db(os.path.join(self.user_data_dir, DB_FILENAME))
        self.settings, self.farms, self.animals = SettingsController(), FarmController(), AnimalController()
        self.health, self.tasks, self.repro = HealthController(), TaskController(), ReproController()
        self.gradings = GradingController()
        self.documents = DocumentController()
        self.documents.doc_dir = os.path.join(self.user_data_dir, "documents")
        self.animals.documents = self.documents
        self.animals.photo_dir = os.path.join(self.user_data_dir, "photos")
        self.lang = self.settings.get("lang", "ru")
        # ключ "style": после смены дизайна все начинают со светлой темы
        self.theme_cls.theme_style = self.settings.get("style", "Light")
        self.theme_cls.primary_palette = "Blue"
        self.theme_cls.primary_hue = "800"
        self._set_theme_colors(self.theme_cls.theme_style == "Dark")
        self.farm = self.farms.current()
        self.history = []

        Builder.load_file(os.path.join(BASE_DIR, "zoobase", "views", "zoobase.kv"))
        self.sm = MDScreenManager()
        self.register = RegisterScreen(name="register")
        self.home = HomeScreen(name="home")
        self.glass = GlassNav(self.home.ids.nav)
        self.form = FormScreen(name="form")
        self.detail = DetailScreen(name="detail")
        self.health_screen = HealthScreen(name="health")
        self.repro_screen = ReproScreen(name="repro")
        self.task_screen = TaskScreen(name="task")
        self.passport = PassportScreen(name="passport")
        self.docs = DocsScreen(name="docs")
        self.passports = PassportsScreen(name="passports")
        self.doc_view = DocViewScreen(name="doc_view")
        self.grading = GradingScreen(name="grading")
        for s in (self.register, self.home, self.form, self.detail, self.health_screen, self.repro_screen,
                  self.task_screen, self.passport, self.passports, self.docs, self.doc_view,
                  self.grading):
            self.sm.add_widget(s)
        self._style_toolbars()
        self.sm.current = "home" if self.farm else "register"
        Window.bind(on_keyboard=self.on_key)
        self.frame = BoxLayout()  # padding под системные панели Android 15+ (fit_system_bars)
        self.frame.add_widget(self.sm)
        return self.frame

    def on_start(self):
        if platform == "android":
            self.fit_system_bars()

    def fit_system_bars(self, *_):
        from zoobase import system_bars
        try:
            bars = system_bars.insets()
            if bars is None:  # окно ещё не прикреплено к экрану
                Clock.schedule_once(self.fit_system_bars, .2)
                return
            self.frame.padding = [0, bars[0], 0, bars[1]]
            system_bars.set_dark_icons(self.theme_cls.theme_style != "Dark")
        except Exception:  # noqa: BLE001 — без отступов приложение всё равно работает
            log.exception("system bars")

    # ---- локализация и тема ----
    def t(self, key, lang=None):
        return tr(key, lang or self.lang)

    def set_lang(self, code):
        self.lang = code
        self.settings.set("lang", code)
        if self.farm:
            self.home.refresh_all()

    def set_dark(self, active):
        # Сначала свои цвета: поля ввода перечитывают их в момент смены theme_style.
        self._set_theme_colors(active)
        self.theme_cls.theme_style = "Dark" if active else "Light"
        self._style_toolbars()
        self.settings.set("style", self.theme_cls.theme_style)
        if platform == "android":
            self.fit_system_bars()

    def _style_toolbars(self):
        """Apply the current title/action color after toolbar action slots exist."""
        if not hasattr(self, "sm"):
            return
        # неактивные вкладки не входят в дерево виджетов — берём их отдельно
        for screen in self.sm.screens + self.home.ids.nav.ids.tab_manager.screens:
            for widget in screen.walk():
                if isinstance(widget, MDTopAppBar):
                    widget.specific_text_color = self.ink_color

    def _set_theme_colors(self, dark):
        """Палитра в духе государственных сервисов: голубой фон, белые карточки, синие действия."""
        def rgb(code):
            return [int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)] + [1]

        names = ("canvas_color", "surface_color", "brand_color", "link_color", "accent_color",
                 "ink_color", "muted_color", "border_color")
        light = ("E4F0FF", "FFFFFF", "1C5FBA", "1C5FBA", "D6E7FF", "0D1B3D", "66738C", "CFDFF5")
        night = ("0B1424", "16223A", "2F6FCB", "7DB0F5", "223352", "F2F6FF", "93A1BC", "2A3A59")
        for name, code in zip(names, night if dark else light):
            setattr(self, name, rgb(code))
        Window.clearcolor = self.canvas_color  # фон полос под системными панелями
        self.brand_text_color = [1, 1, 1, 1]

    def toast(self, key):
        try:
            MDSnackbar(MDLabel(text=self.t(key), theme_text_color="Custom", text_color="white"),
                       y=dp(24), pos_hint={"center_x": .5}, size_hint_x=.9).open()
        except Exception:  # noqa: BLE001
            log.exception("snackbar")

    # ---- навигация ----
    def go(self, name):
        self.history.append(self.sm.current)
        self.sm.transition.direction = "left"
        self.sm.current = name

    def go_home(self, reset=True):
        if reset:
            self.history = []
        else:
            self.history = [h for h in self.history if h == "home"][:1]
        self.sm.transition.direction = "right"
        self.sm.current = "home"

    def open_animal(self, animal_id):
        if self.sm.current == "detail":
            self.detail.push(animal_id)
        else:
            self.detail.open(animal_id)
            self.go("detail")

    def open_form(self, animal_id):
        self.form.load(animal_id)
        self.go("form")

    def open_health(self, animal_id):
        self.health_screen.load(animal_id)
        self.go("health")

    def open_task(self):
        self.task_screen.load()
        self.go("task")

    def open_repro(self, animal_id, kind):
        self.repro_screen.load(animal_id, kind)
        self.go("repro")

    def open_passport(self, animal_id):
        self.passport.animal_id = animal_id
        self.go("passport")

    def open_grading(self, animal_id):
        self.grading.load(animal_id)
        self.go("grading")

    def open_docs(self, animal_id=None):
        self.docs.animal_id = animal_id
        self.go("docs")

    def open_doc(self, doc_id):
        self.doc_view.doc_id = doc_id
        self.go("doc_view")

    def back(self):
        if self.sm.current == "detail" and len(self.detail.trail) > 1:
            self.detail.trail.pop()
            self.detail.render()
            return True
        if self.history:
            self.sm.transition.direction = "right"
            self.sm.current = self.history.pop()
            return True
        return False

    def on_key(self, window, key, *args):
        if key == 27:  # кнопка «Назад» на Android
            return self.back()
        return False


if __name__ == "__main__":
    ZooBaseApp().run()
