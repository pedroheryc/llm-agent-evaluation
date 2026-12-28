import pytest

from agent_eval.catalog import CATEGORIES, generate_catalog, to_json


def test_same_seed_is_byte_identical():
    assert to_json(generate_catalog(seed=7), 7) == to_json(generate_catalog(seed=7), 7)


def test_different_seed_changes_catalog():
    assert generate_catalog(seed=1) != generate_catalog(seed=2)


def test_default_catalog_shape():
    products = generate_catalog()
    assert len(products) == 200
    assert len({p["id"] for p in products}) == 200
    assert len({p["name"] for p in products}) == 200
    assert {p["category"] for p in products} == set(CATEGORIES)
    for p in products:
        assert set(p) == {"id", "name", "category", "price_cents", "stock"}
        low, high = CATEGORIES[p["category"]][1]
        assert low <= p["price_cents"] <= high + 99
        assert p["price_cents"] % 100 == 99
        assert p["stock"] >= 0


def test_catalog_includes_out_of_stock_items():
    # the agent must be able to answer "is X available?" with a no
    assert any(p["stock"] == 0 for p in generate_catalog())


def test_rejects_empty_size():
    with pytest.raises(ValueError):
        generate_catalog(size=0)
