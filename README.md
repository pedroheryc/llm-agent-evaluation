# llm-agent-evaluation

A tool-using LLM agent that answers questions about a product catalog, and the
evaluation harness that keeps it honest: versioned cases, scorers for correctness,
groundedness and tool use, and a replay mode so every check runs offline in CI.

Part of a five-project MLOps portfolio.

## Status

Milestone 1 in progress. This repo currently contains the catalog and the agent that
queries it, with recorded runs that replay offline:

- [x] Repo skeleton, uv lock, ruff, pytest, CI, seeded synthetic catalog (#1)
- [x] Catalog lookup tool and agent loop with replayable model client (#2)
- [ ] Versioned evaluation cases and scorers (#3)
- [ ] CI regression gate with readable diagnosis (#4)
- [ ] Latency and cost tracking on real API runs (#5)

## Catalog

`data/catalog.json` holds 200 synthetic products (`id`, `name`, `category`,
`price_cents`, `stock`) across six categories, generated from seed `20261122`. It is
committed so evaluation cases can reference stable product ids, and CI regenerates it
and fails if any byte differs. About 1 in 10 products is out of stock and some names
repeat with a numbered suffix, so the agent faces "not available" answers and
near-duplicate names. Why the catalog is synthetic and why prices are integer cents:
[docs/decisions.md](docs/decisions.md).

```json
{
  "category": "audio",
  "id": "P0001",
  "name": "Harbor Soundbar",
  "price_cents": 5099,
  "stock": 10
}
```

## Agent

The agent has one tool, `search_catalog(query, filters)`, and loops until the model
answers, for at most six model calls. It answers from the search results and cites
product ids as `[P0148]`. The loop talks to a `ModelClient`:

- `AnthropicClient` calls the real API.
- `ReplayClient` serves the responses saved in a recording, offline. The search itself
  still runs against the catalog.

```bash
uv run --no-sync agent-eval-ask --replay evals/recordings/harbor-kettle-price.json
```

```text
search_catalog({"query": "Harbor Kettle"}) -> P0148, P0178
The Harbor Kettle costs $208.99 [P0148].
```

To ask the real API, set `ANTHROPIC_API_KEY` and choose a model. This costs money and
never runs in CI. `--record` saves the run as a new recording:

```bash
uv run --no-sync agent-eval-ask --model <model-id> \
  --question "Is the Pioneer Mouse in stock?" --record evals/recordings/pioneer-mouse.json
```

## Quickstart

Requires Python 3.11 or 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/pedroheryc/llm-agent-evaluation.git
cd llm-agent-evaluation
uv sync --locked
uv run --no-sync pytest
uv run --no-sync agent-eval-catalog --check   # -> data/catalog.json matches seed 20261122
```

## Commands

| task | command |
|---|---|
| install | `uv sync --locked` |
| tests | `uv run --no-sync pytest` |
| lint | `uv run --no-sync ruff check . && uv run --no-sync ruff format --check .` |
| replay a recorded run | `uv run --no-sync agent-eval-ask --replay <file>` |
| verify the catalog | `uv run --no-sync agent-eval-catalog --check` |
| regenerate the catalog | `uv run --no-sync agent-eval-catalog` |
| relock dependencies | `uv lock` |

## Limitations

- Synthetic catalog: it exercises the agent and the harness, not real retail data.
- The one committed recording is hand-written in the API's response format (its `origin`
  field says so). It tests the loop, not how well a real model answers.
- No evaluation yet; see the status list above.

## License

MIT.
