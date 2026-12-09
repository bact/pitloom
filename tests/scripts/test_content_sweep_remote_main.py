# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The remote-route mode of the sweep (``scripts/content_sweep
--remote``): a seeded mini-corpus through the mode, the order of its
report, its exit status, the driver, and one real run of this tree
against itself on ``127.0.0.1``.

See also: ``test_content_sweep_remote_classify.py`` (the classes),
``test_content_sweep_remote_servers.py`` (the servers and the guard).
"""

import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

#: The name of the socket time limit the driver sets.
_LIMIT = "SOCKET_TIMEOUT_SECONDS"

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "content_sweep"
ID = "https://spdx.org/spdxdocs/x"
ONLY = ["hub-401/*", "pypi-wheel-only/annotation-full"]


def _sbom(statement: dict[str, Any], comment: str = "") -> bytes:
    """A small SBOM: one model with a fields statement."""
    model: dict[str, Any] = {
        "type": "ai_AIPackage",
        "spdxId": f"{ID}#model",
        "name": "sweep/x",
    }
    if comment:
        model["comment"] = comment
    annotation = {
        "type": "Annotation",
        "spdxId": f"{ID}#Annotation-1",
        "subject": f"{ID}#model",
        "statement": json.dumps({"kind": "fields", **statement}),
    }
    return json.dumps({"@graph": [model, annotation]}).encode("ascii")


def _seeded(remote_sweep: dict[str, ModuleType], runs: list[Any]) -> dict[str, Any]:
    """The seeded results of *runs*: the base in today's form; the head
    with one claim of the same source (explained), one entry lost and one
    stderr line added (unexplained) in the first run, and no entry at all
    in the last."""
    run_files = remote_sweep["_cs_diff"].RunFiles
    legacy = {
        "name": {"source": "Hugging Face Hub", "location": "model_id"},
        "licence": {"source": "Hugging Face Hub", "location": "model card"},
    }
    claim = {
        "source": "Hugging Face Hub API",
        "kind": "registry",
        "location": "#/id",
        "asserter": "other-party",
        "basis": "declared",
    }
    base, head = {}, {}
    for _, _, run in runs:
        base[run] = run_files(0, b"", b"", _sbom({"legacy": legacy}))
        head[run] = run_files(0, b"", b"", _sbom({"legacy": legacy}))
    first, last = runs[0][2], runs[-1][2]
    head[first] = run_files(
        0, b"", b"WARNING: new\n", _sbom({"field": {"name": claim}})
    )
    head[last] = run_files(0, b"", b"", _sbom({}))
    return {"base": base, "head": head}


def _args(tmp_path: Path, only: list[str]) -> Any:
    main = sys.modules["content_sweep_main"]
    out = tmp_path / "out"
    return main._parser().parse_args(  # pylint: disable=protected-access
        ["--remote", "--base", str(REPO), "--head", str(REPO), "--out", str(out)]
        + [arg for pattern in only for arg in ("--only", pattern)]
    )


@pytest.mark.loopback
def test_a_seeded_mini_corpus_through_the_mode(
    remote_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    seen: dict[str, Any] = {}

    def run_trees(roots: Any, runs: Any, setting: Any) -> Any:
        # The servers are up while the trees run, and the runs are theirs.
        assert setting.loopback.base.startswith("http://127.0.0.1:")
        assert setting.configs == remote_sweep["_cs_remote_corpus"].CONFIGS
        seen.update(roots=roots, runs=[run for _, _, run in runs])
        return {"base": "<base>/src", "head": "<head>/src"}, _seeded(remote_sweep, runs)

    code = remote_sweep["_cs_remote_main"].sweep(_args(tmp_path, ONLY), run_trees)
    assert code == 1
    first, last = "hub-401/annotation-full", "pypi-wheel-only/annotation-full"
    assert seen["runs"] == [
        first,
        "hub-401/annotation-minimal",
        "hub-401/comment-full",
        "hub-401/comment-minimal",
        last,
    ]
    shown = capsys.readouterr()
    # Counts by class in the table's order (unexplained first), then each
    # unexplained difference sorted by run and entry, then the lost runs.
    assert shown.out.splitlines() == [
        "CLASS=UNEXPLAINED COUNT=4",
        "CLASS=claim-form COUNT=1",
        f"UNEXPLAINED={first} FIELD=licence "
        'DETAIL="ai_AIPackage sweep/x | statement.legacy: entry lost, no claim"',
        f'UNEXPLAINED={first} FIELD=line DETAIL="stderr | line: output"',
        f"UNEXPLAINED={last} FIELD=licence "
        'DETAIL="ai_AIPackage sweep/x | statement.legacy: entry lost, no claim"',
        f"UNEXPLAINED={last} FIELD=name "
        'DETAIL="ai_AIPackage sweep/x | statement.legacy: entry lost, no claim"',
        f"LOST={last}",
    ]
    assert shown.err.splitlines()[-1] == (
        "INFO: inputs=2 runs=5 differences=5 unexplained=4 lost=1"
    )
    out = tmp_path / "out"
    found = [
        json.loads(line)
        for line in (out / "findings.jsonl").read_text().split("\n")
        if line
    ]
    assert [f["cls"] for f in found].count("claim-form") == 1
    assert found[0]["run"] == first
    assert found[-1]["base"] == '{"location": "model_id", "source": "Hugging Face Hub"}'
    summary = (out / "summary.md").read_bytes().decode("ascii")
    headings = [line for line in summary.split("\n") if line.startswith("#")]
    assert headings == [
        "# Remote-route sweep",
        "## Inputs left out",
        "## Runs not clean",
        "## Differences by class",
        "## By class and entry",
        "## By input",
        "## UNEXPLAINED",
        "## Runs that lost every provenance entry",
    ]
    assert "Unexplained: 4" in summary
    assert "| claim-form | `name` | 1 |" in summary
    assert "| `hub-401` | 2 | 1 |" in summary
    assert f"- `{last}`\n" in summary
    assert "- base: `<base>/src`" in summary


def test_the_report_with_nothing_found(remote_sweep: dict[str, ModuleType]) -> None:
    main = remote_sweep["_cs_remote_main"]
    data = {
        "found": [],
        "pitloom": {"base": "<base>", "head": "<head>"},
        "inputs": 1,
        "runs": 4,
        "statuses": [],
        "skipped": ["`git-*`: no git"],
        "lost": [],
    }
    summary = main.summary_markdown(data)
    assert "Unexplained: 0" in summary
    assert "- `git-*`: no git\n" in summary
    assert summary.count("None.") == 3
    assert summary.endswith("None.\n")
    assert main.data_lines([], []) == []


def test_a_run_of_one_side_only_is_unexplained(
    remote_sweep: dict[str, ModuleType],
) -> None:
    main = remote_sweep["_cs_remote_main"]
    records = {("ai_AIPackage m", "statement.legacy", "name"): "x"}
    found = main.classify({"a/annotation-full": records}, {"b/comment-full": records})
    assert [(f.cls, f.run, f.detail) for f in found] == [
        ("UNEXPLAINED", "a/annotation-full", "run on base only"),
        ("UNEXPLAINED", "b/comment-full", "run on head only"),
    ]
    # Lost: an entry on the base, none on the head or no head run at all.
    head = {"a/annotation-full": {("run", "run.setting", "x"): "y"}}
    assert main.lost_runs({"a/annotation-full": records}, head) == ["a/annotation-full"]
    assert main.lost_runs({"a/annotation-full": records}, {}) == ["a/annotation-full"]
    assert not main.lost_runs({"a/annotation-full": {}}, {})
    assert not main.lost_runs({"a/x": records}, {"a/x": records})


def test_a_comment_run_is_read_against_the_heads_full_statement(
    remote_sweep: dict[str, ModuleType],
) -> None:
    main = remote_sweep["_cs_remote_main"]
    model = "ai_AIPackage m"
    entry = "Source: Hugging Face Hub | Field: model card YAML (pipeline_tag)"
    claim = json.dumps(
        {
            "asserter": "originator",
            "basis": "declared",
            "kind": "card",
            "location": "#/pipeline_tag",
            "source": "README.md",
        }
    )
    base = {"m/comment-full": {(model, "comment.v1", "domain"): entry}}
    head = {
        "m/comment-full": {},
        "m/annotation-full": {(model, "statement.field", "domain"): claim},
    }
    found = main.classify(base, {"m/comment-full": {}})
    assert [f.cls for f in found] == ["UNEXPLAINED"]
    found = main.classify({**base, "m/annotation-full": {}}, head)
    assert sorted(f.cls for f in found) == ["UNEXPLAINED", "transparent-omitted"]
    assert [f.run for f in found if f.cls == "UNEXPLAINED"] == ["m/annotation-full"]


@pytest.mark.parametrize(
    ("exit_code", "unexplained", "expected"),
    [(1, False, 0), (1, True, 1), (3, False, 2), (3, True, 2)],
)
def test_the_exit_status(
    remote_sweep: dict[str, ModuleType],
    capsys: pytest.CaptureFixture[str],
    exit_code: int,
    unexplained: bool,
    expected: int,
) -> None:
    main = remote_sweep["_cs_remote_main"]
    # The case expects exit 1: a run that ends so is said, and no failure.
    files = remote_sweep["_cs_diff"].RunFiles(exit_code, b"", b"", None)
    statuses = remote_sweep["_cs_diff"].run_statuses(
        {"base": {"a/b": files}}, {"a/b": 1}
    )
    finding = remote_sweep["_cs_project_rules"].Finding(
        "UNEXPLAINED" if unexplained else "claim-form", "a/b", "f", "d", "", ""
    )
    data = {
        "found": [finding],
        "inputs": 1,
        "runs": 1,
        "statuses": statuses,
        "skipped": ["`git-*`: no git"],
        "lost": [],
    }
    assert main._verdict(data) == expected  # pylint: disable=protected-access
    err = capsys.readouterr().err.splitlines()
    level = "ERROR" if exit_code == 3 else "INFO"
    assert err[0].startswith(f"{level}: run=a/b side=base exit={exit_code}")
    assert err[1] == "WARNING: left out: `git-*`: no git"


@pytest.mark.parametrize("flag", ["--project", "--network"])
def test_the_mode_goes_with_no_other(
    remote_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flag: str,
) -> None:
    assert remote_sweep["main"] is sys.modules["content_sweep_main"]
    argv = ["--remote", flag, "--base", str(REPO), "--head", str(REPO), "--same-tree"]
    code = remote_sweep["main"].main([*argv, "--out", str(tmp_path / "out")])
    assert code == 2
    assert "--remote goes with neither --project nor --network" in (
        capsys.readouterr().err
    )
    assert not (tmp_path / "out").exists()


# --- the driver ------------------------------------------------------------


@pytest.mark.loopback
def test_the_driver_points_the_tree_at_the_server_and_runs_its_command_line(
    remote_sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # pylint: disable=import-outside-toplevel
    from pitloom.core import run_settings
    from pitloom.extract.remote import (
        _http_fetch,
        huggingface_dataset,
        huggingface_fetch,
        pypi_url,
    )

    # pylint: enable=import-outside-toplevel
    driver = remote_sweep["_cs_remote_driver"]
    # Every name the driver sets is put back when the test ends.
    for module, name in (
        (_http_fetch, "ALLOWED_SCHEMES"),
        (pypi_url, "API_BASE"),
        (pypi_url, "FILE_HOSTS"),
        (run_settings, "SOCKET_TIMEOUT_SECONDS"),
    ):
        monkeypatch.setattr(module, name, getattr(module, name))
    monkeypatch.setattr(sys, "argv", list(sys.argv))
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")
    monkeypatch.chdir(tmp_path)
    with remote_sweep["_cs_remote_fake"].serving_corpus(tmp_path, False) as servers:
        monkeypatch.setenv(driver.BASE_ENV, servers.base)
        monkeypatch.setenv(driver.TIMEOUT_ENV, "7.5")
        code = driver.main(
            [
                str(REPO),
                "wheel",
                "https://pypi.org/project/demo-one/1.0.0/",
                "comment",
                "minimal",
                "1767225600",
            ]
        )
        assert pypi_url.API_BASE == servers.base + "/pypi/"
        assert pypi_url.FILE_HOSTS == frozenset({servers.base.split("//")[1]})
    assert code == 0
    assert _http_fetch.ALLOWED_SCHEMES == frozenset({"http", "https"})
    # This tree holds the limit in one place; the modules that held it in
    # an earlier tree get none.
    assert run_settings.SOCKET_TIMEOUT_SECONDS == 7.5
    assert not any(
        hasattr(m, _LIMIT)
        for m in (_http_fetch, huggingface_fetch, huggingface_dataset)
    )
    assert os.environ["SOURCE_DATE_EPOCH"] == "1767225600"
    assert (tmp_path / "config.toml").read_bytes() == (
        b'[tool.pitloom.provenance]\nformat = "comment"\ndetail = "minimal"\n'
    )
    document = json.loads((tmp_path / "sbom.json").read_bytes())
    names = {node.get("name") for node in document["@graph"]}
    assert "demo-one" in names
    assert "2026-01-01T00:00:00Z" in json.dumps(document)
    # Run as the sweep runs it, on an address the route refuses.
    monkeypatch.setattr(
        sys,
        "argv",
        ["driver", str(REPO), "wheel", "https://user:secret@pypi.org/project/demo-one/"]
        + ["annotation", "full", "1767225600"],
    )
    with pytest.raises(SystemExit) as ended:
        runpy.run_path(str(SCRIPT / "_cs_remote_driver.py"), run_name="__main__")
    assert ended.value.code == 1
    # With no time limit given the constants stay as they are; a module
    # of a tree that has no such constant gets none.
    driver.point_at("http://127.0.0.1:9", "")
    assert run_settings.SOCKET_TIMEOUT_SECONDS == 7.5
    # An earlier tree's place of the limit is set where a module holds it.
    monkeypatch.setattr(_http_fetch, "SOCKET_TIMEOUT_SECONDS", 7.5, raising=False)
    driver.point_at("http://127.0.0.1:9", "2")
    assert (run_settings.SOCKET_TIMEOUT_SECONDS, vars(_http_fetch)[_LIMIT]) == (
        2.0,
        2.0,
    )
    assert not hasattr(huggingface_dataset, _LIMIT)


# --- a real run ------------------------------------------------------------


@pytest.mark.loopback
def test_this_tree_against_itself_on_loopback_differs_in_nothing(
    tmp_path: Path,
) -> None:
    # The runs: two Hub answers through the driver, a PyPI address the
    # route refuses, and the real command line with a refused endpoint.
    only = ["hub-401/annotation-full", "hub-full/comment-minimal"]
    only += [
        "pypi-user-information/annotation-full",
        "hub-endpoint-refused/comment-full",
    ]
    out = tmp_path / "out"
    env = {k: v for k, v in os.environ.items() if not k.startswith("COV_CORE")}
    done = subprocess.run(  # nosec B603
        [sys.executable, str(SCRIPT), "--remote", "--same-tree", "--jobs", "4"]
        + ["--base", str(REPO), "--head", str(REPO), "--out", str(out)]
        + [arg for pattern in only for arg in ("--only", pattern)],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=600,
        check=False,
    )
    err = done.stderr.decode("utf-8", "replace")
    assert done.returncode == 0, err
    assert done.stdout == b""
    assert err.splitlines()[-1].startswith(
        "INFO: inputs=4 runs=4 differences=0 unexplained=0 lost=0"
    )
    # The Hub was asked on loopback: the model is there, the port is not.
    saved = out / "head" / "hub-full" / "comment-minimal"
    sbom = (saved / "sbom.json").read_bytes()
    assert b"sweep/full" in sbom
    assert b"Hugging Face Hub" in sbom
    said = (saved / "stderr.txt").read_bytes()
    assert b"http://127.0.0.1:<port>" in said
    refused = out / "base" / "pypi-user-information" / "annotation-full"
    assert b"holds user information" in (refused / "stderr.txt").read_bytes()
    assert not (refused / "sbom.json").exists()
    assert (
        b"HF_ENDPOINT not used"
        in (
            out / "base" / "hub-endpoint-refused" / "comment-full" / "stderr.txt"
        ).read_bytes()
    )
