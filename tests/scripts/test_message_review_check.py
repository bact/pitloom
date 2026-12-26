# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message review (``scripts/message_review``): how lines and records are
read and what counts as a difference.

See also: ``test_message_review.py`` (the data, the inputs, a run).
"""

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

BASE = "https://example.org/x#"
LFS = (
    "WARNING: FILE=m.bin: Git LFS pointer, content not read; run 'git lfs pull' "
    "for the content [lfs-pointer]"
)
LOCK = (
    "WARNING: PACKAGE=six: lock and declared exact pin disagree; kept the declared "
    "'1.0', dropped the locked '2.0' [dependency-pin-conflict]"
)
SKIPPED = (
    "WARNING: FILE=uv.lock PACKAGE=six: source is 'git', not a registry version; "
    "skipped [lock-entry-unsupported]"
)
REFUSED = (
    "WARNING: FILE=requirements.txt LINE=1: a URL or path, not a pin; no pins read "
    "from it [lock-entry-unsupported]"
)
NO_PROJECT = "'.': no Python project (pyproject.toml, setup.cfg or setup.py)"
FAILED = f"ERROR: loom project: {NO_PROJECT} [project-not-found]"


def _sbom(*nodes: dict[str, Any]) -> str:
    root = [
        {"type": "SpdxDocument", "spdxId": BASE + "D", "rootElement": [BASE + "S"]},
        {"type": "software_Sbom", "spdxId": BASE + "S", "rootElement": [BASE + "P"]},
        {"type": "software_Package", "spdxId": BASE + "P", "name": "demo"},
    ]
    return json.dumps({"@graph": [*root, *nodes]})


def _note(**statement: Any) -> dict[str, Any]:
    text = json.dumps(statement)
    return {
        "type": "Annotation",
        "spdxId": BASE + "N",
        "subject": BASE + "P",
        "statement": text,
    }


def _conflict(kept: str = "1.0", **more: Any) -> dict[str, Any]:
    dropped = "2.0" if kept == "1.0" else "1.0"
    both = {"basis": "declared", "asserter": "originator"}
    rows = [
        {"value": kept, "status": "selected", "source": "a", **both},
        {"value": dropped, "status": "passed-over", "source": "b", **both},
    ]
    given = {"kind": "conflict", "field": "version", "candidate": rows}
    return _note(**given, rule={"version": "explicit-pin"}, **more)


def _outcome(reason: str, reason_class: str) -> dict[str, Any]:
    text = f"Source: m | Outcome: failed | Reason: {reason} | Reason-Class: "
    return _note(kind="fields", source_outcome=[text + reason_class])


def _keys(mr: SimpleNamespace, run: dict[str, Any], **wanted: Any) -> set[str]:
    """The keys of the differences of a run, those of the SBOM's graph left
    out: these small ones are not whole."""
    given: dict[str, Any] = {
        "stderr": "",
        "exit": 0,
        "sbom": _sbom(),
        "stdout": "",
        "raised": None,
    }
    given |= {"changed": [], "refused": [], "surface": "cli", **run}
    if given["surface"] == "cli" and not wanted.get("exit") and wanted.get("sbom", 1):
        given["stdout"] = "PITLOOM_SBOM_OUTPUT_PATH=sbom.json\n" + given["stdout"]
    scenario = mr.load.Scenario(
        id="a", problem="", docs=[], run="project demo", on=["cli"], **wanted
    )
    runs = [mr.run.Run(scenario="a", **given)]
    with (
        patch.object(mr.report, "spdx_problems", autospec=True, return_value={}),
        patch.object(mr.rules, "on_graph", autospec=True, return_value=[]),
        patch.object(mr.rules, "on_disk", autospec=True, return_value=[]),
    ):
        return {one.key for _, _, one in mr.report.judge([scenario], runs, []).new}


def _line(code: str, level: str = "WARNING", **more: Any) -> dict[str, Any]:
    return {"code": code, "level": level, **more}


PINNED: dict[str, Any] = {
    "field": "version",
    "rule": {"version": "explicit-pin"},
    "candidates": [
        ["1.0", "selected", "a", "declared", "originator"],
        ["2.0", "passed-over", "b", "declared", "originator"],
    ],
}
PIN_LINE = {"code": "dependency-pin-conflict", "level": "WARNING"}
READ = "INFO: FILE=LICENSE: licence file read as MIT"
FILE = {"type": "software_File", "spdxId": BASE + "F", "name": "x"}
MODEL = {"type": "ai_AIPackage", "spdxId": BASE + "M", "name": "m"}
UNREAD = (
    "INFO: FORMAT=flax FILE=m.msgpack: no reader for this format; listed by its "
    "file and hashes; no fact taken from its content [no-reader]"
)


@pytest.mark.parametrize(
    ("run", "wanted", "keys"),
    [
        ({}, {}, set()),
        ({"stderr": LFS}, {}, {"line-unexpected:WARNING:lfs-pointer"}),
        ({"stderr": LFS}, {"lines": [_line("lfs-pointer", optional=True)]}, set()),
        ({}, {"lines": [_line("lfs-pointer")]}, {"line-missing:WARNING:lfs-pointer"}),
        ({}, {"lines": [_line("lfs-pointer", on=["hook"])]}, set()),
        (
            {"stderr": f"{LFS}\n{LFS}"},
            {"lines": [_line("lfs-pointer")]},
            {"line-count:WARNING:lfs-pointer", "rule-repeated:lfs-pointer"},
        ),
        (
            {"stderr": LFS},
            {"lines": [_line("lfs-pointer", has=["m.bin", "other"])]},
            {"line-text:WARNING:lfs-pointer:other"},
        ),
        ({"stderr": "WARNING: no code"}, {}, {"rule-uncoded-line"}),
        ({"stderr": "INFO: licenseid: a"}, {}, {"relays-unexpected"}),
        ({"stderr": "INFO: licenseid: a"}, {"relays": ["licenseid: a"]}, set()),
        ({}, {"relays": ["licenseid: a"]}, {"relays:licenseid: a"}),
        ({"stderr": READ}, {}, {"says-unexpected"}),
        ({"stderr": READ}, {"says": [READ]}, set()),
        ({}, {"says": [READ]}, {f"says:{READ}"}),
        ({}, {"says": [{"text": READ, "on": ["hook"]}]}, set()),
        (
            {"stderr": f"{READ}\n{READ}"},
            {"says": [READ]},
            {f"says:{READ}", "rule-repeated:summary"},
        ),
        (
            {"stderr": LFS},
            {"never": ["m.bin", "n.bin"]},
            {"line-unexpected:WARNING:lfs-pointer", "text-present:m.bin"},
        ),
        ({"stdout": "m.bin"}, {"never": ["m.bin"]}, {"stdout", "text-present:m.bin"}),
        ({}, {"never": ["demo"]}, {"text-present:demo"}),
        ({"stdout": "A=1"}, {"stdout": ["A=1", "B=2"]}, {"stdout"}),
        ({"exit": 1, "sbom": None}, {"exit": 1}, {"rule-exit"}),
        (
            {"exit": 1, "stderr": FAILED},
            {"exit": 1, "lines": [_line("project-not-found", "ERROR")]},
            {"sbom", "rule-error-with-sbom"},
        ),
        (
            {"stderr": LOCK},
            {"lines": [_line("dependency-pin-conflict")]},
            {"rule-line-no-conflict:dependency-pin-conflict"},
        ),
        (
            {"stderr": LOCK, "sbom": _sbom(_conflict())},
            {"lines": [_line("dependency-pin-conflict")], "conflict": [PINNED]},
            set(),
        ),
        (
            {"stderr": LOCK, "sbom": _sbom(_conflict("2.0"))},
            {"lines": [_line("dependency-pin-conflict")], "conflict": [PINNED]},
            {"conflict:version:candidates", "rule-kept:dependency-pin-conflict"},
        ),
        *(
            (
                {"stderr": LOCK, "sbom": _sbom(_conflict(**held))},
                {"lines": [PIN_LINE], "conflict": [{**PINNED, **wanted}]},
                keys,
            )
            for held, wanted, keys in (
                ({}, {"rule": {"version": "tie-break"}}, {"conflict:version:rule"}),
                ({"no_conclusion": "differs"}, {}, {"conflict:version:no_conclusion"}),
                (
                    {},
                    {"of": "other"},
                    {"conflict-missing:version", "conflict-unexpected:version"},
                ),
            )
        ),
        (
            {"sbom": _sbom(_outcome("weights-undecoded", "unable"))},
            {},
            {"outcome-unexpected:weights-undecoded"},
        ),
        (
            {"stderr": UNREAD},
            {"lines": [_line("no-reader", "INFO")]},
            {"rule-line-no-outcome:no-reader"},
        ),
        (
            {"stderr": f"{SKIPPED}\n{REFUSED}"},
            {"lines": [_line("lock-entry-unsupported", times=2)]},
            {"rule-line-no-outcome:lock-entry-unsupported"},
        ),
        (
            {"stderr": REFUSED},
            {"lines": [_line("lock-entry-unsupported")]},
            set(),
        ),
        ({"sbom": _sbom(FILE)}, {"counts": {"packages": 1}}, {"count:files"}),
        ({"sbom": _sbom(FILE)}, {"counts": {"packages": 1, "files": 1}}, set()),
        ({"sbom": _sbom(MODEL)}, {"counts": {"packages": 1}}, {"count:models"}),
        ({}, {"counts": {}}, set()),
        ({}, {"counts": {"packages": 2}}, {"count:packages"}),
        (
            {"sbom": _sbom(_conflict())},
            {},
            {"conflict-unexpected:version", "rule-conflict-silent"},
        ),
        (
            {"sbom": _sbom(_outcome("tool-missing", "unable"))},
            {"outcome": [{"reason": "tool-missing", "class": "unable"}]},
            {"rule-outcome-silent:tool-missing"},
        ),
        (
            {"sbom": _sbom(_outcome("weights-undecoded", "limit"))},
            {"outcome": [{"reason": "weights-undecoded"}]},
            {"rule-reason-class:weights-undecoded"},
        ),
        (
            {},
            {"outcome": [{"reason": "tool-missing"}]},
            {"outcome-missing:tool-missing"},
        ),
        ({"changed": ["a.whl"]}, {}, {"changed:a.whl"}),
        ({"embedded": False}, {"embeds": True}, {"embedded"}),
        ({"refused": ["connect"]}, {}, {"rule-network"}),
        ({}, {"package": {"version": "1.0"}}, {"value:root:version"}),
        ({}, {"holds": ["demo", "other"]}, {"text-missing:other"}),
    ],
)
def test_differences(
    mr: SimpleNamespace, run: dict[str, Any], wanted: dict[str, Any], keys: set[str]
) -> None:
    """Each kind of difference, and the like run that has none."""
    assert _keys(mr, run, **wanted) == keys


def test_an_exception_is_one_error_line(mr: SimpleNamespace) -> None:
    """The exception of a library call is the ``ERROR:`` it stands for, and
    no second one where the build hook printed that line."""
    raised = {"class": "ValueError", "code": "project-not-found", "text": NO_PROJECT}
    (alone,) = mr.read.read_lines("", raised)
    assert (alone.level, alone.code, alone.kind) == (
        "ERROR",
        "project-not-found",
        "coded",
    )
    printed = f"ERROR: Pitloom build hook: {NO_PROJECT} [project-not-found]"
    assert len(mr.read.read_lines(printed, raised)) == 1
    (bare,) = mr.read.read_lines("", {**raised, "code": None})
    assert (bare.code, bare.kind) == ("", "uncoded")


def test_the_annotations_of_the_action(mr: SimpleNamespace) -> None:
    """The step's fenced log is what ``loom`` said; the workflow commands
    after it must say the same."""
    log = f"::stop-commands::t0k\n{LFS}\nPITLOOM_SBOM_OUTPUT_PATH=a.json\n::t0k::\n"
    shown = "::warning::" + LFS.removeprefix("WARNING: ")
    wanted = {"lines": [_line("lfs-pointer")]}
    run = {"surface": "action", "stderr": log + shown}
    assert mr.read.read_annotations(run["stderr"]) == [LFS]
    assert _keys(mr, run, **wanted) == set()
    assert _keys(mr, {**run, "stderr": log}, **wanted) == {"rule-annotations"}
    for outside in (f"stray\n{run['stderr']}", f"{run['stderr']}\nstray"):
        assert _keys(mr, {**run, "stderr": outside}, **wanted) == {"rule-outside-fence"}


@pytest.mark.parametrize("surface", ["cli", "hook"])
def test_the_sources_of_a_licence(mr: SimpleNamespace, surface: str) -> None:
    """Those that agree are named too; the build hook reads
    ``pyproject.toml`` through Hatchling."""
    source = "Hatchling build backend" if surface == "hook" else "pyproject.toml"
    claim = {"source": source, "asserter": "originator", "agrees": [{"source": "L"}]}
    own = {"asserter": "sbom-tool", "basis": "inferred"}
    note = _note(kind="fields", field={"license": [claim, own]})
    staged = (
        "INFO: Pitloom build hook: staged SBOM 'demo-0.1.spdx3.json' (0 fragment(s)); "
        "Hatchling will inject it into .dist-info/sboms/ in the wheel"
    )
    run = {"surface": surface, "sbom": _sbom(note)}
    run["stderr"] = staged if surface == "hook" else ""
    assert not _keys(mr, run, package={"licence_from": ["L", "pyproject.toml"]})
    assert _keys(mr, run, package={"licence_from": ["pyproject.toml"]}) == {
        "value:root:licence_from"
    }


def test_a_custom_licence_is_read_as_its_text(mr: SimpleNamespace) -> None:
    """An expression of a ``LicenseRef-`` stands for the text it maps to."""
    licence = {
        "type": "simplelicensing_LicenseExpression",
        "spdxId": BASE + "E",
        "simplelicensing_licenseExpression": "LicenseRef-1",
        "simplelicensing_customIdToUri": [{"key": "LicenseRef-1", "value": BASE + "T"}],
    }
    text = {"type": "x", "spdxId": BASE + "T", "simplelicensing_licenseText": "Mine"}
    edge = {
        "type": "Relationship",
        "spdxId": BASE + "R",
        "from": BASE + "P",
        "relationshipType": "hasDeclaredLicense",
        "to": [BASE + "E"],
    }
    facts = mr.read.facts_of(_sbom(licence, text, edge))
    assert facts.root == BASE + "P"
    assert facts.licences(facts.root, "hasDeclaredLicense") == ["Mine"]


@pytest.mark.parametrize("first", ["cli", "library"])
def test_surfaces_that_say_other_codes(mr: SimpleNamespace, first: str) -> None:
    """A code one surface alone says is a difference, whether the first
    surface says it or another, unless it is expected of that one only."""
    second = "library" if first == "cli" else "cli"
    said = {"cli": [], "library": [], first: mr.read.read_lines(LFS, None)}
    wanted: dict[str, Any] = {"id": "a", "problem": "", "docs": [], "run": "", "on": []}
    found = mr.rules.across_surfaces(mr.load.Scenario(**wanted), said)
    assert [one.key for one in found] == ["rule-surface:library:lfs-pointer"]
    assert f"{first} says" in found[0].text and f"{second} does not" in found[0].text
    wanted["lines"] = [_line("lfs-pointer", on=[first])]
    assert not mr.rules.across_surfaces(mr.load.Scenario(**wanted), said)
