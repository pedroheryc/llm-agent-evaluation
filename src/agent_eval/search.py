"""The agent's only tool: ``search_catalog(query, filters)`` over the product catalog.

Every word of the query must match a whole word of the product name or its id, so
"kettle" does not return a "Kettlebell". Arguments come from a model, so they are
validated here and a bad call raises ``ToolInputError`` instead of guessing.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

from agent_eval.catalog import CATEGORIES, Product

MAX_RESULTS = 10

SEARCH_CATALOG_TOOL: dict[str, Any] = {
    "name": "search_catalog",
    "description": (
        "Search the product catalog. Returns products with id, name, category, price_cents "
        "and stock. Every word of the query must appear in the product name, or be the "
        "product id. Use an empty query to list products by filters alone. At most "
        f"{MAX_RESULTS} products are returned; total_matches says how many matched."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Product name, part of it, or a product id such as P0001.",
            },
            "filters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": sorted(CATEGORIES)},
                    "min_price_cents": {"type": "integer"},
                    "max_price_cents": {"type": "integer"},
                    "in_stock": {
                        "type": "boolean",
                        "description": "true: only products in stock; false: only sold out.",
                    },
                },
                "additionalProperties": False,
            },
        },
        "required": ["query"],
        "additionalProperties": False,
    },
}


class ToolInputError(ValueError):
    """The arguments of a tool call are invalid; the message is safe to show the model."""


class SearchResult(TypedDict):
    total_matches: int
    products: list[Product]


def search_catalog(
    products: Sequence[Product], query: str, filters: Mapping[str, Any] | None = None
) -> SearchResult:
    """Return the matching products: exact name first, then catalog order."""
    if not isinstance(query, str):
        raise ToolInputError("query must be a string")
    filters = _validated_filters(filters)
    terms = _words(query)
    if not terms and query.strip():
        raise ToolInputError("query has no letters or digits")
    if not terms and not filters:
        raise ToolInputError("give a query or at least one filter")

    matches = [p for p in products if _matches_terms(p, terms) and _matches_filters(p, filters)]
    matches.sort(key=lambda p: _words(p["name"]) != terms)  # stable: keeps catalog order
    return SearchResult(total_matches=len(matches), products=matches[:MAX_RESULTS])


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _matches_terms(product: Product, terms: list[str]) -> bool:
    words = {*_words(product["name"]), product["id"].lower()}
    # "kettles" finds "Kettle"; the catalog's own plurals ("Headphones") match as they are
    return all(term in words or term.removesuffix("s") in words for term in terms)


def _matches_filters(product: Product, filters: Mapping[str, Any]) -> bool:
    return (
        filters.get("category", product["category"]) == product["category"]
        and filters.get("min_price_cents", product["price_cents"]) <= product["price_cents"]
        and filters.get("max_price_cents", product["price_cents"]) >= product["price_cents"]
        and filters.get("in_stock", product["stock"] > 0) == (product["stock"] > 0)
    )


def _validated_filters(filters: Mapping[str, Any] | None) -> Mapping[str, Any]:
    if filters is None:
        return {}
    if not isinstance(filters, Mapping):
        raise ToolInputError("filters must be an object")
    for name, value in filters.items():
        if name == "category":
            if value not in sorted(CATEGORIES):
                raise ToolInputError(f"category must be one of {', '.join(sorted(CATEGORIES))}")
        elif name in ("min_price_cents", "max_price_cents"):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ToolInputError(f"{name} must be an integer")
        elif name == "in_stock":
            if not isinstance(value, bool):
                raise ToolInputError("in_stock must be true or false")
        else:
            raise ToolInputError(f"unknown filter: {name}")
    return filters
