"""View: экраны KivyMD. Вся логика данных — через контроллеры приложения (app.animals, app.tasks, ...)."""
import logging
import os
from datetime import date

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.utils import platform
from kivy.uix.widget import Widget
from kivymd.app import MDApp
from kivy.uix.image import Image
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFlatButton, MDRaisedButton, MDRectangleFlatButton
from kivymd.uix.card import MDCard
from kivymd.uix.dialog import MDDialog
from kivymd.uix.filemanager import MDFileManager
from kivymd.uix.label import MDIcon, MDLabel
from kivymd.uix.list import (IconLeftWidget, IconRightWidget, MDList, OneLineListItem,
                             TwoLineAvatarIconListItem)
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.pickers import MDDatePicker
from kivymd.uix.screen import MDScreen
from kivymd.uix.textfield import MDTextField

from ..camera import pick_photo, take_photo
from ..config import (BREEDS, DATE_FMT, DOC_KINDS, GRADING_FIELDS, GREEN, GREY, HEALTH_KINDS, LIST_LIMIT, LIVE_STATUSES, PAGE_SIZE, RED, SEXES,
                      STATUSES, YELLOW)
from ..controllers import age_parts

log = logging.getLogger("zoobase")


def app():
    return MDApp.get_running_app()


def T(key):
    return app().t(key)


def fmt(d):
    return d.strftime(DATE_FMT) if d else T("not_set")


def label_of(a):
    return f"{a.tag} · {a.name}" if a.name else a.tag


def empty_state(icon, text):
    """Центрированная заглушка для пустого списка: иконка и короткая подсказка."""
    box = MDBoxLayout(orientation="vertical", adaptive_height=True, spacing=dp(8),
                      padding=(dp(16), dp(48)))
    ic = MDIcon(icon=icon, halign="center", font_size="48sp", size_hint_y=None, height=dp(56),
                theme_text_color="Custom", text_color=app().muted_color)
    ic.bind(width=lambda w, _: setattr(w, "text_size", (w.width, None)))
    box.add_widget(ic)
    box.add_widget(MDLabel(text=text, halign="center", adaptive_height=True,
                           theme_text_color="Custom", text_color=app().muted_color))
    return box


def anc_label(path):
    """Подпись предка по пути: ('f','m') -> «Мать отца» / «Атасынын энеси»."""
    if app().lang == "ky":
        return " ".join([T("anc_%s_g" % k) for k in path[:-1]] + [T("anc_" + path[-1])])
    return " ".join([T("anc_" + path[-1])] + [T("anc_%s_g" % k) for k in reversed(path[:-1])])


def fill_paged(box, items, make, screen, attr):
    """Строит только первые карточки, остальные по кнопке: сотни виджетов сразу тормозят телефон."""
    def add(start, end):
        for item in items[start:end]:
            box.add_widget(make(item))
        if end < len(items):
            def more(button):
                box.remove_widget(button)
                setattr(screen, attr, end + PAGE_SIZE)
                add(end, end + PAGE_SIZE)

            box.add_widget(MDRectangleFlatButton(text=f"{T('show_more')} ({len(items) - end})",
                                                 size_hint=(1, None), on_release=more))

    add(0, getattr(screen, attr))


def choose_dialog(title, options, on_pick):
    """Диалог выбора из списка [(значение, подпись), ...]; в длинном списке есть поиск."""
    holder = {}

    def make(value, text):
        def _pick(*_):
            holder["dlg"].dismiss()
            on_pick(value)
        return OneLineListItem(text=text, on_release=_pick)

    lst = MDList()

    def fill(needle=""):
        lst.clear_widgets()
        needle = needle.strip().casefold()
        # «Не указано» (None) остаётся всегда: выбор можно сбросить, не стирая поиск
        found = [o for o in options if o[0] is None or needle in o[1].casefold()]
        # строк не больше LIST_LIMIT: каждая строка — тяжёлый виджет, остальное находится поиском
        for v, t in found[:LIST_LIMIT]:
            lst.add_widget(make(v, t))
        hidden = len(found) - LIST_LIMIT
        if hidden > 0 or not any(v is not None for v, _ in found):
            lst.add_widget(MDLabel(text=f"{T('more_hidden')}: {hidden}" if hidden > 0 else T("nothing_found"),
                                   halign="center", adaptive_height=True, padding=(dp(8), dp(12)),
                                   theme_text_color="Custom", text_color=app().muted_color))

    fill()
    box = MDScrollView(size_hint_y=None, height=min(dp(56) * len(options), dp(320)))
    box.add_widget(lst)
    content = box
    if len(options) > 10:
        field = MDTextField(hint_text=T("search"), mode="round")
        later = Clock.create_trigger(lambda dt: fill(field.text), .3)
        # cancel+запуск: список строится через 0,3 с после последней буквы, а не первой
        field.bind(text=lambda *_: (later.cancel(), later()))
        content = MDBoxLayout(orientation="vertical", adaptive_height=True, spacing=dp(8))
        content.add_widget(field)
        content.add_widget(box)
    dlg = MDDialog(title=title, type="custom", content_cls=content)
    holder["dlg"] = dlg
    dlg.open()
    return dlg


def pick_date(callback, initial=None, max_date=None):
    try:
        kw = {}
        if initial:
            kw.update(year=initial.year, month=initial.month, day=initial.day)
        if max_date:
            kw["max_date"] = max_date
        dlg = MDDatePicker(**kw)
        dlg.bind(on_save=lambda inst, value, rng: callback(value))
        dlg.open()
    except Exception:  # noqa: BLE001 — UI не должен падать из-за пикера
        log.exception("date picker")


def pick_image(on_pick):
    """Выбор картинки: на Android — системное окно (без разрешений), на компьютере — файловый менеджер."""
    if platform == "android":
        android_image(pick_photo, on_pick, error=None)  # отмена выбора — не ошибка
        return
    try:
        def select(path):
            manager.close()
            on_pick(path)

        manager = MDFileManager(exit_manager=lambda *_: manager.close(), select_path=select,
                                ext=[".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"])
        manager.show(os.path.expanduser("~"))
    except Exception:  # noqa: BLE001 — UI не должен падать из-за файлового менеджера
        log.exception("file manager")
        app().toast("err_photo")


def capture_image(on_photo):
    """Снимок камерой; временный файл удаляется после on_photo(path)."""
    android_image(take_photo, on_photo, error="err_camera")


def android_image(start, on_photo, error):
    """start(папка, готово) — камера или выбор фото; копия во временной папке удаляется после on_photo."""
    def done(path):
        if not path:
            if error:
                app().toast(error)
            return
        try:
            on_photo(path)
        finally:
            try:
                os.remove(path)
            except OSError:
                log.exception("remove temporary photo")

    try:
        start(os.path.join(app().user_data_dir, "tmp"), done)
    except Exception:  # noqa: BLE001 — камера или окно выбора на устройстве может быть недоступно
        log.exception("android image")
        app().toast(error or "err_photo")


def scan_document(animal_id, on_saved):
    """Тип документа -> камера или галерея -> сохранить."""
    a = app()

    def save(kind, path):
        res = a.documents.add(a.farm, animal_id, kind, path)
        a.toast(res.message)
        if res.ok:
            on_saved()

    def source(kind):
        if platform != "android":  # на компьютере камеры нет — сразу файл
            pick_image(lambda p: save(kind, p))
            return
        choose_dialog(T("scan_doc"), [("camera", T("from_camera")), ("gallery", T("from_gallery"))],
                      lambda v: (capture_image if v == "camera" else pick_image)(lambda p: save(kind, p)))

    choose_dialog(T("doc_kind"), [(k, T("doc_" + k)) for k in DOC_KINDS], source)


def doc_row(doc):
    """Строка списка документов; нажатие открывает снимок."""
    who = label_of(doc.animal) if doc.animal_id else app().farm.name
    row = LinkRow(icon="file-document-outline", title=T("doc_" + doc.kind),
                  caption=f"{who} · {fmt(doc.created_at.date())}", tint=list(app().link_color))
    row.bind(on_release=lambda *_: app().open_doc(doc.id))
    return row


def passport_sections(an):
    """Все данные паспорта: один источник для экрана и PDF."""
    a = app()
    owner = a.farms.owner(a.farm)
    father, mother = a.animals.parents(an)
    age = age_parts(an.birth_date)
    age_text = (f"{age[0]} {T('y_short')} {age[1]} {T('m_short')}" if age else T("not_set"))
    owner_text = " · ".join(x for x in (owner.name if owner else "", owner.phone if owner else "") if x)

    na = T("not_set")
    gradings = a.gradings.list_for(an)
    identity_fields = [
        (T("card_chip"), an.chip or na),
        (T("tag"), an.tag),
        (T("breed"), T("breed_" + an.breed)),
        (T("color"), an.color or na),
        (T("name"), an.name or na),
        (T("sex"), T(an.sex)),
        (T("birth_date"), fmt(an.birth_date)),
        (T("g_weight"), next((v["weight"] for _, v in reversed(gradings) if "weight" in v),
                             an.birth_weight or na)),
        (T("birth_place"), an.birth_place or na),
        (T("litter_size"), an.litter_size or na),
        (T("arrival_date"), fmt(an.arrival_date)),
        (T("exit_date"), fmt(an.exit_date)),
        (T("exit_reason"), an.exit_reason or na),
        (T("age"), age_text),
        (T("status"), T("st_" + an.status)),
        (T("card_no"), an.card_no or na),
        (T("farm"), a.farm.name if a.farm else na),
        (T("owner"), owner_text or na),
    ]

    def parent_text(parent):
        """Родитель и главное из последней бонитировки, как в нижней таблице карточки."""
        if not parent:
            return na
        rows = a.gradings.list_for(parent)
        last = rows[-1][1] if rows else {}
        parts = [label_of(parent)]
        parts += [f"{T('g_' + k)}: {last[k]}" for k in ("class", "weight") if k in last]
        return " · ".join(parts)

    origin_fields = [(T("father"), parent_text(father)), (T("mother"), parent_text(mother))]

    health_records = []
    for record in a.health.list_for(an):
        lines = [f"{T('done_date')}: {fmt(record.done_date)}"]
        if record.dose:
            lines.append(f"{T('dose')}: {record.dose}")
        if record.performer:
            lines.append(f"{T('performer')}: {record.performer}")
        if record.next_date:
            lines.append(f"{T('next_date')}: {fmt(record.next_date)}")
        health_records.append((f"{T('k_' + record.kind)} · {record.title}", lines))

    repro_records = []
    for event in a.repro.list_for(an):
        lines = [f"{T('event_date')}: {fmt(event.event_date)}"]
        if event.kind == "mating":
            partner = a.animals.get(event.partner_id)
            lines.append(f"{T('partner')}: {label_of(partner) if partner else T('not_set')}")
        else:
            lines.append(f"{T('males_count')}: {event.males}")
            lines.append(f"{T('females_count')}: {event.females}")
        repro_records.append((T("ev_" + event.kind), lines))

    return {
        "title": T("card_title_" + an.sex),
        "subtitle": f"{T('passport_generated')}: {fmt(date.today())}  ·  {T('tag')}: {an.tag}",
        "identity": [(T("passport_identity"), identity_fields),
                     (T("parents"), origin_fields)],
        "grading_title": T("grading"),
        "grading_dates": [fmt(g.date) for g, _ in gradings],
        "grading_rows": [(T("g_" + k), [v.get(k, "—") for _, v in gradings]) for k, _ in GRADING_FIELDS],
        "grading_date_label": T("grading_date"),
        "health_title": T("passport_health"),
        "health": health_records,
        "repro_title": T("passport_repro"),
        "repro": repro_records,
        "empty": T("no_records"),
        "notes_title": T("notes"),
        "notes": an.notes,
    }


def confirm(text, on_yes):
    holder = {}

    def _do(*_):
        holder["dlg"].dismiss()
        on_yes()

    holder["dlg"] = MDDialog(
        text=text,
        buttons=[MDFlatButton(text=T("cancel"), on_release=lambda *_: holder["dlg"].dismiss()),
                 MDFlatButton(text=T("delete"), on_release=_do)])
    holder["dlg"].open()


class RegisterScreen(MDScreen):
    def submit(self):
        a, i = app(), self.ids
        res = a.farms.create(i.farm_name.text, i.region.text, i.owner.text, i.phone.text)
        if res.ok:
            a.farm = res.data
            a.go_home()
        else:
            a.toast(res.message)


class HomeScreen(MDScreen):
    shown_animals = shown_tasks = PAGE_SIZE

    def __init__(self, **kw):
        super().__init__(**kw)
        self.filters = {"breed": None, "sex": None, "status": None}
        self.search_later = Clock.create_trigger(lambda dt: self.refresh_animals(reset=True), .3)

    def on_pre_enter(self, *args):
        # только открытая вкладка: остальные обновляются при нажатии на них
        getattr(self, "refresh_" + self.ids.nav.ids.tab_manager.current[len("tab_"):])()

    def scan(self):
        scan_document(None, self.refresh_profile)

    def show_privacy(self):
        """Политика конфиденциальности: Google Play требует её текст и внутри приложения."""
        text = MDLabel(text=T("privacy_text"), adaptive_height=True, font_style="Body2",
                       theme_text_color="Custom", text_color=app().ink_color)
        box = MDScrollView(size_hint_y=None, height=min(Window.height * .6, dp(480)))
        box.add_widget(text)
        holder = {}
        holder["dlg"] = MDDialog(title=T("privacy"), type="custom", content_cls=box,
                                 buttons=[MDFlatButton(text="OK", on_release=lambda *_: holder["dlg"].dismiss())])
        holder["dlg"].open()

    def show_tab(self, name):
        self.ids.nav.switch_tab("tab_" + name)  # on_tab_press сам обновит вкладку

    def refresh_all(self):
        self.refresh_tasks()
        self.refresh_animals()
        self.refresh_profile()

    # ---- задачи ----
    def refresh_tasks(self):
        a, box = app(), self.ids.tasks_list
        box.clear_widgets()
        if not a.farm:
            return
        groups = a.tasks.grouped(a.farm)
        if not any(groups.values()):
            box.add_widget(empty_state("calendar-check", T("no_tasks")))
            return
        entries = []  # (заголовок группы или None, задача, цвет, значок)
        for key, color, icon in (("overdue", RED, "alert-circle"), ("today", YELLOW, "clock-alert"),
                                 ("soon", GREEN, "calendar-clock")):
            for n, t in enumerate(groups[key]):
                entries.append((key if n == 0 else None, t, color, icon))

        def make(entry):
            header, t, color, icon = entry
            who = label_of(t.animal) if t.animal_id else ""
            title = (t.title if t.kind == "task" and t.title
                     else f"{T('k_' + t.kind)}: {t.title}" if t.title else T("k_" + t.kind))
            item = TwoLineAvatarIconListItem(
                text=title, secondary_text=f"{who} · {fmt(t.due_date)}".strip(" ·"),
                on_release=lambda *_, aid=t.animal_id: aid and a.open_animal(aid))
            item.add_widget(IconLeftWidget(icon=icon, theme_text_color="Custom", text_color=color))
            item.add_widget(IconRightWidget(icon="check-circle-outline",
                                            on_release=lambda *_, tid=t.id: self.complete(tid)))
            if not header:
                return item
            group = MDBoxLayout(orientation="vertical", adaptive_height=True)
            group.add_widget(MDLabel(text=T(header), font_style="Subtitle1", adaptive_height=True,
                                     theme_text_color="Custom", text_color=a.link_color,
                                     padding=(dp(16), dp(12))))
            group.add_widget(item)
            return group

        fill_paged(box, entries, make, self, "shown_tasks")

    def complete(self, task_id):
        res = app().tasks.complete(task_id)
        app().toast(res.message)
        self.refresh_tasks()

    # ---- животные ----
    def _filter_options(self, kind):
        if kind == "breed":
            return [(b, T("breed_" + b)) for b in BREEDS]
        if kind == "sex":
            return [(s, T(s)) for s in SEXES]
        return [(s, T("st_" + s)) for s in STATUSES]

    def update_filter_buttons(self):
        for kind in ("breed", "sex", "status"):
            val = self.filters[kind]
            if val is None:
                shown = T("all")
            else:
                shown = dict(self._filter_options(kind))[val]
            self.ids["f_" + kind].text = f"{T(kind)}: {shown}"

    def pick_filter(self, kind):
        def _set(v):
            self.filters[kind] = v
            self.refresh_animals(reset=True)
        choose_dialog(T(kind), [(None, T("all"))] + self._filter_options(kind), _set)

    def refresh_animals(self, reset=False):
        if reset:
            self.shown_animals = PAGE_SIZE
        a, lst = app(), self.ids.animals_list
        lst.clear_widgets()
        self.update_filter_buttons()
        if not a.farm:
            return
        f = self.filters
        items = a.animals.search(a.farm, self.ids.search.text, f["breed"], f["sex"], f["status"])
        urgency = a.tasks.urgency_map(a.farm)
        self.ids.count_label.text = f"{T('total')}: {len(items)}"
        if not items:
            lst.add_widget(empty_state("sheep", T("no_animals")))

        def make(an):
            if an.status in ("sold", "culled", "dead"):
                color = GREY
            elif urgency.get(an.id) == "red":
                color = RED
            elif urgency.get(an.id) == "yellow" or an.status == "quarantine":
                color = YELLOW
            else:
                color = GREEN
            age = age_parts(an.birth_date)
            age_txt = f"{age[0]} {T('y_short')} {age[1]} {T('m_short')}" if age else ""
            sec = " · ".join(x for x in (T("st_" + an.status), T(an.sex), age_txt, T("breed_" + an.breed)) if x)
            item = TwoLineAvatarIconListItem(text=label_of(an), secondary_text=sec,
                                             on_release=lambda *_, aid=an.id: a.open_animal(aid))
            item.add_widget(IconLeftWidget(icon="sheep", theme_text_color="Custom", text_color=color))
            return item

        fill_paged(lst, items, make, self, "shown_animals")

    # ---- главная ----
    def refresh_profile(self):
        a = app()
        if not a.farm:
            return
        owner = a.farms.owner(a.farm)
        st = a.animals.stats(a.farm)
        fert = a.repro.fertility(a.farm)
        open_tasks = sum(len(group) for group in a.tasks.grouped(a.farm).values())
        i = self.ids
        i.farm_title.text = a.farm.name
        i.farm_meta.text = " · ".join(x for x in (a.farm.region, owner.name if owner else "",
                                                  owner.phone if owner else "") if x)
        i.tile_passports.caption = f"{len(a.animals.search(a.farm))} {T('pieces')}"
        i.tile_docs.caption = f"{len(a.documents.list_for(a.farm))} {T('pieces')}"
        i.card_tasks.caption = f"{T('tasks_open')}: {open_tasks}"
        i.card_animals.caption = f"{T('total')}: {st['total']}"
        i.herd_value.text = f"{T('males')}: {st['male']}     {T('females')}: {st['female']}"
        i.fertility_value.text = f"{T('fertility')}: {f'{fert:.2f}' if fert is not None else '—'}"
        i.dark_switch.active = a.theme_cls.theme_style == "Dark"


def grading_inputs(screen):
    """Поля замеров в screen.ids.fields. Создаются один раз: 22 поля на каждое открытие тормозят телефон."""
    if not hasattr(screen, "inputs"):
        screen.inputs = {}
        for key, _ in GRADING_FIELDS:
            screen.inputs[key] = MDTextField(mode="rectangle")  # название видно и в заполненном поле
            screen.ids.fields.add_widget(screen.inputs[key])
    for key, widget in screen.inputs.items():
        widget.hint_text, widget.text = T("g_" + key), ""
    return screen.inputs


CARD_INPUTS = ("color", "birth_place", "litter_size", "exit_reason", "card_no")


class FormScreen(MDScreen):
    title_text = StringProperty("")
    has_photo = BooleanProperty(False)
    is_new = BooleanProperty(True)

    def load(self, animal_id=None):
        if hasattr(self, "state"):
            self._drop_new_photo()
        a, i = app(), self.ids
        self.animal_id = animal_id
        self.is_new = animal_id is None
        self.passport_after_save = False
        self.state = {"breed": "arashan", "sex": "female", "status": "active",
                      "birth_date": None, "arrival_date": None, "exit_date": None, "father_id": None, "mother_id": None, "photo": ""}
        an = a.animals.get(animal_id)
        self.orig_photo = an.photo if an else ""
        self.title_text = T("edit_animal") if an else T("add_animal")
        if an:
            self.state.update(breed=an.breed, sex=an.sex, status=an.status, birth_date=an.birth_date,
                              arrival_date=an.arrival_date, exit_date=an.exit_date,
                              father_id=an.father_id, mother_id=an.mother_id, photo=an.photo)
        i.tag.text, i.name.text = (an.tag, an.name) if an else ("", "")
        i.chip.text, i.notes.text = (an.chip, an.notes) if an else ("", "")
        for key in CARD_INPUTS:
            i[key].text = getattr(an, key) if an else ""
        rows = a.gradings.list_for(an) if an else []
        self.last_grading, values = (rows[-1][0], rows[-1][1]) if rows else (None, {})
        # вес из прежнего поля «вес при рождении» переносится в живой вес
        self.birth_weight = an.birth_weight if an else ""
        if not rows and self.birth_weight:
            values = {"weight": self.birth_weight}
        self.state["grading_date"] = self.last_grading.date if self.last_grading else date.today()
        for key, widget in grading_inputs(self).items():
            widget.text = values.get(key, "")
        self.loaded_grading = self._grading_values()
        self.update_buttons()

    def _grading_values(self):
        return (self.state["grading_date"], {k: w.text.strip() for k, w in self.inputs.items()})

    def _parent_text(self, pid):
        p = app().animals.get(pid)
        return label_of(p) if p else T("not_set")

    def update_buttons(self):
        s, i = self.state, self.ids
        i.breed_btn.text = f"{T('breed')}: {T('breed_' + s['breed'])}"
        i.sex_btn.text = f"{T('sex')}: {T(s['sex'])}"
        i.birth_btn.text = f"{T('birth_date')}: {fmt(s['birth_date'])}"
        i.arrival_btn.text = f"{T('arrival_date')}: {fmt(s['arrival_date'])}"
        i.exit_btn.text = f"{T('exit_date')}: {fmt(s['exit_date'])}"
        i.grading_btn.text = f"{T('grading_date')}: {fmt(s['grading_date'])}"
        i.status_btn.text = f"{T('status')}: {T('st_' + s['status'])}"
        i.father_btn.text = f"{T('father')}: {self._parent_text(s['father_id'])}"
        i.mother_btn.text = f"{T('mother')}: {self._parent_text(s['mother_id'])}"
        self.update_photo()

    def _set(self, key, value):
        self.state[key] = value
        self.update_buttons()

    def update_photo(self):
        path = self.state.get("photo") or ""
        ok = bool(path) and os.path.exists(path)
        self.has_photo = ok
        if ok:  # source="" во время фоновой загрузки роняет AsyncImage в Kivy: старое фото просто прячем
            self.ids.photo_img.source = path
        self.ids.photo_img.opacity = 1 if ok else 0

    def pick_photo(self):
        pick_image(self._on_photo)

    def add_passport(self):
        """Снимок для паспорта нового животного; после сохранения открывается паспорт."""
        if self.animal_id is not None:
            return
        self.passport_after_save = True
        if platform != "android":
            self.pick_photo()
            return
        capture_image(self._on_photo)

    def _on_photo(self, path):
        res = app().animals.store_photo(path)
        if not res.ok:
            app().toast(res.message)
            return
        self._drop_new_photo()
        self.state["photo"] = res.data
        self.update_buttons()

    def _drop_new_photo(self):
        old = self.state.get("photo") or ""
        if old and old != self.orig_photo:
            app().animals.remove_photo(old)

    def remove_photo(self):
        self._drop_new_photo()
        self.state["photo"] = ""
        self.update_buttons()

    def pick_breed(self):
        choose_dialog(T("breed"), [(b, T("breed_" + b)) for b in BREEDS], lambda v: self._set("breed", v))

    def pick_sex(self):
        choose_dialog(T("sex"), [(s, T(s)) for s in SEXES], lambda v: self._set("sex", v))

    def pick_status(self):
        choose_dialog(T("status"), [(s, T("st_" + s)) for s in STATUSES], lambda v: self._set("status", v))

    def pick_birth(self):
        pick_date(lambda d: self._set("birth_date", d), self.state["birth_date"], max_date=date.today())

    def pick_card_date(self, key):
        pick_date(lambda d: self._set(key, d), self.state[key], max_date=date.today())

    def pick_parent(self, which):
        a = app()
        sex = "male" if which == "father" else "female"
        opts = [(None, T("not_set"))] + [(x.id, label_of(x))
                                          for x in a.animals.candidates(a.farm, sex, self.animal_id)]
        choose_dialog(T(which), opts, lambda v: self._set(which + "_id", v))

    def save(self):
        a, i = app(), self.ids
        data = dict(self.state, tag=i.tag.text, name=i.name.text, chip=i.chip.text, notes=i.notes.text,
                    **{k: i[k].text for k in CARD_INPUTS})
        day, values = self._grading_values()
        # замеры сохраняются, только если их меняли; пустые поля ничего не стирают
        new_grading = (day, values) != self.loaded_grading and any(values.values())
        if new_grading:
            checked = a.gradings.check(day, values)
            if not checked.ok:
                a.toast(checked.message)
                return
        data["birth_weight"] = "" if new_grading and values["weight"] else self.birth_weight
        res = a.animals.save(a.farm, self.animal_id, data)
        a.toast(res.message)
        if res.ok:
            # фото теперь принадлежит животному: следующий load() не должен его удалить
            self.orig_photo = self.state["photo"]
            if new_grading:
                # та же дата — исправление последней записи, другая дата — новый замер
                same = self.last_grading and self.last_grading.date == day
                graded = a.gradings.add(res.data.id, day, values, self.last_grading.id if same else None)
                if not graded.ok:
                    a.toast(graded.message)
            a.back()
            if self.passport_after_save:
                self.passport_after_save = False
                a.open_animal(res.data.id)
                a.open_passport(res.data.id)


class PhotoView(Image):
    """Фото с обрезкой по рамке и скруглёнными углами (правила в zoobase.kv)."""


class HeroCard(MDCard):
    """Большая карточка сверху: фото (или заглушка), имя, номер и цветной статус."""
    source = StringProperty("")
    title = StringProperty("")
    subtitle = StringProperty("")
    status_text = StringProperty("")
    status_color = ListProperty([1, 1, 1, 1])
    chip_w = NumericProperty(120)


class StatTile(MDCard):
    """Плитка с иконкой, значением и подписью."""
    icon = StringProperty("")
    value = StringProperty("")
    caption = StringProperty("")


class LinkRow(MDCard):
    """Строка с цветной иконкой, заголовком, подписью и меткой справа (для родословной, здоровья, репродукции)."""
    icon = StringProperty("")
    title = StringProperty("")
    caption = StringProperty("")
    tag = StringProperty("")
    tint = ListProperty([0.1, 0.3, 0.2, 1])
    tag_color = ListProperty([0.4, 0.47, 0.42, 1])


class SoftCard(MDCard):
    pass


class DocTile(MDCard):
    """Цветная плитка раздела документов."""
    title = StringProperty("")
    caption = StringProperty("")
    icon = StringProperty("")


class ServiceCard(MDCard):
    """Белая карточка быстрого действия: значок, синий заголовок, подпись."""
    title = StringProperty("")
    caption = StringProperty("")
    icon = StringProperty("")


class SectionLabel(MDLabel):
    pass


class DetailScreen(MDScreen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.trail = []  # стек просмотренных карточек (переход к родителю и назад)

    @property
    def animal_id(self):
        return self.trail[-1] if self.trail else None

    def open(self, animal_id):
        self.trail = [animal_id]

    def push(self, animal_id):
        self.trail.append(animal_id)
        self.render()

    def on_pre_enter(self, *args):
        self.render()

    def render(self):
        a, box = app(), self.ids.body
        box.clear_widgets()
        an = a.animals.get(self.animal_id)
        if not an:
            return
        self.ids.toolbar.title = label_of(an)
        tint = list(a.link_color)

        def muted_label(text):
            return MDLabel(text=text, adaptive_height=True, padding=(dp(6), dp(2)), font_style="Body2",
                           theme_text_color="Custom", text_color=a.muted_color)

        def info(label, value):
            row = MDBoxLayout(adaptive_height=True, padding=(0, dp(6)), spacing=dp(8))
            row.add_widget(MDLabel(text=label, adaptive_height=True, size_hint_x=.55, font_style="Body2",
                                   theme_text_color="Custom", text_color=a.muted_color))
            row.add_widget(MDLabel(text=value, adaptive_height=True, halign="right", font_style="Body2",
                                   theme_text_color="Custom", text_color=a.ink_color))
            return row

        # --- большая карточка: фото, имя, статус ---
        urgency = a.tasks.urgency_map(a.farm).get(an.id)
        if an.status in ("sold", "culled", "dead"):
            color = GREY
        elif urgency == "red":
            color = RED
        elif urgency == "yellow" or an.status == "quarantine":
            color = YELLOW
        else:
            color = GREEN
        status = T("st_" + an.status)
        hero = HeroCard(source=an.photo if an.photo and os.path.exists(an.photo) else "",
                        title=an.name or an.tag,
                        subtitle=(f"{an.tag} · " if an.name else "") + T("breed_" + an.breed),
                        status_text=status, status_color=list(color), chip_w=dp(30) + len(status) * dp(8))
        hero.bind(on_release=lambda *_: self.edit())
        box.add_widget(hero)

        passport_button = MDRaisedButton(
            text=T("open_passport"), size_hint=(1, None),
            on_release=lambda *_: a.open_passport(an.id))
        box.add_widget(passport_button)

        # --- плитки: пол, возраст, потомство ---
        age = age_parts(an.birth_date)
        age_txt = f"{age[0]} {T('y_short')} {age[1]} {T('m_short')}" if age else "—"
        tiles = MDBoxLayout(adaptive_height=True, spacing=dp(10))
        for icon, value, caption in (
                ("gender-female" if an.sex == "female" else "gender-male", T(an.sex), T("sex")),
                ("cake-variant", age_txt, T("age")),
                ("baby-face-outline", str(len(a.animals.offspring(an))), T("offspring_short"))):
            tiles.add_widget(StatTile(icon=icon, value=value, caption=caption))
        box.add_widget(tiles)

        # --- о животном ---
        about = SoftCard()
        about.add_widget(info(T("birth_date"), fmt(an.birth_date)))
        about.add_widget(info(T("chip"), an.chip or T("not_set")))
        if an.notes:
            about.add_widget(info(T("notes"), an.notes))
        box.add_widget(SectionLabel(text=T("about")))
        box.add_widget(about)

        # --- родословная: родители рядом, дальше предки ---
        box.add_widget(SectionLabel(text=T("pedigree")))
        father, mother = a.animals.parents(an)
        parents = MDBoxLayout(adaptive_height=True, spacing=dp(10))
        for which, parent, icon in (("father", father, "gender-male"), ("mother", mother, "gender-female")):
            row = LinkRow(icon=icon, title=(parent.name or parent.tag) if parent else T("not_set"),
                          caption=f"{T(which)} · {parent.tag}" if parent and parent.name else T(which), tint=tint)
            if parent:
                row.bind(on_release=lambda *_, pid=parent.id: self.push(pid))
            parents.add_widget(row)
        box.add_widget(parents)
        for path, anc in [(p, x) for p, x in a.animals.pedigree(an) if len(p) >= 2]:
            row = LinkRow(icon="family-tree", title=anc.name or anc.tag,
                          caption=f"{anc_label(path)} · {anc.tag}" if anc.name else anc_label(path),
                          tint=list(a.muted_color))
            row.bind(on_release=lambda *_, pid=anc.id: self.push(pid))
            box.add_widget(row)

        # --- репродукция (только матки) ---
        if an.sex == "female":
            box.add_widget(SectionLabel(text=T("repro")))
            expected = a.repro.expected_lambing(an)
            if expected:
                box.add_widget(LinkRow(icon="calendar-clock", title=fmt(expected), caption=T("expected"),
                                       tint=list(YELLOW)))
            events = a.repro.list_for(an)
            if not events and not expected:
                box.add_widget(muted_label(T("no_records")))
            for ev in events:
                if ev.kind == "mating":
                    partner = a.animals.get(ev.partner_id)
                    head = f"{T('ev_mating')}: {label_of(partner) if partner else T('not_set')}"
                    sub, icon, col = fmt(ev.event_date), "heart-outline", tint
                else:
                    head = f"{T('ev_lambing')}: {ev.males + ev.females}"
                    sub = (f"{fmt(ev.event_date)} · {T('males_count')} {ev.males} · "
                           f"{T('females_count')} {ev.females}")
                    icon, col = "baby-carriage", list(GREEN)
                box.add_widget(LinkRow(icon=icon, title=head, caption=sub, tint=col))

        # --- здоровье ---
        box.add_widget(SectionLabel(text=T("health")))
        records = a.health.list_for(an)
        if not records:
            box.add_widget(muted_label(T("no_records")))
        kinds = {"vaccine": ("needle", GREEN), "parasite": ("bug-outline", YELLOW),
                 "disease": ("medical-bag", RED), "note": ("note-text-outline", a.muted_color)}
        for r in records:
            icon, col = kinds.get(r.kind, kinds["note"])
            extra = " · ".join(x for x in (fmt(r.done_date), r.dose, r.performer) if x)
            overdue = bool(r.next_date) and r.next_date < date.today()
            box.add_widget(LinkRow(
                icon=icon, title=f"{T('k_' + r.kind)}: {r.title}", caption=extra, tint=list(col),
                tag=f"{T('next_short')}\n{fmt(r.next_date)}" if r.next_date else "",
                tag_color=list(RED if overdue else a.muted_color)))
        box.add_widget(Widget(size_hint_y=None, height=dp(90)))  # место под кнопку «+»

    def edit(self):
        app().open_form(self.animal_id)

    def add_record(self):
        a = app()
        an = a.animals.get(self.animal_id)
        opts = [("health", T("add_record")), ("grading", T("add_grading"))]
        if an and an.sex == "female":
            opts += [("mating", T("ev_mating")), ("lambing", T("ev_lambing"))]
        choose_dialog(T("add_event"), opts,
                      lambda v: a.open_health(self.animal_id) if v == "health" else
                      a.open_grading(self.animal_id) if v == "grading" else a.open_repro(self.animal_id, v))

    def confirm_delete(self):
        def delete():
            a = app()
            res = a.animals.delete(self.animal_id)
            a.toast(res.message)
            if res.ok:
                self.trail = []
                a.go_home(reset=False)

        confirm(T("confirm_delete"), delete)


class HealthScreen(MDScreen):
    def load(self, animal_id):
        i = self.ids
        self.animal_id = animal_id
        self.state = {"kind": "vaccine", "done_date": date.today(), "next_date": None}
        i.title.text = i.dose.text = i.performer.text = ""
        self.update_buttons()

    def update_buttons(self):
        s, i = self.state, self.ids
        i.kind_btn.text = f"{T('kind')}: {T('k_' + s['kind'])}"
        i.done_btn.text = f"{T('done_date')}: {fmt(s['done_date'])}"
        i.next_btn.text = f"{T('next_date')}: {fmt(s['next_date'])}"

    def _set(self, key, value):
        self.state[key] = value
        self.update_buttons()

    def pick_kind(self):
        choose_dialog(T("kind"), [(k, T("k_" + k)) for k in HEALTH_KINDS], lambda v: self._set("kind", v))

    def pick_done(self):
        pick_date(lambda d: self._set("done_date", d), self.state["done_date"])

    def pick_next(self):
        pick_date(lambda d: self._set("next_date", d), self.state["next_date"] or date.today())

    def save(self):
        a, i = app(), self.ids
        data = dict(self.state, title=i.title.text, dose=i.dose.text, performer=i.performer.text)
        res = a.health.add(self.animal_id, data)
        a.toast(res.message)
        if res.ok:
            a.back()


class ReproScreen(MDScreen):
    title_text = StringProperty("")
    is_lambing = BooleanProperty(False)

    def load(self, animal_id, kind):
        self.animal_id, self.kind = animal_id, kind
        self.state = {"event_date": date.today(), "partner_id": None}
        self.title_text = T("ev_" + kind)
        self.is_lambing = kind == "lambing"
        self.ids.males.text = self.ids.females.text = ""
        self.update_buttons()

    def update_buttons(self):
        s, i = self.state, self.ids
        partner = app().animals.get(s["partner_id"])
        i.date_btn.text = f"{T('event_date')}: {fmt(s['event_date'])}"
        i.partner_btn.text = f"{T('partner')}: {label_of(partner) if partner else T('not_set')}"

    def _set(self, key, value):
        self.state[key] = value
        self.update_buttons()

    def pick_date(self):
        pick_date(lambda d: self._set("event_date", d), self.state["event_date"], max_date=date.today())

    def pick_partner(self):
        a = app()
        opts = [(None, T("not_set"))] + [(x.id, label_of(x)) for x in a.animals.candidates(a.farm, "male")]
        choose_dialog(T("partner"), opts, lambda v: self._set("partner_id", v))

    def save(self):
        a, i = app(), self.ids
        data = dict(self.state, kind=self.kind, males=i.males.text, females=i.females.text)
        res = a.repro.add(self.animal_id, data)
        a.toast(res.message)
        if res.ok:
            a.back()


class TaskScreen(MDScreen):
    def load(self):
        self.state = {"due_date": date.today(), "animal_id": None}
        self.ids.title.text = ""
        self.update_buttons()

    def update_buttons(self):
        s, i = self.state, self.ids
        an = app().animals.get(s["animal_id"])
        i.date_btn.text = f"{T('task_date')}: {fmt(s['due_date'])}"
        i.animal_btn.text = f"{T('task_animal')}: {label_of(an) if an else T('not_set')}"

    def _set(self, key, value):
        self.state[key] = value
        self.update_buttons()

    def pick_date(self):
        pick_date(lambda d: self._set("due_date", d), self.state["due_date"])

    def pick_animal(self):
        a = app()
        opts = [(None, T("not_set"))] + [(x.id, label_of(x)) for x in a.animals.search(a.farm)
                                          if x.status in LIVE_STATUSES]
        choose_dialog(T("task_animal"), opts, lambda v: self._set("animal_id", v))

    def save(self):
        a = app()
        res = a.tasks.add(a.farm, dict(self.state, title=self.ids.title.text))
        a.toast(res.message)
        if res.ok:
            a.back()


class PassportScreen(MDScreen):
    """Паспорт животного на экране: документ можно посмотреть, PDF — по отдельной кнопке."""
    animal_id = None

    def on_pre_enter(self, *args):
        self.render()

    def render(self):
        a, box = app(), self.ids.body
        box.clear_widgets()
        an = a.animals.get(self.animal_id)
        if not an:
            return
        data = passport_sections(an)

        def text(value, style="Body2", color=None):
            return MDLabel(text=str(value), adaptive_height=True, font_style=style,
                           theme_text_color="Custom", text_color=color or a.ink_color)

        def block(title):
            card = SoftCard(padding=(dp(16), dp(14)), spacing=dp(10))
            card.add_widget(text(title, "Subtitle1"))
            box.add_widget(card)
            return card

        head = PassportHead(title=an.name or an.tag, subtitle=f"{T('tag')}: {an.tag}",
                            caption=f"{data['title']}\n({T('card_kind')})",
                            source=an.photo if an.photo and os.path.exists(an.photo) else "")
        box.add_widget(head)
        for title, fields in data["identity"]:
            card = block(title)
            for label, value in fields:
                pair = MDBoxLayout(orientation="vertical", adaptive_height=True)
                pair.add_widget(text(label, "Caption", a.muted_color))
                pair.add_widget(text(value, "Body1"))
                card.add_widget(pair)

        def table_row(card, label, values, style):
            row = MDBoxLayout(adaptive_height=True, spacing=dp(6))
            name = text(label, "Caption", a.muted_color)
            name.size_hint_x, name.pos_hint = 1.6, {"top": 1}
            row.add_widget(name)
            for value in values:
                cell = text(value, style)
                cell.halign = "center"
                cell.pos_hint = {"top": 1}  # строки с длинным примечанием выравниваются по верху
                row.add_widget(cell)
            card.add_widget(row)

        card = block(data["grading_title"])
        card.spacing = dp(6)
        dates = data["grading_dates"]
        if not dates:
            card.add_widget(text(data["empty"], color=a.muted_color))
        for start in range(0, len(dates), 2):  # по две даты в ряд: больше на телефоне не читается
            table_row(card, data["grading_date_label"], dates[start:start + 2], "Subtitle2")
            for label, values in data["grading_rows"]:
                table_row(card, label, values[start:start + 2], "Body2")
        box.add_widget(MDRaisedButton(text=T("add_grading"), size_hint=(1, None),
                                      on_release=lambda *_: a.open_grading(an.id)))
        if dates:
            box.add_widget(MDRectangleFlatButton(text=T("delete_grading"), size_hint=(1, None),
                                                 on_release=lambda *_: self.delete_grading()))
        for title, records in ((data["health_title"], data["health"]), (data["repro_title"], data["repro"])):
            card = block(title)
            if not records:
                card.add_widget(text(data["empty"], color=a.muted_color))
            for record_title, lines in records:
                card.add_widget(text(record_title, "Subtitle2"))
                card.add_widget(text("\n".join(lines), "Caption", a.muted_color))
        if data["notes"]:
            block(data["notes_title"]).add_widget(text(data["notes"]))

        box.add_widget(SectionLabel(text=T("documents")))
        for doc in a.documents.list_for(a.farm, an.id):
            box.add_widget(doc_row(doc))
        box.add_widget(MDRectangleFlatButton(text=T("scan_doc"), size_hint=(1, None),
                                             on_release=lambda *_: scan_document(an.id, self.render)))
        box.add_widget(MDRaisedButton(text=T("download_pdf"), size_hint=(1, None),
                                      on_release=lambda *_: self.export_pdf()))

    def delete_grading(self):
        a = app()
        rows = a.gradings.list_for(a.animals.get(self.animal_id))

        def delete(grading_id):
            def yes():
                a.toast(a.gradings.delete(grading_id).message)
                self.render()

            confirm(T("confirm_delete_grading"), yes)

        choose_dialog(T("delete_grading"), [(g.id, fmt(g.date)) for g, _ in rows], delete)

    def export_pdf(self):
        a = app()
        an = a.animals.get(self.animal_id)
        if not an:
            a.toast("err_not_found")
            return
        try:
            from ..passport import create_animal_passport, downloads_directory, publish_to_android_downloads
            if platform == "android":
                output_dir = os.path.join(a.user_data_dir, "passports")
            else:
                output_dir = downloads_directory() or os.path.join(a.user_data_dir, "passports")
            path = create_animal_passport(an, passport_sections(an), output_dir, photo_path=an.photo or None)
            if platform == "android":
                try:
                    is_public = publish_to_android_downloads(path)
                except Exception:  # noqa: BLE001 — fallback to the app's private copy
                    log.exception("publish animal passport")
                    is_public = False
            else:
                is_public = output_dir == downloads_directory()
            a.toast("passport_saved" if is_public else "passport_saved_private")
        except Exception:  # noqa: BLE001 — PDF export should not interrupt animal records
            log.exception("create animal passport")
            a.toast("err_passport")


class GradingScreen(MDScreen):
    """Ввод одной бонитировки: поля в порядке племенной карточки."""

    def load(self, animal_id):
        self.animal_id, self.day = animal_id, date.today()
        grading_inputs(self)
        self.update_buttons()

    def update_buttons(self):
        self.ids.date_btn.text = f"{T('grading_date')}: {fmt(self.day)}"

    def _set_day(self, value):
        self.day = value
        self.update_buttons()

    def pick_day(self):
        pick_date(self._set_day, self.day, max_date=date.today())

    def save(self):
        a = app()
        res = a.gradings.add(self.animal_id, self.day, {k: w.text for k, w in self.inputs.items()})
        a.toast(res.message)
        if res.ok:
            a.back()


class PassportHead(MDCard):
    """Верх паспорта: синяя полоса с фото, кличкой и номером."""
    source = StringProperty("")
    title = StringProperty("")
    subtitle = StringProperty("")
    caption = StringProperty("")


class PassportsScreen(MDScreen):
    """Все паспорта: карточка на каждое животное, нажатие открывает паспорт."""
    shown = PAGE_SIZE

    def on_pre_enter(self, *args):
        self.render()

    def render(self):
        a, box = app(), self.ids.body
        box.clear_widgets()
        animals = a.animals.search(a.farm)
        if not animals:
            box.add_widget(empty_state("card-account-details", T("no_animals")))

        def make(an):
            card = PassportHead(title=an.name or an.tag, subtitle=f"{T('tag')}: {an.tag}",
                                caption=f"{T('breed_' + an.breed)} · {T(an.sex)}",
                                source=an.photo if an.photo and os.path.exists(an.photo) else "",
                                ripple_behavior=True)
            card.bind(on_release=lambda *_, aid=an.id: a.open_passport(aid))
            return card

        fill_paged(box, animals, make, self, "shown")


class DocsScreen(MDScreen):
    animal_id = None

    def on_pre_enter(self, *args):
        self.render()

    def render(self):
        a, box = app(), self.ids.body
        box.clear_widgets()
        docs = a.documents.list_for(a.farm, self.animal_id)
        if not docs:
            box.add_widget(empty_state("file-document-outline", T("no_docs")))
        for doc in docs:
            box.add_widget(doc_row(doc))

    def scan(self):
        scan_document(self.animal_id, self.render)


class DocViewScreen(MDScreen):
    doc_id = None
    title_text = StringProperty("")
    source = StringProperty("")

    def on_pre_enter(self, *args):
        doc = app().documents.get(self.doc_id)
        self.title_text = T("doc_" + doc.kind) if doc else ""
        self.source = doc.path if doc and os.path.exists(doc.path) else ""

    def confirm_delete(self):
        def delete():
            res = app().documents.delete(self.doc_id)
            app().toast(res.message)
            if res.ok:
                app().back()

        confirm(T("confirm_delete_doc"), delete)
