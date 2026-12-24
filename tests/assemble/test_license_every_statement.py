# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every licence that ``setup.py``, ``setup.cfg`` or the installed
``PKG-INFO`` states is declared, in a conflict record, in the provenance or
in a message, whatever the sources say and in whatever order.

See also: test_license_three_sources.py (the answer of single cases).
"""

from __future__ import annotations

import logging
import random
import re
from itertools import permutations
from pathlib import Path
from typing import NamedTuple

import pytest

from pitloom.core.field_conflict import conflict_candidates
from pitloom.extract._license_root import read_root_licences
from pitloom.extract.project import read_project
from pitloom.logging_config import _WARNED_ONCE

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_FIELDS = (
    *("", "MIT", "ISC", "Apache-2.0", "Zlib", "BSD-2-Clause", "GPL-3.0-only"),
    *("BSD", "GPL", "gpl", "GPL License", "MIT/X11", "Dual", "See LICENSE"),
    *("MIT OR ISC", "MIT AND Apache-2.0", "MIT or GPL"),
    *("Zlib AND BSD AND GPL", "MIT AND (BSD OR GPL)"),
    # an expression that cannot be read, a reference, a word for no licence
    *("MIT OR", "ISC OR Foo-1.0", "(MIT OR ISC) AND Zlib", "MIT OR (ISC AND Zlib)"),
    *("LicenseRef-Acme-1", "LicenseRef-Acme.1", "Proprietary", "Public Domain"),
)
_TROVES = (
    *("MIT License", "ISC License (ISCL)", "Apache Software License"),
    *("BSD License", "GNU General Public License v3 (GPLv3)"),
    *("Other/Proprietary License", "Public Domain"),
)
#: What states no licence, and the words that tell of one but name none.
_VAGUE = {"", "Dual", "See LICENSE", "Public Domain", "Other/Proprietary License"}
_WORDS = {"GPL", "gpl", "GPL License", "MIT/X11"}
_LICENCES = {
    "MIT": r"\bMIT\b",
    "ISC": r"\bISCL?\b",
    "Apache": r"\bApache\b",
    "Zlib": r"\bZlib\b",
    "BSD": r"\bBSD\b",
    "GPL": r"(?i)\bGPL",
    "Foo": r"\bFoo\b",
    "Acme-1": r"\bAcme-1\b",
    "Acme.1": r"\bAcme\.1\b",
    "Proprietary": r"\bProprietary\b",
    "Public Domain": r"\bPublic Domain\b",
}


class _Source(NamedTuple):
    field: str
    listed: tuple[str, ...] = ()

    @property
    def troves(self) -> list[str]:
        return [f"License :: OSI Approved :: {name}" for name in self.listed]

    @property
    def states(self) -> bool:
        """Whether it states a licence, by an id or by a word."""
        return bool({self.field, *self.listed} - _VAGUE)

    @property
    def names(self) -> bool:
        """Whether it names a licence or a family of licences."""
        return bool({self.field, *self.listed} - _VAGUE - _WORDS)


def _named(*texts: str) -> set[str]:
    text = " ".join(texts)
    return {one for one, pattern in _LICENCES.items() if re.search(pattern, text)}


def _write(root: Path, sources: tuple[_Source, ...], header: str) -> None:
    first, second, installed = sources
    (root / "demo.egg-info").mkdir(parents=True)
    (root / "setup.py").write_text(
        "from setuptools import setup\nsetup(name='demo', version='1.0', "
        f"license={first.field!r}, classifiers={first.troves!r})\n",
        encoding="utf-8",
    )
    troves = "".join(f"\n    {one}" for one in second.troves)
    (root / "setup.cfg").write_text(
        f"[metadata]\nlicense = {second.field}\nclassifiers ={troves}\n",
        encoding="utf-8",
    )
    lines = [f"{header}: {installed.field}"] if installed.field else []
    lines += [f"Classifier: {one}" for one in installed.troves]
    (root / "demo.egg-info" / "PKG-INFO").write_text(
        "\n".join(["Metadata-Version: 2.4", "Name: demo", "Version: 1.0", *lines, ""]),
        encoding="utf-8",
    )


class _Read(NamedTuple):
    concluded: str | None
    recorded: list[str]
    declared: list[str]
    provenance: str
    kept: set[str]
    dropped: set[str]


def _read(root: Path) -> _Read:
    metadata = read_project(root)[0]
    found = read_root_licences(metadata)
    held = found.conflicts_in(metadata).field_conflicts.get("license", ())
    concluded = found.concluded
    sides = [
        [str(one["value"]) for one in conflict_candidates([conflict])]
        for conflict in held
    ]
    entries = [str(one.entry) for one in (*found.declared, concluded) if one]
    return _Read(
        None if concluded is None else concluded.value,
        [str(one["value"]) for one in conflict_candidates(held)],
        [one.value for one in found.declared],
        " ".join(entries),
        {values[0] for values in sides[:1]},
        {value for values in sides for value in values[1:]},
    )


def _check(
    root: Path,
    sources: tuple[_Source, ...],
    caplog: pytest.LogCaptureFixture,
    header: str = "License",
) -> _Read:
    _write(root, sources, header)
    caplog.clear()
    _WARNED_ONCE.clear()  # each is a project of its own
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(root)
    messages = [record.getMessage() for record in caplog.records]
    stated = _named(*(text for one in sources for text in (one.field, *one.listed)))
    kept = _named(*read.declared, *read.recorded, read.provenance, *messages)
    assert stated <= kept, (sources, read)
    assert not (read.concluded and read.recorded), (sources, read)
    assert not read.kept & read.dropped, (sources, read)
    return read


def _drawn(seed: int) -> tuple[_Source, ...]:
    """Three sources, each with a field and up to three classifiers."""
    draw = random.Random(seed)
    return tuple(
        _Source(
            draw.choice(_FIELDS),
            tuple(draw.sample(_TROVES, draw.choice((0, 0, 1, 1, 2, 3)))),
        )
        for _ in range(3)
    )


@pytest.mark.parametrize("part", range(4))
def test_no_licence_is_lost_in_any_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, part: int
) -> None:
    several = False
    for seed in range(part * 15, part * 15 + 15):
        reads = [
            _check(tmp_path / f"{seed}-{place}", order, caplog)
            for place, order in enumerate(permutations(_drawn(seed)))
        ]
        answers = {(read.concluded, bool(read.recorded)) for read in reads}
        assert len(answers) == 1, (_drawn(seed), answers)
        several = several or any(len(read.recorded) > 2 for read in reads)
    assert several  # some project states more than one conflict of two


def _own(root: Path, source: _Source) -> list[str]:
    """What *source*, as the only one, declares."""
    _write(root, (source, _Source(""), _Source("")), "License")
    return _read(root).declared


@pytest.mark.parametrize("part", range(4))
def test_the_highest_source_that_states_a_licence_is_declared(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, part: int
) -> None:
    """Beside a conflict, what is declared is what the first source that
    names a licence says alone, whatever a later one says of itself."""
    apart = 0
    for seed in range(100 + part * 40, 140 + part * 40):
        sources = _drawn(seed)
        read = _check(tmp_path / f"{seed}", sources, caplog)
        if not read.recorded:
            continue
        # the field of setup.cfg stands before the classifiers of setup.py
        first, second, installed = sources
        if second.field and not first.field:
            first, second = second, first
        stating = [one for one in (first, second, installed) if one.states]
        own = _own(tmp_path / f"{seed}-own", stating[0])
        assert read.declared == own, (sources, read, own)
        apart += len(stating) > 1
    assert apart > 5


@pytest.mark.parametrize("field", ["MIT", "Apache-2.0", "MIT OR ISC"])
def test_no_licence_is_lost_beside_an_expression(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, field: str
) -> None:
    for seed in range(20):
        first, second, installed = _drawn(seed)
        sources = (first, second, installed._replace(field=field))
        _check(tmp_path / str(seed), sources, caplog, "License-Expression")


_ISC_APACHE = _Source("ISC", ("ISC License (ISCL)", "Apache Software License"))


@pytest.mark.parametrize(
    ("sources", "recorded"),
    [
        # a source dropped states more in its classifiers than in its field
        (
            (_Source("MIT"), _ISC_APACHE, _Source("")),
            ["MIT", "ISC", "Apache Software License"],
        ),
        (
            (_Source("MIT"), _Source(""), _ISC_APACHE),
            ["MIT", "ISC", "Apache Software License"],
        ),
        # an expression whose operands the others state, and one more
        (
            (_Source("BSD"), _Source("GPL"), _Source("Zlib AND BSD AND GPL")),
            ["BSD", "GPL", "Zlib AND BSD AND GPL"],
        ),
        (
            (_Source("BSD"), _Source("MIT AND (BSD OR GPL)"), _Source("GPL")),
            ["BSD", "MIT AND (BSD OR GPL)", "GPL"],
        ),
        # an exact licence is named beside the family or the version kept
        *(
            ((_Source(word), *map(_Source, rest)), [word, "MIT", exact])
            for word, exact in (
                ("BSD", "BSD-2-Clause"),
                ("BSD", "0BSD"),
                ("GPL", "GPL-3.0-or-later"),
                ("GPLv3", "GPL-3.0-or-later"),
                ("Apache", "Apache-1.1"),
            )
            for rest in ((exact, "MIT"), ("MIT", exact))
        ),
        (
            (
                _Source("BSD", ("MIT License",)),
                _Source("BSD-3-Clause"),
                _Source("BSD-2-Clause"),
            ),
            ["BSD", "MIT License", "BSD-3-Clause", "BSD-2-Clause"],
        ),
        # what a later source says of itself does not make it the one kept
        *(
            (order, ["MIT", "BSD"])
            for order in (
                (_Source("MIT"), _Source("BSD", ("MIT License",)), _Source("")),
                (_Source("MIT"), _Source(""), _Source("BSD", ("MIT License",))),
                (_Source(""), _Source("MIT"), _Source("BSD", ("MIT License",))),
                (_Source("Dual"), _Source("MIT"), _Source("BSD", ("MIT License",))),
            )
        ),
        ((_Source("GPL"), _Source("gpl"), _Source("GPL License")), []),
        ((_Source("GPL"), _Source("GPL+"), _Source("")), ["GPL", "GPL+"]),
        # a bracket or a character of an identifier is no spelling
        (
            (
                _Source("Dual"),
                _Source("(MIT OR ISC) AND Zlib"),
                _Source("MIT OR (ISC AND Zlib)"),
            ),
            ["(MIT OR ISC) AND Zlib", "MIT OR (ISC AND Zlib)"],
        ),
        (
            (_Source("Dual"), *map(_Source, ("LicenseRef-A-1", "LicenseRef-A.1"))),
            ["LicenseRef-A-1", "LicenseRef-A.1"],
        ),
        # an expression that cannot be read is said once
        (
            (_Source("MIT OR", ("ISC License (ISCL)",)), _Source(""), _Source("")),
            ["MIT OR", "ISC License (ISCL)"],
        ),
        ((_Source("ISC"), _Source("MIT OR"), _Source("")), ["ISC", "MIT OR"]),
        # a field and the classifier of one name are said once
        (
            (
                _Source("LicenseRef-A"),
                _Source("BSD License", ("BSD License", "Other/Proprietary License")),
                _Source("GPL"),
            ),
            ["LicenseRef-A", "BSD License", "GPL"],
        ),
        # of a field and a classifier that says more, the classifier
        (
            (
                _Source("LicenseRef-A"),
                _Source("gpl", ("GNU General Public License v3 (GPLv3)",)),
                _Source("MIT"),
            ),
            ["LicenseRef-A", "GNU General Public License v3 (GPLv3)", "MIT"],
        ),
        # whether a reference is the BSD licence cannot be told
        (
            (_Source("LicenseRef-A"), _Source("MIT", ("BSD License",)), _Source("")),
            ["LicenseRef-A", "MIT", "BSD License"],
        ),
    ],
)
def test_what_the_record_holds(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    sources: tuple[_Source, ...],
    recorded: list[str],
) -> None:
    read = _check(tmp_path / "d", sources, caplog)
    assert sorted(set(read.recorded)) == sorted(recorded)
    assert not recorded or read.declared[0] == recorded[0]
    assert len(set(read.recorded[1:])) == len(read.recorded[1:])


def test_classifiers_beside_the_expression_of_a_source_dropped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A classifier beside an SPDX license expression that is itself dropped
    is dropped with it, and said."""
    sources = (_Source(""), _Source("Apache-2.0"), _Source("MIT", ("BSD License",)))
    read = _check(tmp_path / "d", sources, caplog, "License-Expression")
    assert set(read.recorded) == {"Apache-2.0", "MIT", "BSD License"}
    messages = " ".join(record.getMessage() for record in caplog.records)
    assert "BSD License" in messages


def test_a_vague_classifier_of_a_list_dropped_is_passed_over(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    listed = _Source("MIT", ("MIT License", "Other/Proprietary License"))
    read = _check(tmp_path / "d", (_Source("ISC"), listed, _Source("")), caplog)
    assert read.recorded == ["ISC", "MIT"]
    messages = [record.getMessage() for record in caplog.records]
    assert [one for one in messages if "Proprietary" in one and "passed over" in one]


@pytest.mark.parametrize(
    "names",
    [
        ("ISC License (ISCL)", "Other/Proprietary License"),
        # joined, LicenseID reads these as the one licence MPL-2.0
        (
            "GNU General Public License v3 or later (GPLv3+)",
            "Mozilla Public License 2.0 (MPL 2.0)",
            "Other/Proprietary License",
        ),
    ],
    ids=["two", "read-as-one"],
)
@pytest.mark.parametrize("place", [0, 1])
def test_a_classifier_of_a_list_recorded_is_not_passed_over(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, names: tuple[str, ...], place: int
) -> None:
    sources = [_Source("Apache-2.0"), _Source("")]
    sources.insert(place, _Source("", names))
    read = _check(tmp_path / "d", tuple(sources), caplog)
    assert ", ".join(names) in read.recorded
    assert "passed over" not in caplog.text
