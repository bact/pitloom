# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The commit a merged element keeps when its documents were read from two:
the one its download location names, with a line for each other.

See also: ``test_fragments_conflicts.py`` (the record of the location) and
``test_generate_git_state.py`` (the values a build writes).
"""

from __future__ import annotations

import json
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3.provenance_git import git_download_url, git_swhid
from pitloom.core import claim as cm
from pitloom.core.git_state import GitState
from tests._license_graph import fragment_graph
from tests._merge_conflicts import ELEMENT, Merged, document, element, merge

pytestmark = pytest.mark.platform  # paths and files

_A, _B, _C = "a" * 40, "b" * 40, "c" * 40
_REPO = "https://git.example/g/p.git"
_ALL_KEPT = (
    f"Merge: ELEMENT={ELEMENT}: software_downloadLocation does not tell which of 2 "
    "commits is meant; the swhid of each kept, the first "
)


def _state(commit: str) -> GitState:
    return GitState(repository=_REPO, commit=commit)


def _at(commit: str) -> str:
    return git_download_url(_state(commit))


def _swhid(commit: str) -> str:
    swhid = git_swhid(_state(commit))
    assert swhid is not None
    return swhid


def _package(
    *identifiers: str, location: str | None = None, **fields: Any
) -> list[dict[str, Any]]:
    """A document's package with *identifiers*, each a SWHID, or
    ``<type>|<value>``."""
    listed = []
    for one in identifiers:
        kind, _, value = one.partition("|")
        if not value:
            kind, value = "swhid", one
        listed.append(
            {
                "type": "ExternalIdentifier",
                "externalIdentifierType": kind,
                "identifier": value,
            }
        )
    if listed:
        fields["externalIdentifier"] = listed
    if location is not None:
        fields["software_downloadLocation"] = location
    return [element(**fields)]


def _of(commit: str) -> list[dict[str, Any]]:
    """The package as a build of a Git URL at *commit* states it."""
    return _package(_swhid(commit), location=_at(commit))


def _identifiers(merged: Merged) -> list[str]:
    held = merged.elements[ELEMENT].get("externalIdentifier", [])
    return [one["identifier"] for one in held]


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    """What the merge said of the commits; the records are cleared."""
    said = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    caplog.clear()
    return [line for line in said if "swhid" in line]


def _dropped(kept: str, dropped: str) -> str:
    return (
        f"Merge: ELEMENT={ELEMENT}: externalIdentifier key 'swhid' differs; "
        f"kept '{kept}', dropped '{dropped}'"
    )


@pytest.mark.parametrize(
    "order", list(permutations((_A, _B, _C))), ids=lambda o: "".join(c[0] for c in o)
)
def test_the_commit_of_the_location_stays_in_every_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, order: tuple[str, str, str]
) -> None:
    files = [(f"{n}.json", _of(commit)) for n, commit in enumerate(order)]
    merged = merge(tmp_path, document("main"), files, directory=True)
    kept = order[0]
    assert merged.elements[ELEMENT]["software_downloadLocation"] == _at(kept)
    assert _identifiers(merged) == [_swhid(kept)]
    assert _lines(caplog) == [_dropped(_swhid(kept), _swhid(o)) for o in order[1:]]
    # The record of the location names each commit.
    record = merged.records[ELEMENT, "download_url"]
    values = {one.claim.value: one.status for one in record.candidates}
    assert values == {
        _at(kept): cm.SELECTED,
        **{_at(other): cm.PASSED_OVER for other in order[1:]},
    }


def test_the_document_merged_into_keeps_its_commit(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    merged = merge(tmp_path, document("main", _of(_B)), [("f.json", _of(_A))])
    assert _identifiers(merged) == [_swhid(_B)]
    assert _lines(caplog) == [_dropped(_swhid(_B), _swhid(_A))]


def test_a_later_location_decides_over_an_earlier_commit(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The first file states no location, so the one kept is the second's."""
    files = [("a.json", _package(_swhid(_A))), ("b.json", _of(_B))]
    merged = merge(tmp_path, document("main"), files, directory=True)
    assert _identifiers(merged) == [_swhid(_B)]
    assert _lines(caplog) == [_dropped(_swhid(_B), _swhid(_A))]


@pytest.mark.parametrize(
    "location",
    [
        None,
        "https://pypi.org/project/p/",
        f"git+{_REPO}@{_C}",
        f"https://git.example/g/p/compare/{_A}...{_B}",
        f"git+{_REPO}@{_A[:12]}",
        f"git+{_REPO}@{_A}{'0' * 24}",
        f"git+{_REPO}@{'0' * 24}{_A}",
    ],
    ids=[
        "none",
        "no-commit",
        "a-third",
        "both",
        "abbreviated",
        "longer",
        "longer-before",
    ],
)
def test_a_location_that_names_no_one_commit_leaves_all(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, location: str | None
) -> None:
    files = [
        ("a.json", _package(_swhid(_A), location=location)),
        ("b.json", _package(_swhid(_B), location=location)),
        ("c.json", _package(f"swh:1:rev:{_B}", location=location)),
    ]
    merged = merge(tmp_path, document("main"), files, directory=True)
    assert _identifiers(merged) == [_swhid(_A), _swhid(_B), f"swh:1:rev:{_B}"]
    assert _lines(caplog) == [f"{_ALL_KEPT}'{_swhid(_A)}'"]


@pytest.mark.parametrize(
    "location",
    [
        f"https://git.example/g/p/archive/{_B}.tar.gz",
        f"git+{_REPO}@{_B.upper()}#subdirectory=x",
        f"git%2Bhttps://git.example/g/p%40{_B}",
    ],
    ids=["archive", "upper-case", "encoded"],
)
def test_another_tool_s_location_names_the_commit(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, location: str
) -> None:
    other = _package(f"swh:1:rev:{_B}", location=location)
    merged = merge(tmp_path, document("main", other), [("f.json", _of(_A))])
    assert _identifiers(merged) == [f"swh:1:rev:{_B}"]
    assert _lines(caplog) == [_dropped(f"swh:1:rev:{_B}", _swhid(_A))]


def test_each_identifier_of_the_other_commit_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The other commit by two origins, one in capitals, then a file that names
    no commit."""
    others = [_swhid(_B), f"swh:1:rev:{_B.upper()};origin=https://mirror.example/p"]
    files = [
        ("a.json", _of(_A)),
        ("b.json", _package(*others, location=_at(_B))),
        ("c.json", _package()),
    ]
    merged = merge(tmp_path, document("main"), files, directory=True)
    assert _identifiers(merged) == [_swhid(_A)]
    assert _lines(caplog) == [_dropped(_swhid(_A), other) for other in others]


@pytest.mark.parametrize("swapped", [False, True], ids=["first", "second"])
def test_an_entry_that_refers_to_nothing_is_left(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, swapped: bool
) -> None:
    """Another tool's reference to an identifier its file does not hold."""
    reference = "https://x.example/e"
    contents = [_of(_A), _of(_B)]
    contents[0][0]["externalIdentifier"].append(reference)
    if swapped:
        contents.reverse()
    files = [(f"{n}.json", held) for n, held in enumerate(contents)]
    merged = merge(tmp_path, document("main"), files, directory=True)
    held = merged.elements[ELEMENT]["externalIdentifier"]
    kept, dropped = (_B, _A) if swapped else (_A, _B)
    assert reference in held
    assert [o["identifier"] for o in held if o != reference] == [_swhid(kept)]
    assert _lines(caplog) == [_dropped(_swhid(kept), _swhid(dropped))]


def test_only_a_commit_s_identifier_goes(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A directory's or a release's SWHID, one of another type and each origin
    of the commit kept stay."""
    stays = [
        f"swh:1:dir:{_B}",
        f"swh:1:rel:{_B}",
        f"swh:1:rev:{_A};origin=https://mirror.example/p",
        f"other|swh:1:rev:{_B}",
        f"gitoid|gitoid:commit:sha1:{_B}",
        f"swh:1:rev:{_B[:12]}",
        f"swh:1:rev:{_B}0",
    ]
    files = [("f.json", _package(_swhid(_B), *stays, location=_at(_B)))]
    merged = merge(tmp_path, document("main", _of(_A)), files)
    expected = [_swhid(_A), *(one.rpartition("|")[2] for one in stays)]
    assert _identifiers(merged) == expected
    assert _lines(caplog) == [_dropped(_swhid(_A), _swhid(_B))]


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (_of(_A), _of(_A)),
        (_of(_A), _package(f"swh:1:rev:{_A}", location=_at(_A))),
        (_of(_A), _package(f"swh:1:rev:{_A.upper()}", location=_at(_A))),
        (_of(_A), _package(location=_at(_B))),
        (_package(), _of(_A)),
        (_package(_swhid(_A), _swhid(_B)), _package()),
        (_package(_swhid(_A), _swhid(_B)), _package(_swhid(_B), _swhid(_A))),
    ],
    ids=[
        "one",
        "origin",
        "capitals",
        "no-swhid",
        "filled",
        "one-file-of-two",
        "same-two",
    ],
)
def test_no_two_documents_name_different_commits(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    first: list[dict[str, Any]],
    second: list[dict[str, Any]],
) -> None:
    """Nothing is said, and no identifier goes."""
    merged = merge(tmp_path, document("main", first), [("f.json", second)])
    stated = [
        one["identifier"]
        for package in (*first, *second)
        for one in package.get("externalIdentifier", ())
    ]
    assert _identifiers(merged) == list(dict.fromkeys(stated))
    assert not _lines(caplog)


def test_a_merged_sbom_merges_again(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Again with either file, in either order: one commit, the location's;
    one that holds both, as Pitloom 0.26.0 wrote it, is settled too."""
    files = [("a.json", _of(_A)), ("b.json", _of(_B))]
    once = merge(tmp_path / "1", document("main"), files, directory=True)
    _lines(caplog)
    old = _package(_swhid(_A), _swhid(_B), location=_at(_A))
    cases: list[tuple[Any, str, list[str]]] = [
        ([("a.json", once), ("b.json", _of(_A))], _A, []),
        ([("a.json", once), ("b.json", _of(_B))], _A, [_B]),
        ([("a.json", _of(_B)), ("b.json", once)], _B, [_A]),
        ([("a.json", old), ("b.json", _of(_A))], _A, [_B]),
    ]
    for n, (again, kept, dropped) in enumerate(cases, start=2):
        base = document(f"main{n}")
        merged = merge(tmp_path / str(n), base, again, directory=True)
        assert _identifiers(merged) == [_swhid(kept)]
        assert _lines(caplog) == [_dropped(_swhid(kept), _swhid(o)) for o in dropped]


def _apart(elements: list[dict[str, Any]], *shared: str) -> Merged:
    """A file of *elements* whose first identifiers are objects of its graph,
    which a package of each name of *shared* refers to too."""
    package, listed = elements[0], elements[0]["externalIdentifier"]
    others = [
        {**element(), "spdxId": f"{ELEMENT}-{name}", "name": name} for name in shared
    ]
    graph = fragment_graph([package, *others])
    for held in (package, *others):
        held["externalIdentifier"] = [f"_:i{n}" for n in range(len(listed))]
    graph["@graph"] += [{**one, "@id": f"_:i{n}"} for n, one in enumerate(listed)]
    return Merged(json.dumps(graph), {}, {}, [])


@pytest.mark.parametrize(
    "shared", [(), ("q",), ("q", "r")], ids=["alone", "one", "two"]
)
def test_an_identifier_dropped_leaves_the_graph(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, shared: tuple[str, ...]
) -> None:
    """One a file holds as an object of its own goes with the reference to it,
    unless another element refers to it."""
    files = [("a.json", _apart(_of(_A))), ("b.json", _apart(_of(_B), *shared))]
    merged = merge(tmp_path, document("main"), files, directory=True)
    assert _lines(caplog) == [_dropped(_swhid(_A), _swhid(_B))]
    assert _swhid(_A) in merged.text
    # The provenance has no such text here, so only an identifier holds it.
    assert (_swhid(_B) in merged.text) == bool(shared)


def test_an_identifier_listed_twice_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    other = _of(_B)
    (listed,) = other[0]["externalIdentifier"]
    other[0]["externalIdentifier"] = [listed, {**listed, "comment": "mirrored"}]
    merged = merge(tmp_path, document("main", _of(_A)), [("f.json", other)])
    assert _identifiers(merged) == [_swhid(_A)]
    assert _lines(caplog) == [_dropped(_swhid(_A), _swhid(_B))]


@pytest.mark.parametrize("others", [(_B,), (_B, _C)], ids=["one", "two"])
def test_a_location_whose_file_has_no_swhid(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, others: tuple[str, ...]
) -> None:
    """The ``swhid``s of other commits stay beside it: only they are compared."""
    files = [("0.json", _package(location=_at(_A)))]
    files += [(f"{n}.json", _of(commit)) for n, commit in enumerate(others, 1)]
    merged = merge(tmp_path, document("main"), files, directory=True)
    assert merged.elements[ELEMENT]["software_downloadLocation"] == _at(_A)
    assert _identifiers(merged) == [_swhid(commit) for commit in others]
    expected = [f"{_ALL_KEPT}'{_swhid(_B)}'"] if len(others) > 1 else []
    assert _lines(caplog) == expected
