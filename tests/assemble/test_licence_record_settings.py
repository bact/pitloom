# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence conflict record beside the two licence settings, for a project
and its dependency: the licence concluded in it is the one of the SBOM
whatever ``license-variant`` makes of it, and the files that
``read-dependency-license-files`` reads are candidates.

See also: test_licence_settings.py (the settings) and
test_licence_conflict_records.py (the record).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from tests import _installed_dependency as dep
from tests._root_licence import main_package, said
from tests.assemble._licence_conflict_cases import APACHE, SOLE, TROVE
from tests.assemble._licence_conflict_records import (
    CONCLUDED,
    DECLARED,
    Side,
    Wanted,
    concluded,
    differ,
    graded,
    kept,
    missing,
    passed,
    stands,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_DEFAULT = cm.CONCLUSION_VARIANT_DEFAULT
_OTHER = f"{TROVE}{APACHE}"
_FILE = f"{dep.INFO}/{dep.LICENSE}"
_LABELS = ("pyproject.toml", "installed metadata")


def _graph(
    tmp: Path, licence: str, headers: str, data: bytes, **settings: Any
) -> tuple[list[dict[str, Any]], tuple[str, str]]:
    """The SBOM of a project of *licence* and the classifier that differs,
    and of its dependency of *headers* and the licence file *data*; and the
    ids of the two."""
    root = tmp / "p"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "demo"\nversion = "1"\nlicense = "{licence}"\n'
        f'classifiers = ["{_OTHER}"]\ndependencies = ["{dep.DEP}==1.0"]\n',
        encoding="utf-8",
    )
    with pytest.MonkeyPatch.context() as patch:
        tree = dep.install(tmp / "site", headers, {dep.LICENSE: data})
        patch.syspath_prepend(str(tree))
        text = generate_project_sbom(root, offline=True, **settings)
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    return graph, (main_package(graph), dep.package_id(graph))


@pytest.mark.parametrize("stated", ["GPL-2.0", "GPL-2.0 OR MIT"], ids=["id", "choice"])
@pytest.mark.parametrize(
    ("variant", "told", "rule"),
    [
        ("only", "GPL-2.0-only", _DEFAULT),
        ("or-later", "GPL-2.0-or-later", _DEFAULT),
        ("none", "GPL-2.0", SOLE),
    ],
)
def test_the_record_has_the_variant_concluded(
    variant: str, told: str, rule: str, stated: str, tmp_path: Path
) -> None:
    headers = f"License-Expression: {stated}\nClassifier: {_OTHER}\n"
    graph, packages = _graph(tmp_path, stated, headers, b"", license_variant=variant)
    value = stated.replace("GPL-2.0", told)
    for package, label in zip(packages, _LABELS, strict=True):
        sides = (concluded(value, rule), kept(stated, label), passed(APACHE, label))
        rules = {DECLARED: cm.RULE_SOURCE_ORDER, CONCLUDED: rule}
        lacks = missing(graph, package, Wanted(sides, rules, {}, None))
        assert not lacks, "\n".join(lacks)
        assert said(graph, package).concluded == [value]


@pytest.mark.parametrize("read", [False, True], ids=["by-default", "files-read"])
def test_a_file_the_setting_reads_is_a_candidate(read: bool, tmp_path: Path) -> None:
    """By default the licence stated is concluded and the file is not read."""
    graph, (_, package) = _graph(
        tmp_path,
        "MIT",
        "License-Expression: MIT\n",
        b"Apache-2.0\n",
        read_dependency_license_files=read,
    )
    sides: tuple[Side, ...] = (
        stands("MIT", "installed metadata"),
        stands("Apache-2.0", _FILE),
    )
    record = differ(*sides, grades=graded("MIT", "Apache-2.0")) if read else None
    lacks = missing(graph, package, record)
    assert not lacks, "\n".join(lacks)
    assert said(graph, package).concluded == ([] if read else ["MIT"])
