# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several in-tree ``.dist-info``/``.egg-info`` of one project: one is used, as
before, and the versions of the others are in the ``conflict/1`` record.

See also: tests/extract/project/test_installed.py (which one is used, and the
``WARNING:``), tests/extract/project/test_conflict_records_installed.py (the
one used against the project's own files).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import passed_over_room
from pitloom.extract.project import read_project
from tests._author_routes import CREATED
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform


def _project(root: Path, version: str | None, **copies: str) -> Path:
    """A project stating *version* (``None``: none), with a metadata folder for
    each of *copies*: ``d1`` is ``p-1.dist-info``, ``e`` is ``p.egg-info``."""
    line = 'dynamic = ["version"]' if version is None else f'version = "{version}"'
    text = (
        '[build-system]\nrequires = ["setuptools"]\n'
        'build-backend = "setuptools.build_meta"\n'
        f'[project]\nname = "p"\n{line}\n'
    )
    (root / "pyproject.toml").write_text(text, "utf-8")
    for key, header in copies.items():
        name, file = f"p-{key[1:]}.dist-info", "METADATA"
        if key == "e":
            name, file = "p.egg-info", "PKG-INFO"
        (root / name).mkdir()
        (root / name / file).write_text(f"Name: p\n{header}\n", "utf-8")
    return root


def _written(sbom: str) -> tuple[str | None, list[dict[str, Any]], dict[str, Any]]:
    """The version of the main package, the conflict records and the
    ``version`` claim."""
    graph = json.loads(sbom)["@graph"]
    (package,) = [e for e in graph if e.get("name") == "p" and "Package" in e["type"]]
    statements = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == package["spdxId"]
    ]
    records = [one for one in statements if one["kind"] == "conflict"]
    (fields,) = [one["field"] for one in statements if one["kind"] == "fields"]
    return package.get("software_packageVersion"), records, fields.get("version", {})


_V1, _V2, _V3 = "Version: 1.0", "Version: 2.0", "Version: 3.0"


@pytest.mark.parametrize(
    ("version", "copies", "expected"),
    [
        # the folder used states the version: the tie-break picked it
        (
            None,
            {"d1": _V1, "d2": _V2, "e": _V3},
            ("tie-break", ["1.0 p-1", "2.0 p-2", "3.0 p.egg"]),
        ),
        # the project states it: its order of sources did
        ("1.0", {"d1": _V1, "e": _V3}, ("source-order", ["1.0", "3.0 p.egg"])),
        (
            "1.0",
            {"d2": _V2, "e": _V3},
            ("source-order", ["1.0", "2.0 p-2", "3.0 p.egg"]),
        ),
        # the same version, as PEP 440 compares it
        (None, {"d1": _V1, "e": "Version: 1.0.0"}, None),
        # no version stated: no candidate
        (None, {"d1": _V1, "e": "Version: UNKNOWN"}, None),
        (None, {"d1": _V1, "e": "Version:"}, None),
        (None, {"d1": _V1, "e": "Summary: s"}, None),
    ],
    ids=["tie", "own", "all", "equal", "unknown", "empty", "absent"],
)
def test_the_versions_left_out_are_recorded(
    tmp_path: Path,
    version: str | None,
    copies: dict[str, str],
    expected: tuple[str, list[str]] | None,
) -> None:
    root = _project(tmp_path, version, **copies)
    sbom = generate_project_sbom(root, creation_metadata=CREATED, offline=True)
    written, records, claim = _written(sbom)
    assert written == "1.0"
    if expected is None:
        assert (records, "rule" in claim) == ([], False)
        return
    (record,) = records
    rule, sides = expected
    names = [
        f"{one['value']} {one.get('container', '').removesuffix('-info')}".removesuffix(
            ".dist"
        ).strip()
        for one in record["candidate"]
    ]
    assert names == sides
    statuses = [one["status"] for one in record["candidate"]]
    assert statuses == ["selected"] + ["passed-over"] * (len(sides) - 1)
    assert (record["field"], record["rule"]) == ("version", {"version": rule})
    assert claim["rule"] == rule
    path = tmp_path / "o.json"
    path.write_text(sbom, "utf-8")
    assert_spdx3_valid(path)


@pytest.mark.parametrize("version", [None, "1.0"], ids=["tie", "own"])
def test_a_folder_of_another_package_is_no_copy(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], version: str | None
) -> None:
    """Named for the project, first or last in the order, its ``METADATA`` that
    of another: left out before the versions are compared, with one line."""
    root = _project(tmp_path, version, d1=_V1, d2=_V2, d0=_V3, d3=_V3)
    for folder in ("p-0.dist-info", "p-3.dist-info"):
        (root / folder / "METADATA").write_text(f"Name: loom-other\n{_V3}\n", "utf-8")
    sbom = generate_project_sbom(root, creation_metadata=CREATED, offline=True)
    written, (record,), _claim = _written(sbom)
    assert written == "1.0"
    assert [one["value"] for one in record["candidate"]] == ["1.0", "2.0"]
    assert "loom-other" not in sbom and '"3.0"' not in sbom
    err = capsys.readouterr().err
    assert err.count("[installed-metadata-unusable") == 2


@pytest.mark.parametrize("used", ["Summary: s", "Version: UNKNOWN"])
def test_no_version_that_stands_no_record(tmp_path: Path, used: str) -> None:
    """The folder used states none: that of a folder left out is not taken."""
    metadata = read_project(_project(tmp_path, None, d1=used, e=_V3))[0]
    assert metadata.version is None
    assert "version" not in metadata.field_conflicts


def test_the_licence_of_a_copy_left_out_changes_nothing(tmp_path: Path) -> None:
    root = _project(tmp_path, None, d1=f"{_V1}\nLicense: MIT", e=f"{_V1}\nLicense: ISC")
    metadata = read_project(root)[0]
    assert metadata.license_name == "MIT"
    assert "ISC" not in str(metadata.stated_licences)
    assert not metadata.field_conflicts


@pytest.mark.parametrize(
    ("cap", "limit", "version", "listed"),
    [
        ("PASSED_OVER_CAP", 2, None, ["1.0", "2.0", "3.0"]),
        ("PASSED_OVER_CAP", 2, "1.0", ["1.0", "2.0", "3.0"]),
        ("PASSED_OVER_CHARS_CAP", 5, None, ["1.0", "2.0"]),
        ("PASSED_OVER_CHARS_CAP", 2, None, None),
        ("PASSED_OVER_CHARS_CAP", 2, "1.0", ["1.0"]),
    ],
    ids=["entries", "own", "chars", "none", "own-none"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-locals
def test_the_versions_past_the_cap_are_counted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cap: str,
    limit: int,
    version: str | None,
    listed: list[str] | None,
) -> None:
    """A record the folder used has already says it too."""
    small = replace(getattr(passed_over_room, cap), limit=limit)
    monkeypatch.setattr(passed_over_room, cap, small)
    more = {f"d{number}": f"Version: {number}.0" for number in range(2, 6)}
    first = "Version: 6.0" if version else _V1
    root = _project(tmp_path, version, d1=first, **more)
    sbom = generate_project_sbom(root, creation_metadata=CREATED, offline=True)
    records = _written(sbom)[1]
    err = capsys.readouterr().err
    assert err.count("other values kept in conflict records") == 1
    if listed is None:
        assert not records
        return
    (record,) = records
    kept, *rest = record["candidate"]
    values = [one["value"] for one in (kept, *rest)]
    assert [one for one in values if one != "6.0"] == listed
    assert kept["note"] == f"{5 - len(listed)} more value(s) of the field not listed"
