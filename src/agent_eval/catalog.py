"""Seeded synthetic product catalog.

The catalog is the agent's only source of truth, so it must be reproducible: the same
seed always yields byte-identical JSON. Prices are stored as integer cents to keep the
serialized form free of float formatting quirks.
"""

from __future__ import annotations

import json
import random
from typing import TypedDict

DEFAULT_SEED = 20261122
DEFAULT_SIZE = 200
SCHEMA_VERSION = 1

# category -> (nouns, price range in cents)
CATEGORIES: dict[str, tuple[tuple[str, ...], tuple[int, int]]] = {
    "audio": (("Headphones", "Earbuds", "Speaker", "Soundbar", "Microphone"), (1_999, 49_999)),
    "computing": (("Laptop Stand", "Keyboard", "Mouse", "Monitor", "USB-C Hub"), (1_499, 89_999)),
    "home": (("Desk Lamp", "Kettle", "Air Purifier", "Blender", "Coffee Grinder"), (999, 39_999)),
    "outdoor": (("Tent", "Backpack", "Water Bottle", "Headlamp", "Sleeping Bag"), (799, 59_999)),
    "fitness": (
        ("Yoga Mat", "Dumbbell Set", "Jump Rope", "Foam Roller", "Kettlebell"),
        (599, 29_999),
    ),
    "office": (
        ("Notebook", "Desk Organizer", "Office Chair", "Whiteboard", "Pen Set"),
        (299, 49_999),
    ),
}
ADJECTIVES = (
    "Aero", "Basalt", "Cobalt", "Drift", "Ember", "Fjord", "Granite", "Harbor",
    "Iris", "Juniper", "Kestrel", "Lumen", "Meridian", "Nimbus", "Onyx", "Pioneer",
)  # fmt: skip


class Product(TypedDict):
    id: str
    name: str
    category: str
    price_cents: int
    stock: int


def generate_catalog(seed: int = DEFAULT_SEED, size: int = DEFAULT_SIZE) -> list[Product]:
    """Return ``size`` products with unique ids and names, deterministic for ``seed``."""
    if size < 1:
        raise ValueError("size must be positive")
    rng = random.Random(seed)
    categories = sorted(CATEGORIES)
    products: list[Product] = []
    seen_names: set[str] = set()
    for index in range(1, size + 1):
        category = categories[(index - 1) % len(categories)]
        nouns, (low, high) = CATEGORIES[category]
        name = f"{rng.choice(ADJECTIVES)} {rng.choice(nouns)}"
        if name in seen_names:  # repeat names become a numbered line: "Onyx Kettle 2"
            model = 2
            while f"{name} {model}" in seen_names:
                model += 1
            name = f"{name} {model}"
        seen_names.add(name)
        stock = 0 if rng.random() < 0.1 else rng.randint(1, 250)
        products.append(
            Product(
                id=f"P{index:04d}",
                name=name,
                category=category,
                # end prices in 99 cents, like a real shelf
                price_cents=rng.randint(low // 100, high // 100) * 100 + 99,
                stock=stock,
            )
        )
    return products


def to_json(products: list[Product], seed: int) -> str:
    """Serialize the catalog with a stable layout (sorted keys, LF, trailing newline)."""
    document = {"schema_version": SCHEMA_VERSION, "seed": seed, "products": products}
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
