import json

import pytest

from app.config import PROJECT_ROOT
from app.customize import apply_modifiers, build_custom_drinks, load_modifiers
from app.matching import MOODS

DATA = PROJECT_ROOT / "data"
CATALOG = json.loads((DATA / "beverages.json").read_text(encoding="utf-8"))
PRESETS = json.loads((DATA / "custom_drinks.json").read_text(encoding="utf-8"))
MODIFIERS = load_modifiers(DATA / "modifiers.json")


def by_id(drinks, drink_id):
    return next(d for d in drinks if d["id"] == drink_id)


def test_all_presets_build_without_errors():
    drinks = build_custom_drinks(CATALOG, MODIFIERS, PRESETS)
    assert len(drinks) == len(PRESETS)
    assert all(d["kind"] == "custom" for d in drinks)


def test_custom_drinks_have_unique_ids():
    drinks = build_custom_drinks(CATALOG, MODIFIERS, PRESETS)
    ids = [d["id"] for d in drinks]
    assert len(ids) == len(set(ids))


def test_oat_milk_replaces_steamed_milk():
    latte = next(b for b in CATALOG if b["id"] == "caffe-latte")
    custom = apply_modifiers(latte, ["oat-milk"], MODIFIERS)
    assert "steamed oat milk" in custom["ingredients"]
    assert not any(i == "steamed milk" for i in custom["ingredients"])


def test_sweetness_and_intensity_are_clamped():
    peppermint = next(b for b in CATALOG if b["id"] == "peppermint-mocha")  # already sweetness 5
    custom = apply_modifiers(peppermint, ["caramel-syrup", "vanilla-syrup"], MODIFIERS)
    assert custom["sweetness"] == 5

    americano = next(b for b in CATALOG if b["id"] == "americano")  # already intensity 5
    custom = apply_modifiers(americano, ["extra-shot"], MODIFIERS)
    assert custom["intensity"] == 5


def test_iced_modifier_changes_temperature():
    americano = next(b for b in CATALOG if b["id"] == "americano")
    custom = apply_modifiers(americano, ["iced"], MODIFIERS)
    assert custom["temperature"] == "iced"
    assert "ice" in custom["ingredients"]


def test_iced_americano_uses_cold_water():
    americano = next(b for b in CATALOG if b["id"] == "americano")
    custom = apply_modifiers(americano, ["iced"], MODIFIERS)
    assert "cold water" in custom["ingredients"]
    assert "hot water" not in custom["ingredients"]


def test_custom_drink_records_its_base_and_modifiers():
    latte = next(b for b in CATALOG if b["id"] == "caffe-latte")
    custom = apply_modifiers(latte, ["oat-milk", "vanilla-syrup"], MODIFIERS)
    assert custom["based_on"] == "Caffè Latte"
    assert custom["customizations"] == ["oat milk", "vanilla"]
    assert custom["name"] == "Caffè Latte with oat milk, vanilla"


def test_custom_drink_moods_come_from_base_and_modifiers():
    latte = next(b for b in CATALOG if b["id"] == "caffe-latte")
    custom = apply_modifiers(latte, ["vanilla-syrup"], MODIFIERS)
    assert "cozy" in custom["moods"]
    assert set(custom["moods"]) <= set(MOODS)


def test_custom_drink_is_unverified_like_its_base():
    drinks = build_custom_drinks(CATALOG, MODIFIERS, PRESETS)
    assert all(d["verified"] is False for d in drinks)


def test_unknown_base_is_rejected():
    with pytest.raises(ValueError, match="unknown base"):
        build_custom_drinks(CATALOG, MODIFIERS, [{"base": "nope", "modifiers": ["iced"]}])


def test_unknown_modifier_is_rejected():
    with pytest.raises(ValueError, match="unknown modifier"):
        build_custom_drinks(CATALOG, MODIFIERS, [{"base": "caffe-latte", "modifiers": ["gold-leaf"]}])


def test_modifier_missing_required_key_is_rejected(tmp_path):
    bad = tmp_path / "modifiers.json"
    bad.write_text(json.dumps({"x": {"group": "syrup", "label": "x"}}), encoding="utf-8")
    with pytest.raises(ValueError, match="missing"):
        load_modifiers(bad)
