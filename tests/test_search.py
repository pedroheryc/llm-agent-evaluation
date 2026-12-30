import pytest

from agent_eval.catalog import generate_catalog
from agent_eval.search import MAX_RESULTS, SEARCH_CATALOG_TOOL, ToolInputError, search_catalog

CATALOG = generate_catalog()


def names(result):
    return [p["name"] for p in result["products"]]


def test_exact_name_comes_before_its_numbered_variant():
    # catalog order alone would not guarantee this for every pair, so reverse it
    result = search_catalog(CATALOG[::-1], "harbor kettle")
    assert names(result) == ["Harbor Kettle", "Harbor Kettle 2"]


def test_matches_whole_words_only():
    result = search_catalog(CATALOG, "kettle")
    assert result["total_matches"] == 7
    assert not any("Kettlebell" in name for name in names(result))


def test_plural_query_finds_singular_name():
    assert search_catalog(CATALOG, "kettles") == search_catalog(CATALOG, "kettle")


def test_finds_product_by_id():
    assert names(search_catalog(CATALOG, "p0148")) == ["Harbor Kettle"]


def test_unknown_product_returns_no_matches():
    assert search_catalog(CATALOG, "Harbor Toaster") == {"total_matches": 0, "products": []}


def test_filters_combine():
    filters = {"category": "home", "max_price_cents": 11_000, "in_stock": True}
    assert names(search_catalog(CATALOG, "kettle", filters)) == ["Harbor Kettle 2"]


def test_price_bounds_are_inclusive():
    filters = {"min_price_cents": 20_899, "max_price_cents": 20_899}
    assert names(search_catalog(CATALOG, "kettle", filters)) == ["Harbor Kettle"]


def test_in_stock_false_lists_only_sold_out_products():
    result = search_catalog(CATALOG, "", {"in_stock": False})
    assert result["products"]
    assert all(p["stock"] == 0 for p in result["products"])


def test_truncated_result_still_reports_the_total():
    result = search_catalog(CATALOG, "", {"category": "audio"})
    assert len(result["products"]) == MAX_RESULTS
    assert result["total_matches"] == sum(p["category"] == "audio" for p in CATALOG)


@pytest.mark.parametrize(
    ("query", "filters", "message"),
    [
        (None, None, "query must be a string"),
        ("", None, "give a query"),
        ("?!", {"in_stock": True}, "no letters or digits"),
        ("kettle", ["home"], "filters must be an object"),
        ("kettle", {"category": "kitchen"}, "category must be one of"),
        ("kettle", {"category": ["home"]}, "category must be one of"),
        ("kettle", {"max_price_cents": "100"}, "must be an integer"),
        ("kettle", {"in_stock": 1}, "true or false"),
        ("kettle", {"colour": "red"}, "unknown filter: colour"),
    ],
)
def test_rejects_invalid_arguments(query, filters, message):
    with pytest.raises(ToolInputError, match=message):
        search_catalog(CATALOG, query, filters)


def test_every_declared_filter_is_accepted():
    declared = SEARCH_CATALOG_TOOL["input_schema"]["properties"]["filters"]["properties"]
    values = {"category": "home", "min_price_cents": 0, "max_price_cents": 1, "in_stock": True}
    assert set(declared) == set(values)
    search_catalog(CATALOG, "kettle", values)
