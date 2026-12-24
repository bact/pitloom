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

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_FIELDS = (
    *("", "MIT", "ISC", "Apache-2.0", "Zlib", "BSD-2-Clause", "GPL-3.0-only"),
    *("BSD", "GPL", "gpl", "GPL License", "MIT/X11", "Dual", "See LICENSE"),
    *("MIT OR ISC", "MIT AND Apache-2.0", "MIT or GPL"),
    *("Zlib AND BSD AND GPL", "MIT AND (BSD OR GPL)"),
)
_TROVES = (
    *("MIT License", "ISC License (ISCL)", "Apache Software License"),
    *("BSD License", "GNU General Public License v3 (GPLv3)"),
)
_LICENCES = {
    "MIT": r"\bMIT\b",
    "ISC": r"\bISCL?\b",
    "Apache": r"\bApache\b",
    "Zlib": r"\bZlib\b",
    "BSD": r"\bBSD\b",
    "GPL": r"(?i)\bGPL",
}


class _Source(NamedTuple):
    field: str
    listed: tuple[str, ...] = ()

    @property
    def troves(self) -> list[str]:
        return [f"License :: OSI Approved :: {name}" for name in self.listed]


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


def _read(root: Path) -> _Read:
    metadata = read_project(root)[0]
    found = read_root_licences(metadata)
    held = found.conflicts_in(metadata).field_conflicts.get("license", ())
    concluded = found.concluded
    entries = [str(one.entry) for one in (*found.declared, concluded) if one]
    return _Read(
        None if concluded is None else concluded.value,
        [str(one["value"]) for one in conflict_candidates(held)],
        [one.value for one in found.declared],
        " ".join(entries),
    )


def _check(
    root: Path,
    sources: tuple[_Source, ...],
    caplog: pytest.LogCaptureFixture,
    header: str = "License",
) -> _Read:
    _write(root, sources, header)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(root)
    messages = [record.getMessage() for record in caplog.records]
    stated = _named(*(text for one in sources for text in (one.field, *one.listed)))
    kept = _named(*read.declared, *read.recorded, read.provenance, *messages)
    assert stated <= kept, (sources, read)
    assert not (read.concluded and read.recorded), (sources, read)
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
        # a more precise form of the licence kept is not dropped
        ((_Source("BSD"), _Source("MIT"), _Source("BSD-2-Clause")), ["BSD", "MIT"]),
        ((_Source("GPL"), _Source("gpl"), _Source("GPL License")), []),
        ((_Source("GPL"), _Source("GPL+"), _Source("")), ["GPL", "GPL+"]),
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
