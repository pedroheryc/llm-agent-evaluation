"""Seeded synthetic product catalog.

The catalog is the agent's only source of truth, so it must be reproducible: the same
seed always yields byte-identical JSON. Prices are stored as integer cents to keep the
serialized form free of float formatting quirks.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import TypedDict

DEFAULT_SEED = 20261122
DEFAULT_SIZE = 200
DEFAULT_PATH = Path("data/catalog.json")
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


def load_catalog(path: Path = DEFAULT_PATH) -> list[Product]:
    """Read the committed catalog's products."""
    return json.loads(path.read_text(encoding="utf-8"))["products"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-eval-catalog",
        description="Regenerate the synthetic product catalog from its seed.",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--size", type=int, default=DEFAULT_SIZE)
    parser.add_argument("--output", type=Path, default=DEFAULT_PATH)
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit 1 if the file differs from what the seed produces",
    )
    args = parser.parse_args(argv)

    expected = to_json(generate_catalog(args.seed, args.size), args.seed)
    if args.check:
        current = args.output.read_bytes() if args.output.exists() else b""
        if current != expected.encode("utf-8"):
            print(
                f"{args.output} does not match seed {args.seed}; run agent-eval-catalog",
                file=sys.stderr,
            )
            return 1
        print(f"{args.output} matches seed {args.seed}")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(expected.encode("utf-8"))
    print(f"wrote {args.size} products to {args.output} (seed {args.seed})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
