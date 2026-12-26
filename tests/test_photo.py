"""Запуск (нужен экран): xvfb-run -a venv313/bin/python tests/test_photo.py
Фото, сохранённое с животным, не должно стираться при следующем открытии формы."""
import os
import sys
import tempfile
from datetime import date

os.environ["KIVY_NO_ARGS"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image  # noqa: E402

import main  # noqa: E402
from kivy.clock import Clock  # noqa: E402

tmp = tempfile.mkdtemp()
done = []


class TestApp(main.ZooBaseApp):
    user_data_dir = property(lambda self: tmp)

    def on_start(self):
        Clock.schedule_once(self.check, 0)

    def check(self, *_):
        try:
            self.farm = self.farms.create("Ферма", "", "Хозяин", "+996700000000").data
            src = os.path.join(tmp, "src.png")
            Image.new("RGB", (100, 100), "gray").save(src)
            form = self.form

            self.open_form(None)  # новое животное с фото
            form.ids.tag.text = "1"
            form._on_photo(src)
            form.save()
            animal = self.animals.search(self.farm)[0]
            assert os.path.exists(animal.photo)
            self.open_form(animal.id)  # редактирование не должно трогать фото
            assert os.path.exists(animal.photo), "фото удалено при открытии формы"
            form.save()

            first = animal.photo
            self.open_form(animal.id)  # замена фото и сохранение
            form._on_photo(src)
            form.save()
            second = self.animals.get(animal.id).photo
            self.open_form(None)
            assert second != first and os.path.exists(second) and not os.path.exists(first)

            self.open_form(animal.id)  # новое фото без сохранения отбрасывается
            form._on_photo(src)
            unsaved = form.state["photo"]
            self.open_form(None)
            assert not os.path.exists(unsaved) and os.path.exists(second)
            # бонитировка прямо в форме животного
            self.open_form(animal.id)
            form.inputs["weight"].text = "много"
            form.save()
            assert self.gradings.list_for(animal) == [], "неверное число не должно сохраняться"
            form.inputs["weight"].text = "82"
            form.save()
            self.open_form(animal.id)
            assert form.inputs["weight"].text == "82"
            form.save()  # ничего не меняли: новой записи нет
            self.open_form(animal.id)
            form.inputs["withers"].text = "86"
            form.save()  # та же дата: исправление
            assert [v for _, v in self.gradings.list_for(animal)] == [{"weight": "82", "withers": "86"}]
            self.open_form(animal.id)
            form.state["grading_date"] = date(2025, 1, 1)
            form.inputs["weight"].text = "70"
            form.save()  # другая дата: новая запись, прежняя цела
            assert [v["weight"] for _, v in self.gradings.list_for(animal)] == ["70", "82"]

            # вес, введённый раньше в «вес при рождении», не теряется
            old = self.animals.save(self.farm, None, dict(tag="2", breed="arashan", sex="female",
                                                          status="active", birth_weight="55")).data
            self.open_form(old.id)
            assert form.inputs["weight"].text == "55"
            form.save()
            assert self.animals.get(old.id).birth_weight == "55"
            from zoobase.views.screens import passport_sections
            assert ("Живой вес, кг", "55") in passport_sections(self.animals.get(old.id))["identity"][0][1]

            # длинный список выбора: показано не больше LIST_LIMIT, остальное находится поиском
            from zoobase.config import LIST_LIMIT
            from zoobase.views.screens import choose_dialog
            picked = []
            dlg = choose_dialog("x", [(n, f"овца {n}") for n in range(400)], picked.append)
            box, field = dlg.content_cls.children
            assert len(box.children[0].children) == LIST_LIMIT
            field.text = "овца 350"
            Clock.schedule_once(lambda dt: self.check_search(box, picked), .5)  # поиск срабатывает с задержкой
        except BaseException:
            self.stop()
            raise

    def check_search(self, box, picked):
        try:
            items = box.children[0].children
            assert [i.text for i in items] == ["овца 350"]
            items[0].dispatch("on_release")
            assert picked == [350]
            done.append(True)
        finally:
            self.stop()


TestApp().run()
assert done
print("OK")
