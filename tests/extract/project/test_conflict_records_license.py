# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed record of a licence that one source of a project states over
another (step 8 Q14, ruled 2026-12-21, B): the one kept ``selected`` in
``license_declared`` by ``source-order``, the other ``passed-over``, each
a claim its entry keeps.

See also: test_conflict_records.py (name and version, the SBOM),
tests/core/claim/test_check_selected_declared.py (the check),
tests/core/test_legacy_entry.py (the entry that keeps its claim).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.field_conflict import TypedConflict, conflict_candidates
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from tests.extract.project._conflict_record_support import labels, the_record

pytestmark = pytest.mark.platform

_MIT_FILE = (
    Path(__file__).parents[2] / "fixtures" / "license-texts" / "attrs-26.1.0-LICENSE"
)


def _write(root: Path, files: dict[str, str]) -> ProjectMetadata:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(text.encode())
    return read_project(root, quiet=True)[0]


def _setup(cfg: str, py: str) -> dict[str, str]:
    return {
        "setup.cfg": f"[metadata]\nname = p\nversion = 1.0\n{cfg}\n",
        "setup.py": f"from setuptools import setup\nsetup({py})\n",
    }


def _pkg_info(licence: str) -> dict[str, str]:
    head = "Metadata-Version: 2.1\nName: p\nVersion: 1.0\n"
    return {"p.egg-info/PKG-INFO": f"{head}{licence}\n"}


def _project(table: str) -> dict[str, str]:
    return {"pyproject.toml": f'[project]\nname = "p"\nversion = "1.0"\n{table}\n'}


_POETRY = (
    '[tool.poetry]\nname = "p"\nversion = "1.0"\ndescription = ""\n'
    'authors = []\nlicense = "MIT"\n[build-system]\n'
    'requires = ["poetry-core"]\nbuild-backend = "poetry.core.masonry.api"\n'
)
_CLASSIFIER = "License :: OSI Approved :: MIT License"
_MANIFEST, _CORE = cm.KIND_MANIFEST, cm.KIND_CORE_METADATA


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            _setup("license = Apache-2.0", "license='MIT'"),
            [
                ("MIT", "setup.py", _MANIFEST, "license"),
                ("Apache-2.0", "setup.cfg", _MANIFEST, "metadata.license"),
            ],
        ),
        (  # a licence field stands over a classifier, whichever file has it
            _setup("license = Apache-2.0", f"classifiers=['{_CLASSIFIER}']"),
            [
                ("Apache-2.0", "setup.cfg", _MANIFEST, "metadata.license"),
                ("MIT License", "setup.py", _MANIFEST, "classifiers"),
            ],
        ),
        (
            {**_project('license = "MIT"'), **_pkg_info("License: Apache-2.0")},
            [
                ("MIT", "pyproject.toml", _MANIFEST, "project.license"),
                ("Apache-2.0", "PKG-INFO", _CORE, "License"),
            ],
        ),
        (
            {
                **_project('license = {text = "Apache-2.0"}'),
                **_pkg_info(f"Classifier: {_CLASSIFIER}"),
            },
            [
                ("Apache-2.0", "pyproject.toml", _MANIFEST, "project.license.text"),
                ("MIT License", "PKG-INFO", _CORE, "Classifier"),
            ],
        ),
        (
            {
                "pyproject.toml": _POETRY,
                **_pkg_info("License-Expression: BSD-3-Clause"),
            },
            [
                ("MIT", "pyproject.toml", _MANIFEST, "tool.poetry.license"),
                ("BSD-3-Clause", "PKG-INFO", _CORE, "License-Expression"),
            ],
        ),
        (
            {**_project('license = "NONE"'), **_pkg_info("License: MIT")},
            [
                ("NONE", "pyproject.toml", _MANIFEST, "project.license"),
                ("MIT", "PKG-INFO", _CORE, "License"),
            ],
        ),
    ],
    ids=["py-kept", "cfg-kept", "static-kept", "classifier", "poetry", "none-kept"],
)
def test_a_licence_stated_over_another_is_a_typed_record(
    files: dict[str, str], expected: list[tuple[str, ...]], tmp_path: Path
) -> None:
    metadata = _write(tmp_path, files)
    held = metadata.field_conflicts["license"]
    record = the_record(held)  # selected, license_declared, source-order
    found = []
    for candidate in record.candidates:
        source = candidate.claim.source
        assert source is not None
        assert (candidate.claim.asserter, candidate.claim.basis) == (
            "originator",
            "declared",
        )
        found.append(
            (candidate.claim.value, source.label, source.kind, source.location)
        )
    assert found == expected
    # The record written: the entry of the licence kept, first.
    written = conflict_candidates(held)
    assert [c["value"] for c in written] == [value for value, *_ in expected]
    assert written[0].get("source", "") == metadata.provenance["license"]
    assert {c["role"] for c in written} == {"declared"}


def test_a_matched_licence_text_keeps_its_match(tmp_path: Path) -> None:
    """The text of a ``license`` table that LicenseID matched: its
    candidate says so."""
    text = _MIT_FILE.read_bytes().decode()
    table = f"license = {{text = '''{text}'''}}"
    metadata = _write(tmp_path, {**_project(table), **_pkg_info("License: 0BSD")})
    record = the_record(metadata.field_conflicts["license"])
    kept = record.candidates[0]
    assert (kept.claim.value, kept.claim.method) == ("MIT", cm.MATCHED)
    assert kept.claim.technique == cm.TECHNIQUE_LICENSE_TEXT
    assert (kept.claim.tool or "").startswith("licenseid")


def test_a_passed_over_licence_of_two_claims_is_a_typed_record(
    tmp_path: Path,
) -> None:
    """The licence kept over the installed one is held with two claims, the
    family ``setup.py`` agrees on: its record has the first."""
    files = _setup("license = BSD-3-Clause", "license='BSD License'")
    metadata = _write(tmp_path, {**files, **_pkg_info("License: MIT")})
    entry = metadata.provenance["license"]
    assert isinstance(entry, ReadEntry) and len(entry.claims) == 2
    (held,) = metadata.field_conflicts["license"]
    assert isinstance(held, TypedConflict)
    assert labels(the_record((held,)))[0] == ("BSD-3-Clause", "setup.cfg")


def test_three_sources_one_of_them_agreeing(tmp_path: Path) -> None:
    """``setup.cfg``'s licence, kept over ``setup.py``'s classifier, stands
    over the installed one too: one record of three candidates."""
    files = _setup("license = Apache-2.0", f"classifiers=['{_CLASSIFIER}']")
    metadata = _write(tmp_path, {**files, **_pkg_info("License: 0BSD")})
    (held,) = metadata.field_conflicts["license"]
    assert labels(the_record((held,))) == [
        ("Apache-2.0", "setup.cfg"),
        ("MIT License", "setup.py"),
        ("0BSD", "PKG-INFO"),
    ]
    written = conflict_candidates([held])
    assert [c["value"] for c in written] == [
        "Apache-2.0",
        "MIT License",
        "0BSD",
    ]
