# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Many licences of one project or card: the answer is the one that comparing
every pair gives, and the number of comparisons grows with the list, not with
its square.

See also: :mod:`tests.extract.test_license_conclude` (what is concluded) and
:mod:`tests.extract.test_license_ungraded` (the grades of a record).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from functools import partial
from itertools import combinations, product
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.extract import _license_conclude
from pitloom.extract._license_conclude import conclude
from pitloom.extract._license_declared import DeclaredLicences, is_name_of
from pitloom.extract._license_many import (
    Agreeing,
    any_differ,
    conflict_among,
    corroborating,
    two_of_each,
)
from pitloom.extract._license_relation import DIFFERS, SAME, SILENT, relate
from pitloom.extract._license_root import read_root_licences
from pitloom.extract._license_root_disagree import disagree_beside
from pitloom.extract._license_root_record import Statements, licence_record
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NOTICE,
    LicenseStatement,
    read_statement,
)
from pitloom.extract.project import read_project
from tests.extract._license_counts import counted
from tests.extract._license_records import root_read
from tests.extract.license_statement_rows import MANIFEST

pytestmark = pytest.mark.platform  # projects written and read

_VALUES = (
    "MIT",
    "Apache-2.0",
    "BSD-3-Clause",
    "MPL-2.0",
    "MPL-2.0-no-copyleft-exception",
    "GPL-2.0",
    "GPL-2.0-only",
    "GPL-2.0-or-later",
    "GPL-2.0-only WITH Classpath-exception-2.0",
    "MIT WITH AdditionRef-e",
    "LicenseRef-a",
    "LicenseRef-foo-only",
    "LicenseRef-foo-or-later",
    "MIT OR Apache-2.0",
    "GPL-2.0-only OR LicenseRef-a",
    "LicenseRef-a AND LicenseRef-foo-only",
    "NONE",
    "BSD License",
    "Dual",
    "MIT OR Foo",
    "Proprietary",
)


def _value(text: str) -> LicenseStatement:
    """What a manifest that states *text* says."""
    found = read_statement(text, MANIFEST)
    assert found is not None
    return found


def _any() -> list[LicenseStatement]:
    """One statement of each kind: the values, then texts of files, the first
    one that two licences share."""
    twin = ("MPL-2.0-no-copyleft-exception",)
    return [
        *map(_value, _VALUES),
        LicenseStatement("f", MATCHED, ID, "F", "MPL-2.0", same_text=twin),
        LicenseStatement("n", MATCHED, NOTICE, "N", candidates=("MIT",)),
        LicenseStatement("o", MATCHED, NOTICE, "O", candidates=("GPL-2.0-or-later",)),
    ]


def _sets(size: int) -> list[list[LicenseStatement]]:
    return list(map(list, combinations(_any(), size)))


def _repeated() -> list[list[LicenseStatement]]:
    """Pairs, the first of which is stated three times."""
    return [[one, one, other, one] for one, other in _sets(2)]


@pytest.mark.parametrize(
    "sets",
    [partial(_sets, 2), partial(_sets, 3), partial(_sets, 4), _repeated],
    ids=["two", "three", "four", "repeated"],
)
def test_a_conclusion_is_that_of_every_pair(
    monkeypatch: pytest.MonkeyPatch, sets: Callable[[], list[list[LicenseStatement]]]
) -> None:
    """Whatever the order: with none few enough to compare by pairs."""
    pairs = [conclude(given) for given in sets()]
    monkeypatch.setattr(_license_conclude, "FEW", 0)
    reasons = set()
    for given, by_pair in zip(sets(), pairs, strict=True):
        found, back = conclude(given), conclude(given[::-1])
        for one in (found, back):
            assert (one.expression, one.rule) == (by_pair.expression, by_pair.rule)
            assert (one.reason, one.blocked_by) == (by_pair.reason, by_pair.blocked_by)
            assert sorted(one.left_out) == sorted(by_pair.left_out)
        reasons.add(found.reason)
    assert {None, "differs", "unknown"} <= reasons


def test_a_notice_of_one_term_does_not_block_the_claim_of_another() -> None:
    terms = ("MIT", "MIT WITH AdditionRef-e")
    notice = LicenseStatement("n", MATCHED, NOTICE, "N", candidates=("MIT",))
    found = conclude([_value(" OR ".join(terms)), _value(terms[1]), notice])
    assert found.expression == "MIT OR MIT WITH AdditionRef-e"
    assert conclude([_value(terms[1]), notice]).reason == "differs"


@pytest.mark.parametrize("size", [2, 3])
def test_two_differ_when_a_pair_does(size: int) -> None:
    found = set()
    for given in _sets(size):
        differs = any(relate(*pair).kind == DIFFERS for pair in combinations(given, 2))
        assert any_differ(given) is any_differ(given[::-1]) is differs
        found.add(differs)
    assert found == {True, False}


@pytest.mark.parametrize(
    ("texts", "conflict"),
    [
        (("MIT", "MIT OR ISC"), None),
        (("MIT", "ISC", "MIT OR ISC"), None),
        (("BSD License", "MIT", "MIT OR ISC"), None),
        (("BSD License", "BSD-3-Clause"), None),
        (("BSD License", "MIT"), "differs"),
        (("BSD License", "NONE"), "differs"),
        (("MIT OR ISC", "MIT AND ISC"), "unknown"),
        (("MIT", "NONE"), "unknown"),
        (("LicenseRef-a", "LicenseRef-b"), "unknown"),
        (("LicenseRef-a", "MIT OR ISC"), "unknown"),
        (("LicenseRef-a", "LicenseRef-b", "MIT", "ISC"), "differs"),
    ],
    ids=lambda given: (
        None if given is None or isinstance(given, str) else "+".join(given)
    ),
)
def test_how_claims_conflict(texts: tuple[str, ...], conflict: str | None) -> None:
    claims = [_value(text) for text in texts]
    assert conflict_among(claims) == conflict_among(claims[::-1]) == conflict


def test_one_agrees_with_another_whole() -> None:
    found = set()
    for one, other in product(_any(), repeat=2):
        relation = relate(other, one)
        agrees = relation.kind in (SAME, SILENT) and relation.term is None
        assert Agreeing([other]).has(one) is agrees
        found.add(agrees)
    assert found == {True, False}


def test_a_claim_corroborates_a_term_by_its_place() -> None:
    given = [_value(one) for one in ("MIT", "ISC", "MIT", "MIT OR Apache-2.0")]
    assert corroborating(given) == {0, 2}
    # it says more than the term, so neither holds what both say
    given = [_value(one) for one in ("GPL-2.0-only", "GPL-2.0 OR MIT")]
    assert corroborating(given) == set()


def test_a_term_is_compared_with_the_expressions_that_have_it() -> None:
    """Not with each that has its id: they are as many as the terms."""
    terms = [f"MIT WITH AdditionRef-a{i}" for i in range(30)]
    wholes = [f"{term} OR LicenseRef-a{i}" for i, term in enumerate(terms)]
    with counted() as found:
        held = corroborating([*map(_value, terms), *map(_value, wholes)])
    assert held == set(range(30))
    assert found["relate"] == 30


def test_two_of_each_are_kept_in_order() -> None:
    one, other = _value("MIT"), _value("ISC")
    assert two_of_each([one, other, one, one, other]) == [one, other, one, other]


def test_a_value_names_one_of_many_as_it_names_it_alone() -> None:
    declared = [_value(one) for one in ("LGPL-3.0-only", "BSD License", "PSF-2.0")]
    many, found = DeclaredLicences(declared), set()
    for text in ("LGPL", "GNU LGPL", "BSD", "BSD LGPL", "Python", "GPL", "Dual", ""):
        alone = any(is_name_of(text, one) for one in declared)
        assert many.are_named_by(text) is alone
        found.add(alone)
    assert found == {True, False}


@pytest.mark.parametrize(
    ("classifiers", "disagree"),
    [
        (("MIT OR Apache-2.0",), False),
        (("LicenseRef-a", "MIT OR Apache-2.0"), False),
        (("LicenseRef-a", "ISC"), True),
        (("MIT",), True),
    ],
    ids=["the-terms", "one-of-the-terms", "others", "a-term"],
)
def test_files_that_disagree_beside_a_list(
    classifiers: tuple[str, ...], disagree: bool
) -> None:
    """Unless one of the list is the expression that the files are the terms
    of."""
    listed = [root_read(_value(one)) for one in classifiers]
    files = [root_read(_value(one)) for one in ("MIT", "Apache-2.0")]
    assert disagree_beside(listed, [*listed, *files], None) is disagree


_FORMS = {
    "own": "LicenseRef-a{0}",
    "own-twins": "LicenseRef-a{0}-only",
    "own-terms": "LicenseRef-a{0} AND LicenseRef-b{0}",
    "own-shared": "LicenseRef-a OR LicenseRef-b{0}",
    "listed-term": "MIT OR LicenseRef-a{0}",
    "exceptions": "MIT WITH AdditionRef-a{0}",
    "words": "Foo{0} Terms",
    "broken": "MIT OR Foo{0}",
    "names": "GPL foo{0}",
}


def _model(folder: Path, values: Sequence[str]) -> cm.ConflictRecord | None:
    """As for a model file and its card: every licence is declared."""
    del folder
    reads = [root_read(_value(one)) for one in ("MIT", *values)]
    return licence_record(Statements(reads, disagree=True))


def _package(
    folder: Path, values: Sequence[str], files: Sequence[str] = ("MIT", "ISC")
) -> cm.ConflictRecord | None:
    listed = json.dumps([f"License :: OSI Approved :: {one}" for one in values])
    folder.mkdir()
    (folder / "pyproject.toml").write_text(
        f'[project]\nname = "demo"\nversion = "1"\nclassifiers = {listed}\n', "utf-8"
    )
    for name, said in zip(("LICENSE", "COPYING"), files, strict=False):
        text = f"SPDX-License-Identifier: {said}\n" * 5
        (folder / name).write_text(text, "utf-8")
    return read_root_licences(read_project(folder)[0]).record


def _own(folder: Path, values: Sequence[str]) -> cm.ConflictRecord | None:
    """As :func:`_package`, whose one file is of a licence of its own."""
    return _package(folder, values, ["LicenseRef-own"])


@pytest.mark.parametrize("form", _FORMS)
@pytest.mark.parametrize(
    "route", [_model, _package, _own], ids=["model", "package", "own"]
)
def test_the_work_grows_with_the_list(tmp_path: Path, route: Any, form: str) -> None:
    counts = []
    for size in (101, 202):
        values = [_FORMS[form].format(i) for i in range(size)]
        with counted() as found:
            record = route(tmp_path / str(size), values)
            back = route(tmp_path / f"{size}-back", values[::-1])
        assert record is not None and back is not None
        assert record.no_conclusion == back.no_conclusion
        assert len(record.candidates) >= size
        counts.append(found)
    for what in counts[0] | counts[1]:
        assert counts[1][what] <= 2.1 * counts[0][what] + 10, what
