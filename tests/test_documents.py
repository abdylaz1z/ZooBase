"""Запуск: venv313/bin/python tests/test_documents.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image  # noqa: E402

from zoobase.controllers import AnimalController, DocumentController, FarmController  # noqa: E402
from zoobase.models import init_db  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    init_db(os.path.join(tmp, "t.db"))
    farm = FarmController().create("Ферма", "", "Хозяин", "+996700000000").data
    animals, docs = AnimalController(), DocumentController()
    docs.doc_dir, animals.documents = os.path.join(tmp, "docs"), docs
    ewe = animals.save(farm, None, dict(tag="1", breed="arashan", sex="female", status="active")).data
    src = os.path.join(tmp, "scan.png")
    Image.new("RGB", (3000, 1500), "gray").save(src)

    assert not docs.add(farm, None, "bad_kind", src).ok
    assert not docs.add(farm, None, "vet", os.path.join(tmp, "missing.jpg")).ok
    assert not docs.add(farm, 999, "vet", src).ok
    farm_doc = docs.add(farm, None, "other", src).data
    ewe_doc = docs.add(farm, ewe.id, "vet", src).data
    with Image.open(ewe_doc.path) as saved:
        assert max(saved.size) == 2000
    assert len(docs.list_for(farm)) == 2
    assert [d.id for d in docs.list_for(farm, ewe.id)] == [ewe_doc.id]

    assert animals.delete(ewe.id).ok  # вместе с животным уходят и файлы его документов
    assert not os.path.exists(ewe_doc.path) and os.path.exists(farm_doc.path)
    assert docs.delete(farm_doc.id).ok
    assert not os.path.exists(farm_doc.path) and docs.list_for(farm) == []
print("OK")
