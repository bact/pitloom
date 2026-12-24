# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence of a project whose ``setup.py``, ``setup.cfg`` and installed
``PKG-INFO`` each state one.

See also: test_license_two_sources.py (the cases of two sources).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import NamedTuple

import pytest

from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._license_graph import project_graph
from tests._root_licence import said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]


class Three(NamedTuple):
    """The licence each source states, and the answer: the one declared, the
    one concluded, the file a ``metadata-conflict`` names, and the licences
    the record holds; *lists_isc*, the source that also has the ISC
    classifier."""

    setup_py: str
    setup_cfg: str
    installed: str
    declared: str
    concluded: str | None
    file: str | None = None
    recorded: tuple[str, ...] = ()
    lists_isc: str | None = None


_CASES = {
    # a source that names no licence gives way, and the record holds it
    "nameless-last": Three(
        "BSD-3-Clause",
        "BSD",
        "Dual",
        "BSD-3-Clause",
        "BSD-3-Clause",
        recorded=("BSD-3-Clause", "Dual"),
    ),
    "nameless-between": Three(
        "BSD-3-Clause",
        "Dual",
        "BSD",
        "BSD-3-Clause",
        "BSD-3-Clause",
        recorded=("BSD-3-Clause", "Dual"),
    ),
    "nameless-first": Three(
        "See LICENSE",
        "Dual",
        "MIT",
        "MIT",
        "MIT",
        recorded=("Dual", "MIT", "See LICENSE"),
    ),
    "nameless-first-and-a-family": Three(
        "BSD",
        "See LICENSE",
        "BSD-3-Clause",
        "BSD-3-Clause",
        "BSD-3-Clause",
        recorded=("BSD-3-Clause", "See LICENSE"),
    ),
    "nameless-first-and-two": Three(
        "See LICENSE",
        "MIT",
        "GPL",
        "MIT",
        None,
        "setup.cfg",
        ("GPL", "MIT", "See LICENSE"),
    ),
    "installed-kept": Three(
        "Dual",
        "See LICENSE",
        "MIT or GPL",
        "MIT or GPL",
        None,
        recorded=("Dual", "MIT or GPL", "See LICENSE"),
    ),
    # a source that differs in itself hides no licence of another
    "one-differs-in-itself": Three(
        "MIT",
        "GPL-3.0-only",
        "Zlib",
        "MIT",
        None,
        "setup.py",
        ("GPL-3.0-only", "ISC", "MIT", "Zlib"),
        "setup_py",
    ),
    "a-later-one-differs-in-itself": Three(
        "Zlib",
        "MIT",
        "Zlib",
        "Zlib",
        None,
        "setup.py",
        ("ISC", "MIT", "Zlib"),
        "setup_cfg",
    ),
    "the-installed-one-differs-in-itself": Three(
        "Dual",
        "See LICENSE",
        "MIT",
        "MIT",
        None,
        "demo.egg-info/PKG-INFO",
        ("Dual", "ISC", "MIT", "See LICENSE"),
        "installed",
    ),
    # a conflict two readers found hides no licence of the third
    "apart-and-a-conflict": Three(
        "GPL", "BSD", "MIT", "GPL", None, "setup.py", ("BSD", "GPL", "MIT")
    ),
    "a-conflict-and-apart": Three(
        "BSD", "MIT", "GPL", "BSD", None, "setup.py", ("BSD", "GPL", "MIT")
    ),
    "nameless-beside-a-conflict": Three(
        "GPL", "Dual", "Zlib", "GPL", None, None, ("Dual", "GPL", "Zlib")
    ),
    "one-more-precise-of-a-conflict": Three(
        "GPL-3.0",
        "GPL-3.0-or-later",
        "MIT",
        "GPL-3.0",
        None,
        None,
        ("GPL-3.0", "MIT"),
    ),
    # the first agrees with each of two that differ
    "members-of-a-family": Three(
        "BSD",
        "BSD-3-Clause",
        "BSD-2-Clause",
        "BSD-3-Clause",
        None,
        "setup.cfg",
        ("BSD-2-Clause", "BSD-3-Clause"),
    ),
}


_ISC = "License :: OSI Approved :: ISC License (ISCL)"


@pytest.mark.parametrize("name", _CASES)
def test_three_sources(
    name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    case = _CASES[name]
    listed = {case.lists_isc: _ISC}
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\n"
        f"setup(name='demo', version='1.0', license={case.setup_py!r}, "
        f"classifiers={[listed.get('setup_py', '')]!r})\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nlicense = {case.setup_cfg}\n"
        f"classifiers =\n    {listed.get('setup_cfg', '')}\n",
        encoding="utf-8",
    )
    (tmp_path / "demo.egg-info").mkdir()
    (tmp_path / "demo.egg-info" / "PKG-INFO").write_text(
        f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nLicense: {case.installed}\n"
        f"Classifier: {listed.get('installed', '')}\n",
        encoding="utf-8",
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata = read_project(tmp_path)[0]
        assert len({s.source.label for s in metadata.stated_licences}) == 3
        found = said(project_graph(metadata))
    assert found.declared == [case.declared]
    assert found.concluded == ([] if case.concluded is None else [case.concluded])
    assert found.conflicts == ([list(case.recorded)] if case.recorded else [])
    lines = [text for code, text in coded(caplog) if code == "metadata-conflict"]
    subjects = [line.split(": ")[0] for line in lines]
    assert [one for one in subjects if one.startswith("FILE=")] == (
        [] if case.file is None else [f"FILE={case.file}"]
    )
    # none that a source states is left out unsaid
    told = [*found.declared, *case.recorded, *(text for _, text in coded(caplog))]
    for value in (case.setup_py, case.setup_cfg, case.installed):
        assert any(value.removesuffix("-or-later") in one for one in told)
