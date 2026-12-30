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

## D2 — Replay the model's responses, run everything else

A recording stores the question and the model's responses, not the tool results. On
replay the catalog search really runs, so a regression in the tool or the loop shows up
in the result. `ReplayClient` checks only that the question matches. It does not compare
the whole request, because a changed tool result or prompt would then stop the run with
a replay error, and the scorers could not say what went wrong.

Trade-off: replay cannot show that a prompt change makes the model answer differently.
That needs a new recording from the real API.

## D3 — Own agent loop, and no default model

The loop is written here instead of using the SDK's tool runner. Replay has to replace
the model call alone, and the scorers need every tool call with its result.

The model id must be given with `--model` or `AGENT_EVAL_MODEL`. Results and cost depend
on it, so a run should never pick one silently.
