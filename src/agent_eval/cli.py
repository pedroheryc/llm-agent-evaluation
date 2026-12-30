"""``agent-eval-ask``: ask the agent one question, from a recording or the real API."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import anthropic

from agent_eval.agent import AgentError, AgentResult, run_agent
from agent_eval.catalog import DEFAULT_PATH, load_catalog
from agent_eval.clients import AnthropicClient, RecordingClient, ReplayClient, ReplayError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-eval-ask",
        description="Ask the catalog agent one question and show the searches it made.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--replay", type=Path, metavar="FILE", help="replay a recording, offline")
    source.add_argument("--question", help="ask the real API; needs credentials and costs money")
    parser.add_argument(
        "--model",
        default=os.environ.get("AGENT_EVAL_MODEL"),
        help="model id for --question (default: $AGENT_EVAL_MODEL)",
    )
    parser.add_argument("--record", type=Path, metavar="FILE", help="save the --question run")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_PATH)
    args = parser.parse_args(argv)
    if args.replay and args.record:
        parser.error("--record needs --question")
    if args.question and not args.model:
        parser.error("--question needs --model or AGENT_EVAL_MODEL")

    try:
        products = load_catalog(args.catalog)
        if args.replay:
            client = ReplayClient.from_file(args.replay)
            result = run_agent(client.question, client, products)
        else:
            client = RecordingClient(AnthropicClient(args.model))
            result = run_agent(args.question, client, products)
            if args.record:
                client.save(args.record)
    except (AgentError, ReplayError, anthropic.AnthropicError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    _print_result(result)
    return 0


def _print_result(result: AgentResult) -> None:
    for call in result.tool_calls:
        outcome = call.error or ", ".join(call.returned_ids) or "no matches"
        print(f"{call.name}({json.dumps(call.input, ensure_ascii=False)}) -> {outcome}")
    print(result.answer)


if __name__ == "__main__":
    raise SystemExit(main())
