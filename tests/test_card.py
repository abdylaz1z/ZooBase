"""Запуск: venv313/bin/python tests/test_card.py"""
import os
import sqlite3
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoobase.controllers import AnimalController, FarmController, GradingController  # noqa: E402
from zoobase.models import Grading, db, init_db  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "t.db")
    init_db(path)
    farm = FarmController().create("Ферма", "", "Хозяин", "+996700000000").data
    animals, gradings = AnimalController(), GradingController()
    base = dict(tag="1", breed="arashan", sex="female", status="active")
    ewe = animals.save(farm, None, base).data

    # старая база без новых колонок обновляется без потери животных
    db.close()
    with sqlite3.connect(path) as raw:
        for column in ("color", "birth_weight", "birth_place", "litter_size", "exit_date", "exit_reason", "card_no"):
            raw.execute(f"ALTER TABLE animal DROP COLUMN {column}")
    init_db(path)
    assert animals.get(ewe.id).tag == "1" and animals.get(ewe.id).color == ""

    card = dict(base, color="красная", birth_weight="4,5", litter_size="2", arrival_date=date(2025, 1, 5))
    assert animals.save(farm, ewe.id, card).ok
    saved = animals.get(ewe.id)
    assert (saved.color, saved.birth_weight, saved.arrival_date) == ("красная", "4.5", date(2025, 1, 5))
    assert animals.save(farm, ewe.id, dict(base, birth_weight="тяжёлый")).message == "err_measure"
    assert animals.save(farm, ewe.id, dict(base, litter_size="12")).message == "err_litter"

    assert gradings.add(ewe.id, None, {}).message == "err_grading_empty"
    assert gradings.add(ewe.id, None, {"weight": "много"}).message == "err_measure"
    assert gradings.add(999, None, {"weight": "1"}).message == "err_not_found"
    assert gradings.add(ewe.id, date(2025, 2, 11), {"weight": "82", "class": "1"}).ok
    assert gradings.add(ewe.id, date(2024, 2, 1), {"weight": "70,5"}).ok
    rows = gradings.list_for(ewe)
    assert [v["weight"] for _, v in rows] == ["70.5", "82"]
    assert gradings.delete(rows[0][0].id).ok and len(gradings.list_for(ewe)) == 1
    assert animals.delete(ewe.id).ok and Grading.select().count() == 0
print("OK")
