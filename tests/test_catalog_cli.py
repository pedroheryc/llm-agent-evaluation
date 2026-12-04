from pathlib import Path

from agent_eval.catalog import DEFAULT_SEED, generate_catalog, load_catalog, main, to_json

REPO_ROOT = Path(__file__).resolve().parents[1]
COMMITTED = REPO_ROOT / "data" / "catalog.json"


def test_committed_catalog_regenerates_byte_identically():
    expected = to_json(generate_catalog(DEFAULT_SEED), DEFAULT_SEED).encode("utf-8")
    assert COMMITTED.read_bytes() == expected


def test_write_then_check_passes(tmp_path, capsys):
    out = tmp_path / "catalog.json"
    assert main(["--seed", "3", "--size", "10", "--output", str(out)]) == 0
    assert main(["--seed", "3", "--size", "10", "--output", str(out), "--check"]) == 0
    assert len(load_catalog(out)) == 10
    assert "matches seed 3" in capsys.readouterr().out


def test_check_fails_on_edited_file(tmp_path, capsys):
    out = tmp_path / "catalog.json"
    main(["--seed", "3", "--size", "10", "--output", str(out)])
    out.write_text(out.read_text().replace('"stock": ', '"stock": 1', 1))
    assert main(["--seed", "3", "--size", "10", "--output", str(out), "--check"]) == 1
    assert "does not match seed 3" in capsys.readouterr().err


def test_check_fails_on_missing_file(tmp_path):
    assert main(["--output", str(tmp_path / "missing.json"), "--check"]) == 1
