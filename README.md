# llm-agent-evaluation

A tool-using LLM agent that answers questions about a product catalog, and the
evaluation harness that keeps it honest: versioned cases, scorers for correctness,
groundedness and tool use, and a replay mode so every check runs offline in CI.

Part of a five-project MLOps portfolio.

## Status

Milestone 1 in progress. This repo currently contains the skeleton and the catalog the
agent will query:

- [x] Repo skeleton, uv lock, ruff, pytest, CI, seeded synthetic catalog (#1)
- [ ] Catalog lookup tool and agent loop with replayable model client (#2)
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
| verify the catalog | `uv run --no-sync agent-eval-catalog --check` |
| regenerate the catalog | `uv run --no-sync agent-eval-catalog` |
| relock dependencies | `uv lock` |

## Limitations

- Synthetic catalog: it exercises the agent and the harness, not real retail data.
- No agent or evaluation yet; see the status list above.

## License

MIT.
