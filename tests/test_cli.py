import os
from pathlib import Path

import pytest

from agent_eval import cli
from agent_eval.clients import ReplayClient

REPO_ROOT = Path(__file__).resolve().parents[1]
RECORDING = REPO_ROOT / "evals" / "recordings" / "harbor-kettle-price.json"
CATALOG = ["--catalog", str(REPO_ROOT / "data" / "catalog.json")]
OUTPUT = """\
search_catalog({"query": "Harbor Kettle"}) -> P0148, P0178
The Harbor Kettle costs $208.99 [P0148].
"""


@pytest.fixture(autouse=True)
def no_model_in_environment(monkeypatch):
    monkeypatch.delenv("AGENT_EVAL_MODEL", raising=False)


def test_replay_prints_searches_and_answer(capsys):
    assert cli.main(["--replay", str(RECORDING), *CATALOG]) == 0
    assert capsys.readouterr().out == OUTPUT


def test_readme_shows_the_real_output():
    assert OUTPUT in (REPO_ROOT / "README.md").read_text(encoding="utf-8")


def test_recorded_question_replays_with_the_same_output(tmp_path, capsys, monkeypatch):
    # stand in for the API with the committed recording
    monkeypatch.setattr(cli, "AnthropicClient", lambda model: ReplayClient.from_file(RECORDING))
    question = ReplayClient.from_file(RECORDING).question
    saved = tmp_path / "run.json"

    asked = ["--question", question, "--model", "test-model", "--record", str(saved)]
    assert cli.main([*asked, *CATALOG]) == 0
    assert cli.main(["--replay", str(saved), *CATALOG]) == 0
    assert capsys.readouterr().out == OUTPUT * 2


def test_missing_credentials_are_a_clean_error(tmp_path, capsys, monkeypatch):
    for name in [n for n in os.environ if n.startswith("ANTHROPIC_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))  # no stored sign-in either
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert cli.main(["--question", "Any kettles?", "--model", "test-model", *CATALOG]) == 1
    assert "set ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_missing_recording_is_a_clean_error(tmp_path, capsys):
    assert cli.main(["--replay", str(tmp_path / "none.json"), *CATALOG]) == 1
    assert "none.json" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--question", "Any kettles?"], "needs --model or AGENT_EVAL_MODEL"),
        (["--replay", "r.json", "--record", "s.json"], "--record needs --question"),
        ([], "one of the arguments --replay --question is required"),
    ],
)
def test_rejects_incomplete_arguments(args, message, capsys):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(args)
    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err
