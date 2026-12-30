# Contributing

Product catalog (seeded, synthetic) → catalog tool → agent loop → replayable evaluation.

## Commands (run from repo root)

```bash
uv sync --locked                                # install the locked environment
uv run --no-sync pytest                         # must pass before any commit
uv run --no-sync ruff check . && uv run --no-sync ruff format --check .
uv run --no-sync agent-eval-catalog --check     # catalog matches its seed
uv run --no-sync agent-eval-catalog             # regenerate data/catalog.json
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit `uv.lock` in the
same commit.

## Structure

- `src/agent_eval/catalog.py` — seeded catalog generator and `agent-eval-catalog` CLI
- `src/agent_eval/search.py` — `search_catalog` tool: schema, validation, matching
- `src/agent_eval/clients.py` — `ModelClient` interface; API, replay and recording clients
- `src/agent_eval/agent.py` — system prompt and agent loop
- `src/agent_eval/cli.py` — `agent-eval-ask` CLI
- `evals/recordings/` — model responses for replay; `origin` is `recorded` or `hand-written`
- `data/catalog.json` — generated catalog; never edit by hand, regenerate from the seed
- `tests/` — tests write into tmp dirs; `conftest.py` fails any test that opens a connection
- `docs/decisions.md` — append a decision when making a non-obvious choice

## Conventions

- English for code, docs, issues, PRs. Python 3.11+, ruff, line length 100.
- One logical change per commit; imperative subject (`Add catalog search tool`).
  No `Co-Authored-By` trailers.
- Work on `feat/<issue-number>-<slug>` branches; open a PR that links the issue.
  Never push to `main`, never merge.
- Changing the catalog seed, size or generator changes product ids that evaluation cases
  depend on: regenerate, update the affected cases in the same PR and say so in the PR.
- If the README example output changes, update it in the same commit and explain why.

## Publication limits

- Only synthetic or public data with a compatible license. No employer code, data,
  names or infrastructure.
- Never commit API keys, `.env`, secrets or tokens. Real-API runs read
  `ANTHROPIC_API_KEY` from the environment only and never run in CI.
- Recorded model responses committed for replay must contain only synthetic catalog
  content.
- Commit author/email come from the repo-local git config set by the owner; do not
  change them. Do not invent activity: every commit must be a useful, tested change.
