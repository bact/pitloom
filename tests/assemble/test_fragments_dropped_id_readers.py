# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a merge reads as the id of an element another input holds under
another id, and what it leaves as text.

See also: test_fragments_unify_promoted_id.py (the references themselves;
its helpers are used here).
"""

from __future__ import annotations

import itertools
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_rewrite import (
    references_of,
    rewrite_references,
)
from tests.assemble.test_fragments_unify_promoted_id import (
    _A,
    _B,
    _C,
    _DOCS,
    _edge,
    _ends,
    _merged,
    _package,
)

pytestmark = pytest.mark.platform  # fragments on disk

_N = ("n", [_package("n#P", sha256=_A)])
_S = ("s", [_package("s#P", sha256=_A)])
_X = _package("o#X", sha256=_C)
_NAMED = f"{_DOCS}/n#P"
_KEPT = f"{_DOCS}/s#P"

_Fragment = tuple[str, list[dict[str, Any]]]


def _note(subject: str, name: str = "Note", said: str = "seen") -> dict[str, Any]:
    return {
        "type": "Annotation",
        "spdxId": f"{_DOCS}/o#{name}",
        "annotationType": "other",
        "subject": f"{_DOCS}/{subject}",
        "statement": said,
    }


def _notes(graph: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """What the annotations of the document ``o`` say, each with the subject."""
    own = [e for e in graph if e["type"] == "Annotation" and "/o#" in e["spdxId"]]
    return sorted((e["statement"], e["subject"]) for e in own)


@pytest.mark.parametrize("order", list(itertools.permutations("SNX")), ids="".join)
def test_text_equal_to_a_dropped_id_stays(
    order: tuple[str, ...], tmp_path: Path
) -> None:
    """A comment, an external identifier and the value of a hyperparameter
    name no element of the document; the id a licence expression gives for
    its ``LicenseRef-`` does."""
    model = {
        "type": "ai_AIPackage",
        "spdxId": f"{_DOCS}/x#M",
        "name": "m",
        "comment": _NAMED,
        "externalIdentifier": [
            {
                "type": "ExternalIdentifier",
                "externalIdentifierType": "other",
                "identifier": _NAMED,
            }
        ],
        "ai_hyperparameter": [{"type": "DictionaryEntry", "key": "k", "value": _NAMED}],
    }
    licence = {
        "type": "simplelicensing_LicenseExpression",
        "spdxId": f"{_DOCS}/x#L",
        "simplelicensing_licenseExpression": "LicenseRef-a",
        "simplelicensing_customIdToUri": [
            {"type": "DictionaryEntry", "key": "LicenseRef-a", "value": _NAMED}
        ],
    }
    inputs: dict[str, _Fragment] = {"S": _S, "N": _N, "X": ("x", [model, licence])}
    graph = _merged(tmp_path / "f", [inputs[name] for name in order])
    found = {e["type"]: e for e in graph}
    kept = found["software_Package"]["spdxId"]
    assert kept == (_KEPT if order.index("S") < order.index("N") else _NAMED)
    said = found["ai_AIPackage"]
    assert said["comment"] == _NAMED
    assert said["externalIdentifier"][0]["identifier"] == _NAMED
    assert said["ai_hyperparameter"][0]["value"] == _NAMED
    (entry,) = found["simplelicensing_LicenseExpression"][
        "simplelicensing_customIdToUri"
    ]
    assert entry["value"] == kept


def test_the_references_of_objects_that_hold_each_other_are_read_once() -> None:
    """An agent with no id, made by itself."""
    note, made, agent = spdx3.Annotation(), spdx3.CreationInfo(), spdx3.Person()
    note.subject = _KEPT
    note.creationInfo = agent.creationInfo = made
    made.createdBy = [agent, _NAMED]
    assert references_of(note) == {("subject", _KEPT), ("createdBy", _NAMED)}


def test_an_entry_given_by_its_iri_does_not_stop_the_next_one() -> None:
    entry = spdx3.DictionaryEntry(key="LicenseRef-a", value=_NAMED)
    licence = spdx3.simplelicensing_LicenseExpression()
    licence.simplelicensing_customIdToUri = ["urn:x", entry]
    rewrite_references([licence], {_NAMED: _KEPT})
    assert list(licence.simplelicensing_customIdToUri) == ["urn:x", entry]
    assert entry.value == _KEPT


@pytest.mark.parametrize("name", ["n#P", "s#P"])
@pytest.mark.parametrize("first", [True, False])
def test_an_annotation_restated_by_another_id_of_its_subject_is_one(
    first: bool, name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The overlay that names ``n#P`` comes before that id is dropped, or
    after; it is restated as it is, or by the id kept."""
    overlay = ("o", [_note("n#P")])
    restated = ("s", [_package("s#P", sha256=_A), _note("s#P")])
    again = overlay if name == "n#P" else restated
    rest = [overlay, again] if not first else [again]
    graph = _merged(tmp_path / "f", [*([overlay] if first else []), _S, _N, *rest])
    notes = [e for e in graph if e["type"] == "Annotation" and "o#" in e["spdxId"]]
    assert [(e["spdxId"], e["subject"]) for e in notes] == [(f"{_DOCS}/o#Note", _KEPT)]
    assert "differs" not in caplog.text


@pytest.mark.parametrize("order", ["OSNO", "SNMOO"])
def test_an_annotation_restated_unchanged_is_one(order: str, tmp_path: Path) -> None:
    """Also where ``n#P`` is the id of an element the document holds, as
    well as one that was folded away."""
    inputs = {
        "S": [_S] * 3,
        "N": [_N],
        "M": [("m", [_package("n#P", sha256=_B)])],
        "O": [("o", [_note("n#P")])],
    }
    graph = _merged(tmp_path / "f", [f for name in order for f in inputs[name]])
    assert _notes(graph) == [("seen", _NAMED if "M" in order else _KEPT)]


@pytest.mark.parametrize("own", [False, True])
def test_a_renumbered_annotation_of_a_dropped_id(own: bool, tmp_path: Path) -> None:
    """A later file of the same document gives the note another number. It
    is the same note; of a model of the document itself, whose notes may
    differ by run, only one of the same number is."""
    kind = {"type": "ai_AIPackage"} if own else {}
    model = _package("s#P", sha256=_A) | kind
    source = _package("n#P", sha256=_A) | kind
    later = [_note("n#P", said="more"), _note("n#P", "Note2")]
    rest = [("n", [source]), ("o", later)]
    first = [("o", [_note("n#P")]), *([] if own else [_S])]
    graph = _merged(tmp_path / "f", [*first, *rest], [model] if own else [])
    seen = [("more", _KEPT), ("seen", _KEPT)]
    assert _notes(graph) == (seen + seen[1:] if own else seen)
    again = [("o", [_note("n#P")]), *rest[:1], ("o", [_note("n#P")])]
    assert not own or _notes(_merged(tmp_path / "g", again, [model])) == seen[1:]


def test_a_relationship_restated_after_its_end_was_dropped_is_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The document still names ``n#P`` when the relationship comes again."""
    caplog.set_level(logging.INFO, logger="pitloom")
    restated = [_package("s#P", sha256=_A), _X, _edge("o#R", "s#P", "o#X")]
    overlay = ("o", [_edge("o#R", "n#P", "o#X"), _X])
    graph = _merged(tmp_path / "f", [overlay, _S, _N, ("s", restated)])
    assert _ends(graph) == (_A, _C)
    (edge,) = (e for e in graph if e["type"] == "Relationship")
    assert edge["spdxId"] == f"{_DOCS}/o#R"
    assert "relationship also stated" not in caplog.text
    assert "differs" not in caplog.text


@pytest.mark.parametrize(
    ("order", "end"),
    [("SNOM", _A), ("SNMO", _B), ("OSNM", _B), ("NMOS", _A)],
)
def test_which_of_two_elements_of_one_id_an_input_names(
    order: str, end: str, tmp_path: Path
) -> None:
    """``M`` holds other bytes as ``n#P``: the input ``O`` names the element
    the document has under that id when it is merged, else the one that takes
    the id later, else the one folded away."""
    inputs = {
        "S": [_S] * 3,
        "N": [_N],
        "M": [("m", [_package("n#P", sha256=_B)])],
        "O": [("o", [_edge("o#R", "n#P", "o#X"), _X])],
    }
    graph = _merged(tmp_path / "f", [f for name in order for f in inputs[name]])
    assert _ends(graph) == (end, _C)


def test_a_licence_renamed_in_a_merge_is_the_one_its_copy_becomes(
    tmp_path: Path,
) -> None:
    """``x#L`` is a package of the document: the fragment's licence of that
    id gets a new one, and its copy ``y#L`` is folded into it."""
    licences = [
        {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": f"{_DOCS}/{name}#L",
            "simplelicensing_licenseExpression": "MIT",
        }
        for name in "xy"
    ]
    graph = _merged(
        tmp_path / "f",
        [("s", [_package("x#L", sha256=_A)]), ("n", [*licences, _note("y#L")])],
    )
    types = {e["spdxId"]: e["type"] for e in graph if "spdxId" in e}
    (note,) = (e for e in graph if e.get("statement") == "seen")
    assert types[note["subject"]] == "simplelicensing_LicenseExpression"
