# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which source's licence stands when several state one: the first that
names one, whatever the others say; and what that source says is what it says
alone, its list of classifiers and its SPDX expression read by their own rules.

``licence-between-sources.json`` holds drawn projects whose first source has no
list, or has one beside a field that names no licence or a family and another
source that names one, each with the licences to be declared and concluded:
``[surface, [[field, classifier, ...], ...], declared, concluded]``, an SPDX
license expression field marked ``X:``.

See also: test_license_one_source.py, test_license_classifiers_sources.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_root import read_root_licences
from pitloom.extract.project import read_project
from pitloom.extract.project.sdist import read_sdist
from tests.assemble.conftest import _make_sdist

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_CASES = json.loads(
    (_FIXTURES / "licence-between-sources.json").read_text(encoding="utf-8")
)
_HEAD = "Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"
_NO_OSI = {"Other/Proprietary License", "Public Domain"}

#: The field of a source, then the names of its classifiers.
Source = list[str]


def _troves(source: Source) -> list[str]:
    return [
        f"License :: {name}"
        if name in _NO_OSI
        else f"License :: OSI Approved :: {name}"
        for name in source[1:]
    ]


def _field(source: Source) -> tuple[bool, str]:
    return source[0].startswith("X:"), source[0].removeprefix("X:")


def _headers(source: Source) -> str:
    is_expression, field = _field(source)
    name = "License-Expression" if is_expression else "License"
    lines = [f"{name}: {field}"] if field else []
    lines += [f"Classifier: {one}" for one in _troves(source)]
    return _HEAD + "".join(f"{line}\n" for line in lines)


def _table(source: Source) -> str:
    is_expression, field = _field(source)
    value = json.dumps(field) if is_expression else f"{{text = {json.dumps(field)}}}"
    return (
        '[project]\nname = "demo"\nversion = "1.0"\n'
        + (f"license = {value}\n" if field else "")
        + f"classifiers = {json.dumps(_troves(source))}\n"
    )


def _read(surface: str, sources: list[Source], root: Path) -> ProjectMetadata:
    root.mkdir(parents=True, exist_ok=True)
    first, second = sources[:2]
    if surface == "sdist":
        members: dict[str, bytes | None] = {
            "PKG-INFO": _headers(first).encode(),
            "pyproject.toml": _table(second).encode(),
        }
        return read_sdist(_make_sdist(root, members=members), read_config=False)[0]
    installed = second
    if surface == "setup":
        installed = sources[2]
        (root / "setup.py").write_text(
            "from setuptools import setup\nsetup(name='demo', version='1.0', "
            f"license={first[0]!r}, classifiers={_troves(first)!r})\n",
            encoding="utf-8",
        )
        listed = "".join(f"\n    {one}" for one in _troves(second))
        (root / "setup.cfg").write_text(
            f"[metadata]\nlicense = {second[0]}\nclassifiers ={listed}\n",
            encoding="utf-8",
        )
    else:
        (root / "pyproject.toml").write_text(_table(first), encoding="utf-8")
    (root / "demo.egg-info").mkdir()
    (root / "demo.egg-info" / "PKG-INFO").write_text(
        _headers(installed), encoding="utf-8"
    )
    return read_project(root)[0]


def _said(
    surface: str, sources: list[Source], root: Path
) -> tuple[list[str], str | None]:
    found = read_root_licences(_read(surface, sources, root))
    concluded = found.concluded
    return [one.value for one in found.declared], (
        None if concluded is None else concluded.value
    )


@pytest.mark.parametrize("surface", ["inst", "sdist", "setup"])
def test_a_lower_source_changes_nothing_of_the_first(
    surface: str, tmp_path: Path
) -> None:
    cases = [case for case in _CASES if case[0] == surface]
    assert len(cases) > 30
    wrong = []
    for number, (_, sources, declared, concluded) in enumerate(cases):
        said = _said(surface, sources, tmp_path / str(number))
        if said != (declared, concluded):
            wrong.append((sources, said, (declared, concluded)))
    assert not wrong


_MIT, _ISC = "MIT License", "ISC License (ISCL)"
_LISTS = {
    "list": ["", _MIT, _ISC],
    "field-of-the-list": ["MIT", _MIT, _ISC],
    "field-that-differs": ["Zlib", _MIT, _ISC],
    "expression": ["X:MIT", _ISC, "BSD License"],
    "one-licence-twice": ["", _MIT, "MIT"],
}


@pytest.mark.parametrize("surface", ["inst", "sdist", "setup"])
@pytest.mark.parametrize(
    "lower",
    [["Apache-2.0"], ["X:MIT OR Apache-2.0"], ["", _MIT, "BSD License"], ["BSD", _MIT]],
    ids=["field", "expression", "list", "field-and-classifier"],
)
def test_a_list_says_what_it_says_alone(
    surface: str, lower: Source, tmp_path: Path
) -> None:
    for name, first in _LISTS.items():
        if surface == "setup" and (first[0][:2] == "X:" or not first[0]):
            continue  # setup.cfg's field stands before setup.py's classifiers
        rest = [lower, [""]] if surface == "setup" else [lower]
        if surface == "setup" and lower[0].startswith("X:"):
            rest = [[""], lower]
        alone = _said(surface, [first, [""], [""]], tmp_path / f"{name}-alone")
        beside = _said(surface, [first, *rest], tmp_path / name)
        assert beside[0] == alone[0], name
        assert beside[1] in (None, alone[1]), name


@pytest.mark.parametrize("surface", ["inst", "sdist"])
@pytest.mark.parametrize(
    ("first", "second", "said"),
    [
        (["MIT"], ["", _ISC, _MIT], [("INFO", "MIT")]),
        (["X:MIT"], ["", _ISC, _MIT], [("INFO", "MIT")]),
        (["MIT"], ["MIT", _ISC, _MIT], [("INFO", "MIT")]),
        # nothing is lost: the same licences, or a conflict that names them
        (["MIT"], ["", _MIT, "MIT"], []),
        (["MIT", _MIT, "Public Domain"], ["", _ISC, _MIT], [("INFO", "MIT")]),
        (["ISC AND MIT"], ["", _ISC, _MIT], []),
        (["MIT"], ["", _ISC, "zlib/libpng License"], []),
        (["", _ISC, _MIT], ["", _MIT, _ISC], [("WARNING", None)]),
        (["", "Other/Proprietary License"], ["", _ISC, _MIT], [("WARNING", None)]),
    ],
)
def test_a_list_passed_over_is_named(
    surface: str,
    first: Source,
    second: Source,
    said: list[tuple[str, str | None]],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("INFO", logger="pitloom"):
        _said(surface, [first, second], tmp_path)
        _said(surface, [first, second], tmp_path / "again")
    lines = [
        r for r in caplog.records if vars(r).get("pitloom_code") == "license-ambiguous"
    ]
    assert [r.levelname for r in lines] == [level for level, _ in said]
    for record, (_, declared) in zip(lines, said, strict=True):
        assert _ISC in record.getMessage()
        assert declared is None or f"beside {declared}," in record.getMessage()


@pytest.mark.parametrize("surface", ["inst", "sdist"])
@pytest.mark.parametrize("field", ["Dual", "See LICENSE", "Foo License"])
@pytest.mark.parametrize(
    "second", [["MIT"], ["X:MIT OR Apache-2.0"], ["LicenseRef-Acme"], ["Zlib", _MIT]]
)
def test_a_licence_goes_before_the_list_beside_no_licence(
    surface: str,
    field: str,
    second: Source,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The list stands only when no other source names a licence; left out,
    it is still named: in the conflict record, and by a line or a conflict."""
    first = [field, _ISC, "Apache Software License"]
    metadata = _read(surface, [first, second], tmp_path)
    with caplog.at_level("INFO", logger="pitloom"):
        found = read_root_licences(metadata)
    assert [one.value for one in found.declared] == [second[0].removeprefix("X:")]
    assert _ISC in caplog.text
    assert found.record is not None
    passed = {
        one.claim.value
        for one in found.record.candidates
        if one.status == cm.PASSED_OVER
    }
    assert "ISC" in passed
    alone = _said(surface, [first, [""]], tmp_path / "alone")
    assert (sorted(alone[0]), alone[1]) == (sorted(first[1:]), None)


@pytest.mark.parametrize("surface", ["inst", "sdist"])
@pytest.mark.parametrize("claim", ["Proprietary", "Zlib"])
@pytest.mark.parametrize("listed", [[], ["BSD License"], [_ISC, _MIT]])
def test_proprietary_goes_before_a_text_that_names_none(
    surface: str,
    claim: str,
    listed: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A bare ``Proprietary`` is a claim: ``see LICENSE`` gives way to it, in
    a line, as it does to a licence."""
    metadata = _read(surface, [["see LICENSE", *listed], [claim]], tmp_path)
    with caplog.at_level("INFO", logger="pitloom"):
        found = read_root_licences(metadata)
    assert [one.value for one in found.declared] == [claim]
    assert f"'see LICENSE' names no SPDX licence; passed over for {claim}" in (
        caplog.text
    )


_GPL, _MPL = (
    "GNU General Public License v3 or later (GPLv3+)",
    "Mozilla Public License 2.0 (MPL 2.0)",
)


@pytest.mark.parametrize(
    ("sources", "codes"),
    [
        # its own list, which the reader's conflict does not hold
        ([["Apache-2.0", _ISC, _MIT], ["", _GPL], [""]], ["license-ambiguous"]),
        ([["Apache-2.0", _ISC, _MIT], ["Zlib"], [""]], ["license-ambiguous"]),
        ([["Dual", _ISC, _MIT], ["Zlib"], [""]], ["license-ambiguous"]),
        # the field names them all, or the list is declared
        ([["ISC AND MIT", _ISC, _MIT], ["Zlib"], [""]], []),
        ([["MIT", _ISC, _MIT], ["Zlib"], [""]], ["license-ambiguous"]),
        # a custom licence may be the GPL, which is still named
        (
            [["LicenseRef-Acme"], [_MIT, "GNU General Public License (GPL)", _MIT]]
            + [[""]],
            ["license-ambiguous"],
        ),
        # the conflict holds a list that joined reads as one licence
        (
            [["MIT"], ["", _GPL, _MPL, "Other/Proprietary License"], [""]],
            [],
        ),
    ],
    ids=["classifier", "field", "names-none", "covered", "part", "custom", "joined"],
)
def test_beside_a_conflict_a_reader_found(
    sources: list[Source],
    codes: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("INFO", logger="pitloom"):
        said = _said("setup", sources, tmp_path)
    assert (said[0][0], said[1]) == (sources[0][0], None)
    found = [vars(r).get("pitloom_code") for r in caplog.records]
    assert found == ["metadata-conflict", *codes]
    for name in [name for source in sources for name in source[1:]]:
        assert name in caplog.text or not codes and name[:3] in said[0][0]


def test_a_list_that_names_none_gives_way(tmp_path: Path) -> None:
    vague = ["Dual", "Public Domain", "Other/Proprietary License"]
    assert _said("inst", [vague, ["MIT"]], tmp_path) == (["MIT"], "MIT")


def test_a_placeholder_joins_no_list_into_one_licence(tmp_path: Path) -> None:
    """``setup.py``'s ``UNKNOWN`` has setuptools take ``setup.cfg``'s list
    before its field: each classifier is declared, not their names as one."""
    sources = [["UNKNOWN"], ["Zlib", _MIT, _ISC], [""]]
    assert _said("setup", sources, tmp_path) == ([_ISC, _MIT], None)
