# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message review (``scripts/message_review``) says so when something is
wrong: a finding takes in only the difference it names, an SBOM that was
changed is not "as expected", a secret is seen in any form, and a run that
could not be made is in the report.

See also: ``test_message_review_check.py`` (each kind of difference),
``test_message_review.py`` (the data and the loader).
"""

import base64
import copy
import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

LFS = (
    "WARNING: FILE=m.bin: Git LFS pointer, content not read; run 'git lfs pull' "
    "for the content [lfs-pointer]"
)
SECRET = "s3cr3t-demo"
Graph = list[dict[str, Any]]


def _scenario(mr: SimpleNamespace, **wanted: Any) -> Any:
    given = {"id": "a", "problem": "", "docs": [], "run": "project demo", "on": ["cli"]}
    return mr.load.Scenario(**{**given, **wanted})


def _run(mr: SimpleNamespace, **given: Any) -> Any:
    held = {"scenario": "a", "surface": "cli", "exit": 0, "stderr": "", "stdout": ""}
    held |= {"raised": None, "sbom": None, "changed": [], "refused": []}
    return mr.run.Run(**{**held, **given})


def _seen(key: str, text: str, **more: Any) -> dict[str, Any]:
    return {"id": "F1", "seen": [_pin(key, text, **more)]}


def _pin(key: str, text: str, **more: Any) -> dict[str, Any]:
    return {"scenario": "a", "on": ["cli"], "key": key, "text": text, **more}


# -- a finding takes in one difference -------------------------------------


@pytest.mark.parametrize(
    "change",
    [{"scenario": "b"}, {"on": ["library"]}, {"key": "line-unexpected:*"}]
    + [{"text": LFS.replace("m.bin", "n.bin")}],
    ids=["scenario", "surface", "key", "text"],
)
def test_a_finding_is_one_whole_difference(
    mr: SimpleNamespace, change: dict[str, Any]
) -> None:
    """One that differs in the scenario, the surface, the key or the text is
    new, and what the finding names is gone."""
    runs = [_run(mr, stderr=LFS)]
    scenarios = [_scenario(mr, sbom=False)]
    entry = _seen("line-unexpected:WARNING:lfs-pointer", LFS)
    judged = mr.report.judge(scenarios, runs, [entry])
    assert (judged.new, judged.gone) == ([], [])
    entry["seen"][0] |= change
    judged = mr.report.judge(scenarios, runs, [entry])
    assert [one.key for _, _, one in judged.new] == [
        "line-unexpected:WARNING:lfs-pointer"
    ]
    assert bool(judged.gone) == ("scenario" not in change and "on" not in change)


def test_each_difference_of_a_finding_can_be_gone(mr: SimpleNamespace) -> None:
    """A finding of two differences is not whole when one is left."""
    entry = _seen("line-unexpected:WARNING:lfs-pointer", LFS)
    entry["seen"].append(_pin("exit", "expected exit 0, was 1"))
    judged = mr.report.judge(
        [_scenario(mr, sbom=False)], [_run(mr, stderr=LFS)], [entry]
    )
    assert list(judged.known) == ["F1"]
    assert judged.gone == ["F1: a (cli) exit: expected exit 0, was 1"]


def test_all_is_gone_only_when_every_surface_ran(mr: SimpleNamespace) -> None:
    """What the surfaces do not say alike needs them all."""
    scenario = _scenario(mr, sbom=False, on=["cli", "library"])
    entry = _seen("rule-surface:library:lfs-pointer", "x", on=["all"])
    runs = [_run(mr), _run(mr, surface="library")]
    assert not mr.report.judge([scenario], runs[:1], [entry]).gone
    assert mr.report.judge([scenario], runs, [entry]).gone


CRASH = "Traceback (most recent call last)\n  File x\nKeyError: 'a'"


@pytest.mark.parametrize(
    ("given", "key"),
    [
        ({"stderr": CRASH, "exit": 1}, "crash:traceback"),
        ({"exit": -11}, "crash:exit"),
        ({"broken": "RuntimeError: no"}, "crash:setup"),
        (
            {"raised": {"class": "KeyError", "code": None, "text": "a"}, "exit": 1},
            "crash:exception",
        ),
        ({"stderr": f"INFO: password={SECRET}"}, "secret:stderr"),
        ({"stdout": SECRET}, "secret:stdout"),
        (
            {"raised": {"class": "E", "code": "x", "text": SECRET}, "exit": 1},
            "secret:raised",
        ),
    ],
)
def test_no_finding_takes_in_a_crash_or_a_secret(
    mr: SimpleNamespace, given: dict[str, Any], key: str
) -> None:
    """Even one whose differences are all named."""
    scenario = _scenario(mr, sbom=False, secret=SECRET)
    run = _run(mr, **given)
    found = mr.report.judge([scenario], [run], []).new
    entry = {"id": "F1", "seen": [_pin(one.key, one.text) for _, _, one in found]}
    left = {one.key for _, _, one in mr.report.judge([scenario], [run], [entry]).new}
    assert left == {key}


def test_a_line_no_finding_names_is_new(mr: SimpleNamespace) -> None:
    """A second uncoded line beside a known one."""
    known, other = "INFO: this one", "INFO: password=hunter2"
    entry = _seen("rule-uncoded-line", known)
    run = _run(mr, stderr=f"{known}\n{other}")
    judged = mr.report.judge([_scenario(mr, sbom=False)], [run], [entry])
    assert [one.text for _, _, one in judged.new] == [other]


# -- a secret in any form ---------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        SECRET,
        SECRET.upper(),
        SECRET[:7],
        SECRET[-6:],
        *(base64.b64encode(b"x" * n + SECRET.encode() + b"y").decode() for n in (0, 1)),
        base64.urlsafe_b64encode(b"ab" + SECRET.encode()).decode()[:14],
        SECRET.encode().hex(),
        "".join(f"%{one:02X}" for one in SECRET.encode()),
    ],
    ids="whole upper start end b64 b64-1 b64-cut hex percent".split(),
)
def test_a_copy_of_the_secret_is_seen(mr: SimpleNamespace, text: str) -> None:
    """Encoded, in another case or cut."""
    assert mr.secret.copies_in(SECRET, f"INFO: before {text} after")
    assert not mr.secret.copies_in(SECRET, "INFO: before *** after s3cr demo")


def test_a_secret_is_only_where_it_is_allowed(mr: SimpleNamespace) -> None:
    """The place is named by the element's type and property; a place that
    is named and does not hold it is a difference too."""
    page = "software_Package.software_homePage"

    def found(allowed: list[str], **held: str) -> set[str]:
        element = {"type": "software_Package", "spdxId": "#P", **held}
        run = _run(mr, sbom=json.dumps({"@graph": [element]}))
        scenario = _scenario(mr, secret=SECRET, secret_in=allowed)
        # pylint: disable-next=protected-access
        return {one.key for one in mr.rules._secret(scenario, run)}

    url = f"https://user:{SECRET}@example.org"
    assert found([page], software_homePage=url) == set()
    assert found([], software_homePage=url) == {f"secret:sbom:{page}"}
    assert found([page]) == {"rule-secret-in"}
    assert found([page], software_homePage=url, comment=url) == {
        "secret:sbom:software_Package.comment"
    }


# -- an SBOM that was changed -----------------------------------------------


def _record(graph: Graph, kind: str, change: Callable[[dict[str, Any]], None]) -> None:
    for one in graph:
        if one["type"] == "Annotation":
            said = json.loads(one["statement"])
            if said["kind"] == kind:
                change(said)
                one["statement"] = json.dumps(said, sort_keys=True)


def _without(graph: Graph, kind: str) -> None:
    graph.remove(next(one for one in graph if one["type"] == kind))


def _swap_sources(said: dict[str, Any]) -> None:
    one, two = said["candidate"]
    one["source"], two["source"] = two["source"], one["source"]


def _measured(said: dict[str, Any]) -> None:
    said["field"]["license"][0]["basis"] = "measured"


def _measured_everywhere(graph: Graph) -> None:
    """In the record and in the comment alike."""
    _record(graph, "fields", _measured)
    for one in graph:
        if one["type"] == "software_Package":
            one["comment"] = one["comment"].replace("declared", "measured", 1)


def _file_and_edge(graph: Graph) -> None:
    file = next(one for one in graph if one.get("software_fileKind") == "file")
    graph.remove(file)
    graph[:] = [one for one in graph if one.get("to") != [file["spdxId"]]]


def _nowhere(graph: Graph) -> None:
    for one in graph:
        if one["type"] == "Annotation" and '"conflict"' in one["statement"]:
            one["subject"] += "0"


def _another_property(graph: Graph) -> None:
    next(one for one in graph if one["type"] == "software_Package")["extra"] = "x"


def _another_digest(graph: Graph) -> None:
    file = next(one for one in graph if one.get("software_fileKind") == "file")
    file["verifiedUsing"][0]["hashValue"] = "0" * 64


_CHANGES: dict[str, tuple[Callable[[Graph], None], str]] = {
    "sources": (
        lambda graph: _record(graph, "conflict", _swap_sources),
        "conflict:license:candidates",
    ),
    "subject": (_nowhere, "rule-subject"),
    "source": (
        lambda graph: _record(graph, "conflict", _swap_sources),
        "rule-kept-claim",
    ),
    "basis": (lambda graph: _record(graph, "fields", _measured), "rule-mirror"),
    "basis-twice": (_measured_everywhere, "rule-claim"),
    "digest": (_another_digest, "rule-hash"),
    "file": (_file_and_edge, "count:files"),
    "file-alone": (lambda graph: _without(graph, "software_File"), "rule-unresolved"),
    "relationship": (lambda graph: _without(graph, "Relationship"), "rule-alone"),
    "schema": (
        lambda graph: _record(graph, "fields", lambda said: said.update(extra=1)),
        "rule-schema",
    ),
    "property": (_another_property, "rule-spdx"),
}


@pytest.fixture(name="known_run", scope="module")
def _known_run() -> dict[str, Any]:
    """One run, made once by the first test that asks for it."""
    return {}


def _conflict_run(mr: SimpleNamespace, tmp_path: Path, held: dict[str, Any]) -> Any:
    """A run of a scenario with a licence conflict, and the scenario."""
    (scenario,) = [one for one in mr.load.load() if one.id == "licence-text-differs"]
    if not held:
        (run,) = mr.run.run_all([scenario], tmp_path / "work", 1, ("cli",))
        assert not run.broken
        held.update(vars(run))
    return scenario, mr.run.Run(**held)


@pytest.mark.parametrize("name", _CHANGES)
def test_a_changed_sbom_is_not_as_expected(
    mr: SimpleNamespace, tmp_path: Path, known_run: dict[str, Any], name: str
) -> None:
    """Each change of one thing is a difference, and the SBOM as Pitloom
    wrote it has none."""
    scenario, run = _conflict_run(mr, tmp_path, known_run)
    assert mr.report.judge([scenario], [run], []).new == []
    change, key = _CHANGES[name]
    document = json.loads(run.sbom)
    before = copy.deepcopy(document)
    change(document["@graph"])
    assert document != before
    run.sbom = json.dumps(document)
    new = mr.report.judge([scenario], [run], []).new
    assert key in {one.key for _, _, one in new}


CLAIM = {
    "source": "METADATA",
    "kind": "core-metadata",
    "asserter": "originator",
    "basis": "declared",
}
SAID = " | ".join(f"{key.title()}: {value}" for key, value in CLAIM.items())


@pytest.mark.parametrize(
    ("comment", "record", "said"),
    [
        (SAID, CLAIM, []),
        (SAID, None, ["in the comment alone"]),
        ("", CLAIM, ["in the record alone"]),
        (SAID, {**CLAIM, "source": "b"}, ["in the record alone", "in the comment"]),
    ],
    ids=["same", "comment", "record", "both"],
)
def test_a_claim_is_in_the_comment_and_the_record(
    mr: SimpleNamespace, comment: str, record: dict[str, Any] | None, said: list[str]
) -> None:
    """One in either alone is a difference."""
    text = f"Metadata provenance/1: version: {comment}" if comment else ""
    facts = mr.read.Facts(elements={"P": {"type": "x", "spdxId": "P", "comment": text}})
    facts.claims = {"P": [("version", record)]} if record else {}
    # pylint: disable-next=protected-access
    found = [one.text for one in mr.graph._mirrored(facts)]
    assert len(found) == len(said)
    assert all(one.startswith(start) for one, start in zip(found, said, strict=True))


@pytest.mark.parametrize("changed", [{}, {"source": "b"}, {"name": "other"}])
def test_a_dataset_claim_is_the_name_of_that_dataset(
    mr: SimpleNamespace, changed: dict[str, str]
) -> None:
    """A model's ``dataset.<name>`` claim is the ``name`` in the comment of
    the dataset of that name."""
    text = f"Metadata provenance/1: name: {SAID}"
    name = changed.get("name", "d")
    dataset = {"type": "dataset_DatasetPackage", "name": name, "comment": text}
    facts = mr.read.Facts(elements={"M": {"type": "ai_AIPackage"}, "D": dataset})
    claim = {**CLAIM, "source": changed.get("source", CLAIM["source"])}
    facts.claims = {"M": [("dataset.d", claim)], "D": [("name", CLAIM)]}
    # pylint: disable-next=protected-access
    found = [one.text for one in mr.graph._mirrored(facts)]
    assert [one.startswith("not of the dataset") for one in found] == [True] * len(
        changed
    )


@pytest.mark.parametrize(("field", "new"), [("byte_size", 0), ("version", 1)])
def test_a_pair_can_be_of_one_field(mr: SimpleNamespace, field: str, new: int) -> None:
    """A pair of three texts holds for the field it names only."""
    claim = {"kind": "artifact-content", "asserter": "sbom-tool"}
    facts = mr.read.Facts(elements={"D": {"type": "x"}})
    facts.claims = {"D": [(field, {**claim, "basis": "not-measured"})]}
    # pylint: disable-next=protected-access
    found = list(mr.graph._pairs(facts, mr.rules.PAIRS["claims"]))
    assert len(found) == new


def test_a_record_alone_does_not_reach_a_package(mr: SimpleNamespace) -> None:
    """A package that only its provenance names has lost its relationship."""
    package = {"type": "software_Package", "spdxId": "d#P", "name": "p"}
    note = {"type": "Annotation", "spdxId": "d#N", "subject": "d#P"}
    edge = {"type": "Relationship", "spdxId": "d#R", "from": "d#P", "to": ["d#P"]}
    # pylint: disable=protected-access
    facts = mr.read.Facts(elements={"d#P": package, "d#N": note}, document="d")
    assert [one.key for one in mr.graph._reached(facts, False)] == ["rule-alone"]
    assert not [*mr.graph._reached(facts, True)]
    facts.elements["d#R"] = edge
    assert not [*mr.graph._reached(facts, False)]
    edge["to"] = []
    assert [one.key for one in mr.graph._reached(facts, False)] == ["rule-unresolved"]


# -- a run that could not be made -------------------------------------------


def test_a_run_that_breaks_does_not_end_the_review(
    mr: SimpleNamespace, tmp_path: Path
) -> None:
    """Its setup fails; the next scenario is run and both are reported."""
    fragment = {"demo/a.spdx3.json": {"name": "x"}}
    broken = _scenario(
        mr, input={"files": {"demo/x.txt": "x"}, "root_fragment": fragment}
    )
    good = _scenario(
        mr, id="b", run="model none.gguf", exit=1, input={"files": {"y": "y"}}
    )
    runs = mr.run.run_all([broken, good], tmp_path / "work", 1, ("cli",))
    judged = mr.report.judge([broken, good], runs, [])
    keys = {(scenario, one.key) for scenario, _, one in judged.new}
    assert {key for scenario, key in keys if scenario == "a"} == {"crash:setup"}
    assert "no SBOM of the project" in runs[0].broken
    assert ("b", "line-unexpected:ERROR:input-not-found") in keys
    mr.report.write(tmp_path, [broken, good], runs, judged, [])
    assert "crash:setup" in (tmp_path / "report.md").read_text(encoding="utf-8")


_CORE = "https://spdx.org/rdf/3.0.1/terms/Core/"


@pytest.mark.parametrize(
    ("key", "text", "outside"),
    [
        ("rule-subject", "a record is about x", True),
        ("rule-kept-claim", "no such claim: x", True),
        ("rule-unresolved", "hasDeclaredLicense from x", True),
        ("rule-unresolved", "Relationship names x", False),
        ("rule-spdx", f"sh:class <{_CORE}Element> ;", True),
        ("rule-spdx", f"sh:class <{_CORE}Tool> ;", False),
        ("rule-alone", "x", False),
    ],
)  # fmt: skip
def test_what_a_fragment_may_leave_to_its_base(
    mr: SimpleNamespace, key: str, text: str, outside: bool
) -> None:
    assert mr.graph.names_outside(mr.check.Difference(key, text)) is outside


def test_a_script_finds_what_before_wrote(mr: SimpleNamespace, tmp_path: Path) -> None:
    """``before`` runs first, in the same folder; one that fails breaks the
    run."""
    files = {
        "a.py": "open('made', 'w').close()\n",
        "b.py": "open('made').close()\n",
        "c.py": "raise SystemExit(3)\n",
    }
    made = [
        _scenario(
            mr,
            id=name,
            run="script b.py",
            on=["library"],
            before=[f"script {name}.py"],
            input={"files": files},
        )
        for name in ("a", "c")
    ]
    good, broken = mr.run.run_all(made, tmp_path / "work", 1, ("library",))
    assert (good.exit, good.broken, good.raised) == (0, "", None)
    assert "before: script c.py" in broken.broken
