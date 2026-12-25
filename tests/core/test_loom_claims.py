# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of a loom run's own entries (:mod:`pitloom._loom_claims`): who
called, and the hyperparameters given, on each surface of ``pitloom.loom``,
in the Annotation and on the comment line, and through a merge.

See also: :mod:`tests.core.test_loom_caller` and
:mod:`tests.core.test_loom_caller_labels` (finding the caller),
:mod:`tests.core.test_loom_content_entries` (a dataset's hash and size).
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom import loom
from pitloom._loom_claims import (
    LoomCaller,
    caller_claim,
    hyperparameter_claim,
    licence_caller_text,
)
from pitloom.assemble import generate_merged_sbom, generate_project_sbom
from pitloom.assemble.spdx3._fragments_flip import one_comment_form
from pitloom.assemble.spdx3._provenance_comment import CLAIM_COMMENT_PREFIX
from pitloom.core.claim import (
    ClaimText,
    claim_problems,
    claim_string,
    parse_claim_string,
)
from pitloom.core.provenance import unescape_provenance_comment_part

pytestmark = pytest.mark.platform

_THIS_FILE = Path(__file__).name


@pytest.fixture(name="here", autouse=True)
def here_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current directory, empty: this file lies outside it."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _caller(function: str, source: str = _THIS_FILE) -> dict[str, str]:
    return {
        "asserter": "sbom-tool",
        "basis": "measured",
        "kind": "caller",
        "location": function,
        "method": "derived",
        "source": source,
        "technique": "caller-frame",
        "tool": "pitloom.loom",
    }


def _given(key: str, function: str, source: str = _THIS_FILE) -> dict[str, str]:
    return {
        "asserter": "originator",
        "basis": "declared",
        "kind": "caller",
        "location": key,
        "note": f"function {function}",
        "source": source,
    }


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["@graph"]
    return graph


def _statements(graph: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    """The ``fields`` statements of the elements of type *kind*, in order."""
    ids = {e["spdxId"] for e in graph if e["type"] == kind}
    found = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and e["subject"] in ids
    ]
    return [s for s in found if s["kind"] == "fields"]


def _comment_claims(comment: str) -> dict[str, ClaimText]:
    """The claim strings of *comment*, which holds no line of the old form."""
    entries: dict[str, ClaimText] = {}
    for line in comment.split("\n"):
        assert line.startswith(CLAIM_COMMENT_PREFIX), line
        for part in line.removeprefix(CLAIM_COMMENT_PREFIX).split("; "):
            field, _, text = part.partition(": ")
            entries[field] = ClaimText(unescape_provenance_comment_part(text))
    return entries


def _context(out: Path) -> str:
    with loom.run(out):
        loom.set_model("m", hyperparameters={"lr": "0.1"})
        loom.add_dataset("d")
    return "_context"


def _run_methods(out: Path) -> str:
    with loom.run(out) as run:
        run.set_model("m", hyperparameters={"lr": "0.1"})
        run.add_dataset("d")
    return "_run_methods"


def _decorator(out: Path) -> str:
    @loom.run(out)
    def fit() -> None:
        loom.set_model("m", hyperparameters={"lr": "0.1"})
        loom.add_dataset("d")

    fit()
    return "fit"


def _thread(out: Path) -> str:
    def work() -> None:
        loom.set_model("m", hyperparameters={"lr": "0.1"})
        loom.add_dataset("d")

    with loom.run(out):
        thread = threading.Thread(target=work)
        thread.start()
        thread.join()
    return "work"


@pytest.mark.parametrize("surface", [_context, _run_methods, _decorator, _thread])
def test_each_surface_writes_claims_and_no_legacy_entry(
    here: Path, surface: Callable[[Path], str]
) -> None:
    function = surface(here / "f.json")
    graph = _graph(here / "f.json")
    (model,) = _statements(graph, "ai_AIPackage")
    (dataset,) = _statements(graph, "dataset_DatasetPackage")
    assert model["field"] == {
        "package": _caller(function),
        "hyperparameter.lr": _given("lr", function),
    }
    assert dataset["field"] == {"package": _caller(function)}
    assert "legacy" not in model and "legacy" not in dataset
    comments = [e["comment"] for e in graph if e["type"] == "ai_AIPackage"]
    assert _comment_claims(comments[0]) == {
        "package": f"Source: {_THIS_FILE} | Kind: caller | Location: {function} | "
        "Asserter: sbom-tool | Method: derived | Technique: caller-frame | "
        "Tool: pitloom.loom | Basis: measured",
        "hyperparameter.lr": f"Source: {_THIS_FILE} | Kind: caller | Location: lr | "
        f"Asserter: originator | Basis: declared | Note: function {function}",
    }


def test_hyperparameters_given_later_name_the_function_that_gave_them(
    here: Path,
) -> None:
    def after() -> None:
        loom.set_model_hyperparameters({"b": "2", "a": "1"})

    with loom.run(here / "f.json"):
        loom.set_model("m")
        after()
    _, later = _statements(_graph(here / "f.json"), "ai_AIPackage")
    assert later["field"] == {
        "hyperparameter.a": _given("a", "after"),
        "hyperparameter.b": _given("b", "after"),
    }


@pytest.mark.parametrize(
    ("filename", "source"),
    [
        ("<stdin>", "<stdin>"),
        (str(Path(tempfile.gettempdir(), "ipykernel_7", "12.py")), "12.py"),
        (str(Path("sub", "nb.py")), "sub/nb.py"),
    ],
    ids=["repl", "notebook-cell", "below-the-cwd"],
)
def test_code_with_no_script_file_is_named_and_never_by_a_machine_path(
    here: Path, filename: str, source: str
) -> None:
    """A REPL, a notebook cell and a script below the current directory;
    the first two give no script element."""
    code = (
        "with loom.run('f.json'):\n    loom.set_model('m', hyperparameters={'a': '1'})"
    )
    # pylint: disable-next=exec-used
    exec(compile(code, filename, "exec"), {"loom": loom})  # nosec B102
    graph = _graph(here / "f.json")
    (model,) = _statements(graph, "ai_AIPackage")
    assert model["field"] == {
        "package": _caller("<module>", source),
        "hyperparameter.a": _given("a", "<module>", source),
    }
    assert not [e for e in graph if e["type"] == "software_File"]


@pytest.mark.parametrize(
    "text",
    [
        "a|b",
        "s | Method: x; y: Source: z",
        "a\nb",
        "a\\u007cb",
        " a ",
        "",
        "\u202ea",
    ],
    ids=["pipe", "forged", "newline", "escape-text", "spaces", "empty", "bidi"],
)
def test_text_of_the_caller_is_read_back_and_forges_nothing(
    here: Path, text: str
) -> None:
    """A script's file name, a function's name and a key are user text: each
    claim breaks no rule and is read back whole, from its string, from the
    comment and from the statement."""
    shown = text.replace("\u202e", "\\u202e")  # a display control stays escaped
    caller, read = LoomCaller(text or "x", text), LoomCaller(shown or "x", shown)
    for claim, same in (
        (caller_claim(caller), caller_claim(read)),
        (hyperparameter_claim("k", caller), hyperparameter_claim("k", read)),
    ):
        assert not claim_problems(claim)
        parsed = parse_claim_string(claim_string(claim), field=claim.field)
        assert not parsed.problems and parsed.claim == same
    with loom.run(here / "f.json"):
        loom.set_model("m", hyperparameters={text: "1"})
    graph = _graph(here / "f.json")
    (model,) = _statements(graph, "ai_AIPackage")
    (key,) = [name for name in model["field"] if name != "package"]
    assert model["field"][key]["location"] == shown
    (comment,) = [e["comment"] for e in graph if e["type"] == "ai_AIPackage"]
    claims = _comment_claims(comment)
    assert len(claims) == 2
    assert not any(parse_claim_string(c, field="").problems for c in claims.values())


def test_no_caller_found_is_said_and_writes_no_entry(
    here: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No source to name: no entry (never the label ``unknown``), one
    ``WARNING:`` however many calls; the values are written."""
    with patch("pitloom._loom_caller.inspect.stack", side_effect=OSError("no")):
        with loom.run(here / "f.json"):
            loom.set_model("m", hyperparameters={"lr": "0.1"})
            loom.add_dataset("d")
    graph = _graph(here / "f.json")
    assert not [e for e in graph if e["type"] == "Annotation"]
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    assert "comment" not in model
    assert model["ai_hyperparameter"][0]["key"] == "lr"
    said = [
        r.getMessage()
        for r in caplog.records
        if "caller info" in r.getMessage() and r.levelno == logging.WARNING
    ]
    assert len(said) == 1 and "unknown" not in said[0]
    assert "caller info not determined: no | " in said[0]  # the real failure


_SCRIPT = (
    b"from pitloom import loom\nwith loom.run('f.json'):\n    loom.set_model('m')\n"
)


@pytest.mark.parametrize(
    "args",
    [["-m", "pkg.loom"], ["-c", "import importlib as i; i.import_module('pkg.loom')"]],
    ids=["module", "imported"],
)
def test_the_top_level_of_a_file_named_loom_has_no_caller(
    here: Path, args: list[str]
) -> None:
    """The file is taken for loom's own, and the interpreter's module runner
    or import system below it is no caller, nor the script."""
    (here / "pkg").mkdir()
    (here / "pkg" / "loom.py").write_bytes(_SCRIPT)
    done = subprocess.run(
        [sys.executable, *args], capture_output=True, check=True, timeout=120
    )
    assert done.stderr.count(b"[caller-info-unreadable]") == 1
    graph = _graph(here / "f.json")
    assert not [e for e in graph if e["type"] in ("Annotation", "software_File")]


def test_a_module_run_with_m_is_the_caller_and_the_script(here: Path) -> None:
    """The user's frame comes before the module runner's."""
    (here / "pkg").mkdir()
    (here / "pkg" / "train.py").write_bytes(_SCRIPT)
    subprocess.run([sys.executable, "-m", "pkg.train"], check=True, timeout=120)
    graph = _graph(here / "f.json")
    (model,) = _statements(graph, "ai_AIPackage")
    assert model["field"]["package"] == _caller("<module>", "pkg/train.py")
    (script,) = [e for e in graph if e["type"] == "software_File"]
    assert script["name"] == "pkg/train.py"


@pytest.mark.parametrize(
    "prelude",
    [
        "sys.modules['runpy'] = types.ModuleType('runpy')",
        "sys.modules['runpy'] = None",
        "sys.modules.pop('runpy', None)",
    ],
    ids=["no-file", "not-importable", "absent"],
)
def test_the_module_runner_is_looked_up_and_never_imported(
    here: Path, prelude: str
) -> None:
    """An embedded Python's frozen ``runpy`` has no ``__file__``, and a
    script may have a ``runpy.py`` of its own beside it, which an import
    would run on Python 3.10: neither costs the caller or the script."""
    code = f"import sys, types\n{prelude}\n".encode() + _SCRIPT
    (here / "train.py").write_bytes(code)
    subprocess.run([sys.executable, "train.py"], check=True, timeout=120)
    graph = _graph(here / "f.json")
    (model,) = _statements(graph, "ai_AIPackage")
    assert model["field"]["package"] == _caller("<module>", "train.py")
    assert [e["name"] for e in graph if e["type"] == "software_File"] == ["train.py"]


def test_a_credential_in_a_hyperparameter_key_is_still_found(
    here: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The check of an SBOM's credentials reads the values of a claim, not
    its field name: the key is one of them."""
    with loom.run(here / "f.json"):
        loom.set_model("m", hyperparameters={"https://u:hunter2pw@h.example/x": "1"})
    said = [r.getMessage() for r in caplog.records if "credential" in r.getMessage()]
    assert len(said) == 1 and "/comment/hyperparameter." in said[0]
    assert "hunter2pw" not in said[0]


_OLD = (
    "Metadata provenance: package: Source: train.py | Method: inspect_caller "
    "(tool: pitloom.loom, function: train)"
)


def _new(caller: LoomCaller) -> str:
    return f"{CLAIM_COMMENT_PREFIX}package: {claim_string(caller_claim(caller))}"


@pytest.mark.parametrize("old_first", [True, False], ids=["old-first", "new-first"])
@pytest.mark.parametrize(
    ("caller", "folded"),
    [
        (LoomCaller("train.py", "train"), True),
        (LoomCaller("train.py", "evaluate"), False),
        (LoomCaller("eval.py", "train"), False),
    ],
    ids=["same-caller", "other-function", "other-script"],
)
def test_an_older_fragments_caller_goes_only_for_the_same_caller(
    old_first: bool, caller: LoomCaller, folded: bool
) -> None:
    """One model two fragments declare, one of an earlier release: its
    caller's entry goes only when the claim names that script and function."""
    lines = [_OLD, _new(caller)] if old_first else [_new(caller), _OLD]
    kept = one_comment_form("\n".join(lines)).split("\n")
    assert kept == ([_new(caller)] if folded else lines)


@pytest.mark.parametrize("old_first", [True, False], ids=["old-first", "new-first"])
@pytest.mark.parametrize(
    ("old", "new", "folded"),
    [
        (LoomCaller("a,u.py", "fit"), LoomCaller("u.py", "fit"), False),
        (LoomCaller("a,u.py", "fit"), LoomCaller("a,u.py", "fit"), True),
        (LoomCaller("sdist PKG-INFO", "f"), LoomCaller("sdist PKG-INFO", "f"), True),
        (LoomCaller("sdist PKG-INFO", "f"), LoomCaller("PKG-INFO", "f"), False),
        (LoomCaller("t.py", "f, function: g"), LoomCaller("t.py", "g"), False),
        (LoomCaller("t.py", "f)"), LoomCaller("t.py", "f)"), True),
    ],
    ids=[
        "comma-part",
        "comma-same",
        "archive-label-same",
        "archive-label-other",
        "function-in-function",
        "bracket",
    ],
)
def test_a_callers_script_and_function_are_compared_whole(
    old: LoomCaller, new: LoomCaller, folded: bool, old_first: bool
) -> None:
    """The names are user text: no part of one, and no file an archive's
    label stands for, is the same caller."""
    line = f"Metadata provenance: package: {licence_caller_text(old)}"
    lines = [line, _new(new)] if old_first else [_new(new), line]
    kept = one_comment_form("\n".join(lines)).split("\n")
    assert kept == ([_new(new)] if folded else lines)


@pytest.mark.parametrize("old_first", [True, False], ids=["old-first", "new-first"])
def test_an_older_unknown_caller_is_no_caller_of_that_name(old_first: bool) -> None:
    """What an earlier release wrote with no caller found names no function."""
    old = (
        "Metadata provenance: package: Source: unknown | Method: "
        "inspect_caller (tool: pitloom.loom)"
    )
    lines = [old, _new(LoomCaller("unknown", ""))]
    lines = lines if old_first else lines[::-1]
    assert one_comment_form("\n".join(lines)).split("\n") == lines


@pytest.mark.parametrize(
    ("caller", "text"),
    [
        (
            LoomCaller("sub/train.py", "fit"),
            "Source: sub/train.py | Method: inspect_caller "
            "(tool: pitloom.loom, function: fit)",
        ),
        (None, ""),
    ],
    ids=["caller", "no-caller"],
)
def test_the_start_of_a_declared_licences_entry_is_the_older_text(
    caller: LoomCaller | None, text: str
) -> None:
    """Empty with no caller found: there is no source to name."""
    assert licence_caller_text(caller) == text


def test_hyperparameter_entries_are_in_key_order_and_each_key_has_its_own(
    here: Path,
) -> None:
    """Whatever the order of the caller's dict; keys apart by a space only
    are two."""
    comments = []
    for keys in (("b", "a ", "a"), ("a", "b", "a ")):
        with loom.run(here / "f.json"):
            loom.set_model("m", hyperparameters=dict.fromkeys(keys, "1"))
        graph = _graph(here / "f.json")
        (model,) = _statements(graph, "ai_AIPackage")
        found = {n: r["location"] for n, r in model["field"].items() if n != "package"}
        assert sorted(found.values()) == ["a", "a ", "b"]
        comments += [e["comment"] for e in graph if e["type"] == "ai_AIPackage"]
    assert comments[0] == comments[1]
    order = re.findall(r"Location: (\S+) \| Asserter: originator", comments[0])
    assert order == ["a", "a\\u0020", "b"]


def test_an_older_fragments_hyperparameter_stays_beside_the_claim() -> None:
    """Its key is named otherwise (``hyperparameters.``): nothing is lost."""
    claim = claim_string(hyperparameter_claim("lr", LoomCaller("train.py", "train")))
    old = _OLD.replace("package:", "hyperparameters.lr:") + " | Field: lr"
    comment = f"{old}\n{CLAIM_COMMENT_PREFIX}hyperparameter.lr: {claim}"
    assert one_comment_form(comment) == comment


_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
[project]
name = "demo"
version = "1.0"
[tool.pitloom.fragment]
files = ["fragments/f.json"]
"""


def test_the_claims_reach_the_project_sbom_and_a_merge_unchanged(here: Path) -> None:
    (here / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    (here / "demo").mkdir()
    (here / "demo" / "__init__.py").write_bytes(b"")
    _context(here / "fragments" / "f.json")
    fragment = _statements(_graph(here / "fragments" / "f.json"), "ai_AIPackage")
    project = json.loads(generate_project_sbom(here))["@graph"]
    merged = json.loads(generate_merged_sbom(here / "fragments"))["@graph"]
    assert fragment[0]["field"]["package"] == _caller("_context")
    for graph in (project, merged):
        assert _statements(graph, "ai_AIPackage") == fragment
        (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
        assert set(_comment_claims(model["comment"])) == set(fragment[0]["field"])
