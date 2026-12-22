# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A placeholder (``UNKNOWN``, ``NOASSERTION``) that ``setup.py`` or
``setup.cfg`` states never conflicts with the other file's real or none
value: it gives way, with no conflict and no line (value-strength.md,
rule 2; ruled 2026-12-22, "UNKNOWN never conflicts").

See also: test_conflict_records.py (the conflicts that are recorded),
test_conflict_records_installed.py (the installed site's placeholders),
test_field_agreement.py (the rule itself).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract.project.setuptools import read_setuptools
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform


@pytest.mark.parametrize(
    ("cfg", "py", "name", "source"),
    [
        ("name = demo", "name='UNKNOWN'", "demo", "setup.cfg"),
        ("name = demo", "name=' UNKNOWN '", "demo", "setup.cfg"),
        ("name = UNKNOWN", "name='demo'", "demo", "setup.py"),
        # two placeholders: the order of the files settles it
        ("name = UNKNOWN", "name='UNKNOWN'", "UNKNOWN", "setup.py"),
        # alone: kept, as before
        ("", "name='UNKNOWN'", "UNKNOWN", "setup.py"),
    ],
    ids=["py-placeholder", "py-placeholder-spaces", "cfg-placeholder", "both", "alone"],
)
def test_a_placeholder_name_gives_way(
    cfg: str, py: str, name: str, source: str, tmp_path: Path
) -> None:
    write_project(tmp_path, f"[metadata]\n{cfg}\n", f"{py}, version='1'")
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert metadata.name == name
    assert metadata.provenance["name"].startswith(f"Source: {source} ")
    assert not metadata.field_conflicts


def test_a_lower_case_unknown_name_is_a_name(tmp_path: Path) -> None:
    """Only the exact ``UNKNOWN`` is the placeholder: ``unknown`` is a
    real name, so it still conflicts with another, ``setup.py``'s kept."""
    write_project(tmp_path, "[metadata]\nname = demo\n", "name='unknown', version='1'")
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert metadata.name == "unknown"
    assert list(metadata.field_conflicts) == ["name"]


def test_a_placeholder_name_gives_way_with_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No ``metadata-conflict`` line, nor any other (as for the version's
    placeholder that gave way, step 8 Q15)."""
    write_project(tmp_path, "[metadata]\nname = demo\n", "name='UNKNOWN', version='1'")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata, _ = read_setuptools(tmp_path)
    assert metadata.name == "demo"
    assert not caplog.records


@pytest.mark.parametrize(
    ("cfg", "py", "licence"),
    [
        ("license = MIT", "license='UNKNOWN'", "MIT"),
        ("license = MIT", "license='NOASSERTION'", "MIT"),
        ("license = UNKNOWN", "license='MIT'", "MIT"),
        ("license = NONE", "license='UNKNOWN'", "NONE"),
        ("license = UNKNOWN", "license='NONE'", "NONE"),
        ("license = NOASSERTION", "license='UNKNOWN'", "UNKNOWN"),
    ],
    ids=["py-unknown", "py-noassertion", "cfg-unknown", "none-cfg", "none-py", "both"],
)
def test_a_placeholder_licence_gives_way(
    cfg: str, py: str, licence: str, tmp_path: Path
) -> None:
    write_project(tmp_path, f"[metadata]\nname = p\n{cfg}\n", f"{py}, version='1'")
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert metadata.license_name == licence
    assert not metadata.field_conflicts


@pytest.mark.parametrize(
    ("cfg", "py", "authors"),
    [
        ("author = Ann", "author='UNKNOWN'", [{"name": "Ann"}]),
        ("author = UNKNOWN", "author='Bob'", [{"name": "Bob"}]),
        (
            "author_email = a@x.org",
            "author_email='UNKNOWN'",
            [{"email": "a@x.org"}],
        ),
        ("author = UNKNOWN", "author='UNKNOWN'", []),
    ],
    ids=["py-author", "cfg-author", "py-email", "both"],
)
def test_a_placeholder_author_gives_way(
    cfg: str, py: str, authors: list[dict[str, str]], tmp_path: Path
) -> None:
    write_project(tmp_path, f"[metadata]\nname = p\n{cfg}\n", f"{py}, version='1'")
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert metadata.authors == authors
    assert not metadata.field_conflicts
