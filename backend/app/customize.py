"""Customized drinks: a menu drink plus modifiers.

A custom drink is a menu drink with modifiers applied. Each modifier nudges
sweetness and intensity and adds moods, flavors and ingredients. The result is
a suggestion you can order by asking for those modifiers. It is not an official
menu item, and it inherits the base drink's unverified status.

Presets in data/custom_drinks.json are curated pairs. Generating every
combination would produce drinks nobody has tested, so each one is chosen.
"""

import json
from pathlib import Path

REQUIRED_MODIFIER_KEYS = {"group", "label", "ingredients", "sweetness", "intensity", "moods", "flavors"}


def _clamp(value: int) -> int:
    return max(1, min(5, value))


def load_modifiers(path: Path) -> dict[str, dict]:
    modifiers = json.loads(path.read_text(encoding="utf-8"))
    for name, spec in modifiers.items():
        missing = REQUIRED_MODIFIER_KEYS - spec.keys()
        if missing:
            raise ValueError(f"modifier {name!r} is missing {sorted(missing)}")
    return modifiers


def apply_modifiers(base: dict, names: list[str], modifiers: dict[str, dict]) -> dict:
    sweetness, intensity = base["sweetness"], base["intensity"]
    temperature = base["temperature"]
    moods, flavors = list(base["moods"]), list(base["flavors"])
    ingredients = list(base["ingredients"])
    labels = []

    for name in names:
        spec = modifiers[name]
        labels.append(spec["label"])
        sweetness += spec["sweetness"]
        intensity += spec["intensity"]
        temperature = spec.get("temperature", temperature)
        moods += [m for m in spec["moods"] if m not in moods]
        flavors += [f for f in spec["flavors"] if f not in flavors]

        if spec["group"] == "milk":
            # Swap the steamed milk for the requested one, so the drink doesn't list two milks.
            had_steamed = any(i.startswith("steamed") and "milk" in i for i in ingredients)
            ingredients = [i for i in ingredients if not (i.startswith("steamed") and "milk" in i)]
            for item in spec["ingredients"]:
                ingredients.append(f"steamed {item}" if had_steamed else item)
        else:
            for item in spec["ingredients"]:
                if item not in ingredients:
                    ingredients.append(item)

    if temperature == "iced" and base["temperature"] != "iced":
        # An iced drink is built with cold water, not hot.
        ingredients = ["cold water" if i == "hot water" else i for i in ingredients]

    return {
        "id": "custom-" + base["id"] + "-" + "-".join(names),
        "name": f"{base['name']} with {', '.join(labels)}",
        "category": base["category"],
        "temperature": temperature,
        "sweetness": _clamp(sweetness),
        "intensity": _clamp(intensity),
        "flavors": flavors,
        "ingredients": ingredients,
        "moods": moods,
        "description": f"A customized {base['name']}. Ask for: {', '.join(labels)}.",
        "seasonal": False,
        "verified": False,
        "kind": "custom",
        "based_on": base["name"],
        "customizations": labels,
    }


def build_custom_drinks(catalog: list[dict], modifiers: dict[str, dict], presets: list[dict]) -> list[dict]:
    by_id = {drink["id"]: drink for drink in catalog}
    drinks = []
    for preset in presets:
        base = by_id.get(preset["base"])
        if base is None:
            raise ValueError(f"custom drink preset references unknown base {preset['base']!r}")
        for name in preset["modifiers"]:
            if name not in modifiers:
                raise ValueError(f"custom drink preset uses unknown modifier {name!r}")
        drinks.append(apply_modifiers(base, preset["modifiers"], modifiers))
    return drinks
