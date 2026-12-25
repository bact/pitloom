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


def _conflict(kept: str = "1.0") -> dict[str, Any]:
    dropped = "2.0" if kept == "1.0" else "1.0"
    return _note(
        kind="conflict",
        field="version",
        candidate=[
            {"value": kept, "status": "selected"},
            {"value": dropped, "status": "passed-over"},
        ],
    )


def _outcome(reason: str, reason_class: str) -> dict[str, Any]:
    text = f"Source: m | Outcome: failed | Reason: {reason} | Reason-Class: "
    return _note(kind="fields", source_outcome=[text + reason_class])


def _keys(mr: SimpleNamespace, run: dict[str, Any], **wanted: Any) -> set[str]:
    """The keys of the differences of a run."""
    given = {"stderr": "", "exit": 0, "sbom": _sbom(), "stdout": "", "raised": None}
    given |= {"changed": [], "refused": [], "surface": "cli", **run}
    scenario = mr.load.Scenario(
        id="a", problem="", docs=[], run="project demo", on=["cli"], **wanted
    )
    runs = [mr.run.Run(scenario="a", **given)]
    return {one.key for _, _, one in mr.report.judge([scenario], runs, []).new}


def _line(code: str, level: str = "WARNING", **more: Any) -> dict[str, Any]:
    return {"code": code, "level": level, **more}


PINNED = {"field": "version", "selected": ["1.0"], "passed-over": ["2.0"]}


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
        ({"stderr": "INFO: licenseid: a"}, {}, {"rule-relay-line"}),
        ({"stderr": "INFO: licenseid: a"}, {"relays": True}, set()),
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
            {
                "conflict:version:selected",
                "conflict:version:passed-over",
                "rule-kept:dependency-pin-conflict",
            },
        ),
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
        ({"stdout": "s3cr3t"}, {"secret": "s3cr3t"}, {"rule-secret-line"}),
        (
            {"sbom": _sbom({"type": "File", "spdxId": BASE + "F", "name": "s3cr3t"})},
            {"secret": "s3cr3t", "secret_in_sbom": False},
            {"rule-secret-sbom"},
        ),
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


def test_known_new_and_gone(mr: SimpleNamespace) -> None:
    """A finding takes its differences out of the new ones, and is gone once
    its scenario runs without them."""
    scenario = mr.load.Scenario(id="a", problem="", docs=[], run="project x", on=[])
    run = mr.run.Run("a", "cli", 0, LFS, "", None, _sbom(), [], [])
    entry = {"id": "F1", "seen": [{"scenario": "a", "key": "line-unexpected:*"}]}
    judged = mr.report.judge([scenario], [run], [entry])
    assert not judged.new and list(judged.known) == ["F1"] and not judged.gone
    run.stderr = ""
    assert mr.report.judge([scenario], [run], [entry]).gone == ["F1"]
    entry["seen"] = [{"scenario": "other", "key": "*"}]
    assert not mr.report.judge([scenario], [run], [entry]).gone


def test_surfaces_that_say_other_codes(mr: SimpleNamespace) -> None:
    """A code one surface alone says is a difference, unless it is expected
    of that surface only."""
    said = {"cli": mr.read.read_lines(LFS, None), "library": []}
    wanted: dict[str, Any] = {"id": "a", "problem": "", "docs": [], "run": "", "on": []}
    keys = [
        one.key for one in mr.rules.across_surfaces(mr.load.Scenario(**wanted), said)
    ]
    assert keys == ["rule-surface:library:lfs-pointer"]
    wanted["lines"] = [_line("lfs-pointer", on=["cli"])]
    assert not mr.rules.across_surfaces(mr.load.Scenario(**wanted), said)
