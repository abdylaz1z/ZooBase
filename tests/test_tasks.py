"""Запуск: venv313/bin/python tests/test_tasks.py"""
import os
import sys
import tempfile
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoobase.controllers import AnimalController, FarmController, HealthController, TaskController  # noqa: E402
from zoobase.models import init_db  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    init_db(os.path.join(tmp, "t.db"))
    farm = FarmController().create("Ферма", "", "Хозяин", "+996700000000").data
    animals, health, tasks = AnimalController(), HealthController(), TaskController()
    base = dict(tag="1", breed="arashan", sex="female", status="active")
    ewe = animals.save(farm, None, base).data
    ram = animals.save(farm, None, dict(base, tag="2", sex="male", status="dead")).data
    week_ago = date.today() - timedelta(days=7)
    assert health.add(ewe.id, dict(kind="vaccine", title="Ящур", done_date=week_ago - timedelta(days=1),
                                   next_date=week_ago)).ok
    assert tasks.add(farm, dict(title="Купить соль")).ok

    def overdue_titles():
        return [t.title for t in tasks.grouped(farm)["overdue"]]

    assert overdue_titles() == ["Ящур"] and tasks.urgency_map(farm) == {ewe.id: "red"}
    # проданная овца: напоминания пропадают из ленты, задача без животного остаётся
    assert animals.save(farm, ewe.id, dict(base, status="sold")).ok
    assert overdue_titles() == [] and tasks.urgency_map(farm) == {}
    assert [t.title for t in tasks.grouped(farm)["today"]] == ["Купить соль"]
    # ошибочный статус исправили — напоминание вернулось
    assert animals.save(farm, ewe.id, base).ok
    assert overdue_titles() == ["Ящур"]

    # выбывшему животному новую задачу не поставить: лента её всё равно не покажет
    assert tasks.add(farm, dict(title="Стрижка", animal_id=ram.id)).message == "err_animal_inactive"
    # партнёр в случке/ягнении — любой баран: отец ягнят мог выбыть за 5 месяцев суягности
    assert [a.id for a in animals.candidates(farm, "male")] == [ram.id]

    # удаляется только файл из папки фото, не из соседней с похожим именем
    animals.photo_dir = os.path.join(tmp, "photos")
    os.makedirs(animals.photo_dir + "_old")
    outside = os.path.join(animals.photo_dir + "_old", "x.jpg")
    open(outside, "w").close()
    animals.remove_photo(outside)
    assert os.path.exists(outside)
print("OK")
