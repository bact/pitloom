# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict records are settled once the merge has folded and dropped all
it will: from the element as it then is, one for each field.

See also: ``test_fragments_conflicts_again.py`` (merging again).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_candidates import Candidates
from pitloom.assemble.spdx3._fragments_conflicts import MergeConflicts
from pitloom.assemble.spdx3._fragments_stated import field_of
from pitloom.assemble.spdx3.fragments import FragmentMergeError
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core import claim as cm
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._candidates import candidate
from tests._merge_conflicts import (
    ELEMENT,
    Merged,
    annotation,
    claim_line,
    claims_statement,
    document,
    element,
    merge,
    shown,
)

pytestmark = pytest.mark.platform  # paths and files

_SELECTED, _PASSED = cm.SELECTED, cm.PASSED_OVER
_KEY = (ELEMENT, "version")
_CLAIM = "Source: a.toml | Kind: manifest | Asserter: originator | Basis: declared"
_FILE = {"type": "software_File", "spdxId": f"{ELEMENT}-F", "name": "f"}


def _version(value: str, comment: str | None = None) -> list[dict[str, Any]]:
    fields = {"comment": comment} if comment else {}
    return [element(software_packageVersion=value, **fields)]


def _related(ident: str, kind: str, to: str, **fields: Any) -> dict[str, Any]:
    return {
        "type": "Relationship",
        "spdxId": f"{ELEMENT}-{ident}",
        "relationshipType": kind,
        "from": ELEMENT,
        "to": [f"{ELEMENT}-{to}"],
        **fields,
    }


def _licensed(licence: str, number: int, **fields: Any) -> list[dict[str, Any]]:
    """The element with *licence* concluded."""
    held = {
        "type": "simplelicensing_LicenseExpression",
        "spdxId": f"{ELEMENT}-L{number}",
        "simplelicensing_licenseExpression": licence,
    }
    kind = "hasConcludedLicense"
    return [element(), held, _related(f"C{number}", kind, f"L{number}", **fields)]


_CONCLUDED = claims_statement(
    license={
        "asserter": "sbom-tool",
        "basis": "derived",
        "kind": "package-file",
        "method": "synthesized",
        "source": "LICENSE",
        "value": "MIT",
    }
)


@pytest.mark.parametrize("which", ["relationship", "annotation"])
def test_an_element_the_merge_drops_has_no_record(tmp_path: Path, which: str) -> None:
    """Pitloom's conclusion goes for a fragment's: a record about what went
    would name an id the document has not, which fails the merge."""
    note = annotation(_CONCLUDED)
    mine = [*_licensed("MIT", 1, completeness="complete"), note]
    if which == "relationship":
        same = [*_licensed("MIT", 1, completeness="incomplete"), note]
    else:
        same = [*mine[:-1], {**note, "annotationType": "review"}]
    fragments = [("a.json", same)]
    subject = f"{ELEMENT}-C1" if which == "relationship" else note["spdxId"]
    assert [i for i, _ in merge(tmp_path, document("m", mine), fragments).records] == [
        subject
    ]
    fragments.append(("b.json", _licensed("Apache-2.0", 2, completeness="complete")))
    merged = merge(tmp_path, document("m", mine), fragments)
    assert subject not in merged.elements and not merged.records


def test_two_relationships_that_fold_have_one_record(tmp_path: Path) -> None:
    """Each file states one relationship twice, under another name: both
    differences are of the one kept."""

    def stated(first: str, second: str) -> list[dict[str, Any]]:
        names = {"R1": first, "R2": second}
        edges = [_related(i, "contains", "F", name=n) for i, n in names.items()]
        return [element(), _FILE, *edges]

    fragments = [("a.json", stated("x", "x")), ("b.json", stated("y", "z"))]
    merged = merge(tmp_path, document("m"), fragments)
    ((key, record),) = merged.records.items()
    assert key == (f"{ELEMENT}-R1", "name")
    assert [(c.claim.value, c.status) for c in record.candidates] == [
        ("x", _SELECTED),
        ("y", _PASSED),
        ("z", _PASSED),
    ]


def _model(text: str) -> list[dict[str, Any]]:
    return [element("ai_AIPackage", description=text)]


@pytest.mark.parametrize("turned", [False, True])
def test_a_held_record_follows_the_value_replaced(tmp_path: Path, turned: bool) -> None:
    """A fragment's description replaces the generated one, which is no
    difference: the record an earlier merge made selects it all the same."""
    made = {
        "asserter": "sbom-tool",
        "basis": cm.INFERRED,
        "kind": cm.KIND_ARTIFACT_CONTENT,
        "method": cm.SYNTHESIZED,
        "source": "m",
        "technique": "label-summary",
    }
    earlier = merge(
        tmp_path / "1",
        document("x"),
        [("a.json", _model("made")), ("k.json", _model("k"))],
    )
    held = [*_model("made"), annotation(claims_statement(description=made))]
    fragments: list[tuple[str, Any]] = [("m.json", earlier), ("b.json", _model("new"))]
    merged = merge(
        tmp_path / "2", document("m", held), fragments[::-1] if turned else fragments
    )
    record = merged.records[ELEMENT, "description"]
    assert merged.elements[ELEMENT]["description"] == "new"
    assert shown(record)[1] == [
        ("new", _SELECTED, "b.json", "b.json", None),
        ("k", _PASSED, "k.json", "k.json", None),
        ("made", _PASSED, "a.json", "a.json", None),
    ]


def test_a_held_record_of_a_field_this_version_does_not_know_stays(
    tmp_path: Path,
) -> None:
    """No value to compare it with: what it selects stands."""
    first = merge(
        tmp_path / "1",
        document("x"),
        [("a.json", _version("1")), ("b.json", _version("2"))],
    )
    text = first.text.replace('version\\"', 'later_field\\"')
    assert text != first.text
    fragments: list[tuple[str, Any]] = [
        ("c.json", _version("1")),
        ("m.json", first._replace(text=text)),
    ]
    merged = merge(tmp_path / "2", document("y"), fragments)
    assert merged.ids == first.ids
    record = merged.records[ELEMENT, "later_field"]
    assert [c.status for c in record.candidates] == [_SELECTED, _PASSED]


def test_the_document_s_own_value_stays_its_own(tmp_path: Path) -> None:
    """An earlier SBOM of the project states the same value with no claim:
    the project's candidate has its claim and names no fragment."""
    earlier = merge(
        tmp_path / "1", document("p", _version("1")), [("f.json", _version("2"))]
    )
    base = document("q", _version("1", claim_line("version", _CLAIM)))
    fragments: list[tuple[str, Any]] = [("p.json", earlier), ("g.json", _version("3"))]
    merged = merge(tmp_path / "2", base, fragments)
    assert shown(merged.records[_KEY])[1] == [
        ("1", _SELECTED, None, "a.toml", "originator"),
        ("2", _PASSED, "f.json", "f.json", None),
        ("3", _PASSED, "g.json", "g.json", None),
    ]


def test_the_document_goes_before_a_file_with_the_same_claim(tmp_path: Path) -> None:
    claimed = _version("1", claim_line("version", _CLAIM))
    earlier = merge(tmp_path / "1", document("p", claimed), [("f.json", _version("2"))])
    fragments: list[tuple[str, Any]] = [("p.json", earlier), ("g.json", _version("3"))]
    merged = merge(tmp_path / "2", document("q", claimed), fragments)
    own = shown(merged.records[_KEY])[1][0]
    assert own == ("1", _SELECTED, None, "a.toml", "originator")


def test_two_records_of_an_element_one_file_states_are_joined(tmp_path: Path) -> None:
    """Nothing folds into the element: the merge still leaves one record."""
    (left,) = _pair(tmp_path, "l", "1", "2").statements
    (right,) = _pair(tmp_path, "r", "1", "3").statements
    notes = [annotation(left, "N1"), annotation(right, "N2")]
    merged = merge(tmp_path, document("m"), [("n.json", [*_version("1"), *notes])])
    values = [c.claim.value for c in merged.records[_KEY].candidates]
    assert values == ["1", "2", "3"] and len(merged.statements) == 1


def test_a_value_an_sbom_escaped_is_the_one_it_was_made_from(tmp_path: Path) -> None:
    """The SBOM states a control character as an escape."""
    texts = [[element(software_copyrightText=t)] for t in ("a\u202eb", "c")]
    files = [("a.json", texts[0]), ("b.json", texts[1])]
    first = merge(tmp_path / "1", document("f"), files)
    fragments: list[tuple[str, Any]] = [("m.json", first), *files]
    merged = merge(tmp_path / "2", document("s"), fragments)
    assert merged.ids == first.ids and merged.records == first.records


def test_a_file_s_label_is_one_whatever_form_its_name_has(tmp_path: Path) -> None:
    """macOS gives a name decomposed."""
    fragments = [("cafe\u0301.json", _version("2"))]
    merged = merge(tmp_path, document("m", _version("1")), fragments)
    assert shown(merged.records[_KEY])[1][1][3] == "caf\u00e9.json"


@pytest.mark.parametrize("masked_first", [True, False])
def test_a_candidate_is_known_by_its_mask(masked_first: bool) -> None:
    raw, masked = "https://bob:hunter2secret@h.example/a", "https://***:***@h.example/a"
    candidates = Candidates("version", {})
    for text in (masked, raw) if masked_first else (raw, masked):
        candidates.add(candidate("version", _PASSED, value=text))
    assert len(candidates.found) == 1
    # The element's own spelling is the one the record then states.
    assert candidates.standing(raw, None, None) == 0
    assert candidates.found[0].claim.value == raw


@pytest.mark.parametrize(
    ("pyname", "key", "name"),
    [
        ("from_", None, "from"),
        ("import_", None, "import"),
        ("software_packageVersion", None, "version"),
        ("ai_metricDecisionThreshold", None, "metric_decision_threshold"),
        ("ai_metric", "f1.x", "metric.f1.x"),
        ("software_downloadLocation", None, "download_url"),
        ("software_homePage", None, "home_page_url"),
        ("software_packageUrl", None, "package_url"),
    ],
)
def test_the_field_of_a_property(pyname: str, key: str | None, name: str) -> None:
    assert field_of(pyname, key) == name


def test_of_one_value_the_file_that_claims_it_is_the_candidate(tmp_path: Path) -> None:
    fragments = [
        ("a.json", _version("1")),
        ("b.json", _version("2")),
        ("c.json", _version("2", claim_line("version", _CLAIM))),
        ("d.json", _version("2", claim_line("version", _CLAIM.replace("a.toml", "d")))),
    ]
    record = merge(tmp_path, document("m"), fragments).records[_KEY]
    assert shown(record)[1][1] == ("2", _PASSED, "c.json", "a.toml", "originator")


def _pair(tmp: Path, name: str, *values: str) -> Merged:
    fragments = [(f"{name}{n}.json", _version(v)) for n, v in enumerate(values)]
    return merge(tmp / name, document(name), fragments)


def test_two_held_records_are_joined_with_no_new_difference(tmp_path: Path) -> None:
    """The element has one value in both SBOMs: each knows another that was
    passed over."""
    fragments: list[tuple[str, Any]] = [
        ("l.json", _pair(tmp_path, "l", "1", "2")),
        ("r.json", _pair(tmp_path, "r", "1", "3")),
    ]
    merged = merge(tmp_path, document("m"), fragments)
    values = [c.claim.value for c in merged.records[_KEY].candidates]
    assert values == ["1", "2", "3"] and len(merged.ids) == 1


def test_what_names_a_replaced_record_names_the_new_one(tmp_path: Path) -> None:
    """A relationship's end and a root of the document."""
    first = _pair(tmp_path, "f", "1", "2")
    (old,) = first.ids
    name = "https://spdx.org/spdxdocs/frag"
    edge = {**_related("R", "other", "F"), "to": [old]}
    root = {"type": "SpdxDocument", "spdxId": name, "name": "n", "rootElement": [old]}
    fragments: list[tuple[str, Any]] = [
        ("m.json", first),
        ("n.json", [root, *_version("3"), edge]),
    ]
    merged = merge(tmp_path, document("m"), fragments, directory=True)
    (new,) = merged.ids
    assert new != old and old not in merged.text
    assert merged.elements[f"{ELEMENT}-R"]["to"] == [new]
    (main,) = (e for e in merged.elements.values() if e["type"] == "SpdxDocument")
    assert new in main["rootElement"]


def test_one_json_or_name_in_two_spellings_is_one_candidate(tmp_path: Path) -> None:
    texts = ("x", '{"a":1,"b":2}', '{"b": 2, "a": 1}')
    fragments = [
        (f"{n}.json", [element(description=text)]) for n, text in enumerate(texts)
    ]
    record = merge(tmp_path, document("m"), fragments).records[ELEMENT, "description"]
    assert [c.claim.value for c in record.candidates] == list(texts[:2])
    paths = [
        (f"{n}.json", [element(summary=text)]) for n, text in enumerate(("d/y", "y"))
    ]
    record = merge(tmp_path, document("m"), paths).records[ELEMENT, "summary"]
    assert len(record.candidates) == 2  # no name: another text
    names = ("x", "d/y.py", "y.py", "e/y.py")
    fragments = [
        (f"{n}.json", [{**element(), "name": name}]) for n, name in enumerate(names)
    ]
    record = merge(tmp_path, document("m"), fragments).records[ELEMENT, "name"]
    assert [c.claim.value for c in record.candidates] == ["x", "d/y.py", "e/y.py"]


def test_a_name_at_another_depth_is_of_the_file_that_states_it(tmp_path: Path) -> None:
    """The file of the record held does not: its claim is not of that name."""

    def named(name: str) -> list[dict[str, Any]]:
        return [{**element(), "name": name}]

    claim = {"comment": claim_line("name", _CLAIM)}
    held = [("a.json", [{**named("d/x")[0], **claim}]), ("b.json", named("q"))]
    first = merge(tmp_path / "1", document("f"), held)
    fragments: list[tuple[str, Any]] = [("m.json", first)]
    merged = merge(tmp_path / "2", document("m", named("x")), fragments)
    assert merged.elements[ELEMENT]["name"] == "x"
    assert shown(merged.records[ELEMENT, "name"])[1] == [
        ("x", _SELECTED, None, None, None),
        ("q", _PASSED, "b.json", "b.json", None),
    ]


def test_the_claims_of_a_document_are_read_once(tmp_path: Path) -> None:
    """However many of its fields differ: a model may have thousands of
    entries."""

    def model(value: str) -> list[dict[str, Any]]:
        entries = [
            {"type": "DictionaryEntry", "key": f"k{n}", "value": value}
            for n in range(20)
        ]
        note = {"asserter": "originator", "basis": "declared", "kind": "manifest"}
        claims = {f"hyperparameter.k{n}": {**note, "source": value} for n in range(20)}
        held = element("ai_AIPackage", ai_hyperparameter=entries)
        return [held, annotation(claims_statement(**claims), f"N{value}")]

    fragments = [("b.json", model("2")), ("c.json", model("3"))]
    with patch(
        "pitloom.assemble.spdx3._fragments_stated.annotation_fields_statement",
        side_effect=annotation_fields_statement,
    ) as reads:
        merged = merge(tmp_path, document("m", model("1")), fragments)
    assert reads.call_count == 3  # one Annotation of each document
    assert len(merged.records) == 20
    assert {
        tuple(c.claim.source and c.claim.source.label for c in r.candidates)
        for r in merged.records.values()
    } == {("1", "2", "3")}


def test_a_record_of_an_element_the_document_lacks_is_a_dangling_reference(
    tmp_path: Path,
) -> None:
    """As any Annotation of one: the merge says which, and fails."""
    first = _pair(tmp_path, "f", "1", "2")
    (statement,) = first.statements
    note = annotation(statement, of=f"{ELEMENT}-gone")
    with pytest.raises(FragmentMergeError):
        merge(tmp_path, document("m"), [("n.json", [*_version("1"), note])])


def test_a_document_with_no_creation_information_takes_no_record() -> None:
    """There is none to state the record with."""
    main = spdx3.SpdxDocument(spdxId="https://spdx.org/spdxdocs/m")
    conflicts = MergeConflicts([main], ties=False)
    assert conflicts.finish(Spdx3JsonExporter(), main, ["r"]) == ["r"]
