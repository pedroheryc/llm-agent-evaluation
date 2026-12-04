# Design decisions

Short records of choices worth defending in a review or interview.

## D1 — Seeded synthetic catalog committed as JSON

The agent answers questions about a product catalog, and evaluation cases will assert
exact answers and cited product ids. That only works if the catalog never drifts, so
it is generated from a fixed seed with the standard library's `random.Random`, written
with sorted keys and a trailing newline, and committed. CI regenerates it and fails if
a single byte differs. Synthetic data also keeps the license clean and lets the catalog
include deliberate edge cases (out-of-stock items, repeated product names).

Prices are stored as `price_cents` (integer) rather than a float `price`: the JSON form
stays exact, and the agent has to format currency itself, which is a useful thing to
evaluate. Trade-off: the field name differs from the plain "price" in the issue text.
