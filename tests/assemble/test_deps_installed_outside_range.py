# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed version that does not meet the declared range: it stands, with a
``WARNING:`` and a conflict record.

See also: test_deps_pin_not_here.py (a requirement for another environment),
test_dep_version_record.py (the same against a lock).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._dep_groups import DependencyGroup, group_dependencies
from pitloom.assemble.spdx3._dep_version_record import version_conflict, version_entry
from pitloom.core import claim as cm
from pitloom.core.field_conflict import UntypedConflict
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin, lock_provenance
from tests._code_records import coded

pytestmark = pytest.mark.platform  # files

_CODE = "dependency-pin-conflict"
_LISTING = claims_entry(
    cm.Claim(
        field="dependencies",
        source=cm.SourceRef(label="pyproject.toml", kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
)
_LOCK = lock_provenance(LockOrigin("pylock.toml", "resolved_lockfile"))


def _install(site: Path, version: str) -> None:
    info = site / "loomdep-1.dist-info"
    info.mkdir(parents=True)
    text = f"Metadata-Version: 2.1\nName: loomdep\nVersion: {version}\n"
    (info / "METADATA").write_bytes(text.encode())


def _group(deps: list[str], locks: dict[str, str] | None = None) -> DependencyGroup:
    (group,) = group_dependencies(deps, "demo", locked_versions=locks).groups
    return group


@pytest.mark.parametrize(
    ("dep", "installed", "dropped"),
    [
        ("loomdep<1", "6.0.5", "loomdep<1"),
        ("loomdep<1", "0.9", None),
        ("loomdep>=6", "6.0rc1", "loomdep>=6"),
        ("loomdep>=5", "6.0rc1", None),
        ("loomdep", "6.0.5", None),
        # Of another environment, or here.
        ('loomdep<1; python_version < "3"', "6.0.5", None),
        (
            'loomdep<1; python_version >= "3"',
            "6.0.5",
            'loomdep<1; python_version >= "3"',
        ),
        # A dropped placeholder leaves the other clauses.
        ("loomdep===UNKNOWN,<1", "6.0.5", "<1"),
        # Nothing certain to compare.
        ("loomdep<1", "six dot oh", None),
        ("loomdep<1; bad @ marker", "6.0.5", None),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_an_installed_version_outside_the_range_is_kept_and_said(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    dep: str,
    installed: str,
    dropped: str | None,
) -> None:
    _install(tmp_path, installed)
    monkeypatch.syspath_prepend(str(tmp_path))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        group = _group([dep])
    assert group.version == installed
    said = [text for code, text in coded(caplog) if code == _CODE]
    assert said == (
        []
        if dropped is None
        else [
            "PACKAGE=loomdep: installed version does not satisfy the declared "
            f"constraint; kept the installed {installed!r}, dropped the declared "
            f"{dropped!r}"
        ]
    )
    assert (group.declared[0].conflict is None) is (dropped is None)


@pytest.mark.parametrize(
    ("deps", "said", "conflicts", "versions"),
    [
        # Said once per range, of any spelling of the name, the version and
        # any marker.
        (
            ["loomdep<1", "LoomDep<1.0", 'loomdep<1; extra == "a"', "loomdep<2"],
            ["loomdep<1", "loomdep<2"],
            4,
            ["6.0.5"],
        ),
        # The pin is what the project asks for: the range joins its package.
        (["loomdep<1", "loomdep==0.5"], [], 0, ["0.5"]),
        (["loomdep==0.5", "loomdep<1"], [], 0, ["0.5"]),
        (["loomdep==0.5", 'loomdep<1; extra == "b"'], [], 0, ["0.5"]),
        (["loomdep==0.6", "loomdep==0.5", "loomdep<1"], [], 0, ["0.6", "0.5"]),
        # A pin that does not meet the range, is of another environment, of an
        # extra or a placeholder, or of another package, says nothing of it.
        (["loomdep<1", "loomdep==1.5"], ["loomdep<1"], 1, ["6.0.5", "1.5"]),
        (
            ['loomdep==0.5; python_version < "3"', "loomdep<1"],
            ["loomdep<1"],
            1,
            ["0.5", "6.0.5"],
        ),
        (
            ['loomdep==0.5; extra == "a"', 'loomdep<1; extra == "b"'],
            ['loomdep<1; extra == "b"'],
            1,
            ["0.5", "6.0.5"],
        ),
        (["loomdep===UNKNOWN", "loomdep<1"], ["loomdep<1"], 1, None),
        (["other==0.5", "loomdep<1"], ["loomdep<1"], 1, None),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_range_beside_its_siblings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    deps: list[str],
    said: list[str],
    conflicts: int,
    versions: list[str] | None,
) -> None:
    _install(tmp_path, "6.0.5")
    monkeypatch.syspath_prepend(str(tmp_path))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = group_dependencies(deps, "demo")
    lines = [text for code, text in coded(caplog) if code == _CODE]
    dropped = [text.partition("dropped the declared ")[2] for text in lines]
    assert dropped == [repr(one) for one in said]
    held = [one for group in found.groups for one in group.declared if one.conflict]
    assert len(held) == conflicts
    assert sum(one.conflict is not None for one in found.resolved) == conflicts
    if versions is not None:
        assert [group.version for group in found.groups] == versions


def test_the_record_names_no_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also beside a lock of other packages; no project pinned the version, so
    it is no ``explicit-pin``."""
    _install(tmp_path, "6.0.5")
    monkeypatch.syspath_prepend(str(tmp_path))
    group = _group(["loomdep<1", "loomdep[x]<2", "loomdep"], {"other": "1"})
    held = version_conflict(group, _LISTING, _LOCK)
    assert isinstance(held, cm.ConflictRecord)
    assert not cm.conflict_problems(held)
    assert held.rules == (("version", cm.RULE_SOURCE_ORDER),)
    assert [(c.claim.value, c.claim.kind, c.status) for c in held.candidates] == [
        ("6.0.5", "environment", "selected"),
        ("<1", "manifest", "passed-over"),
        ("<2", "manifest", "passed-over"),
    ]
    assert "Rule: source-order" in str(version_entry(group, _LISTING, _LOCK))


def test_a_pin_of_the_installed_version_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lock, of other packages, does not agree with it."""
    _install(tmp_path, "6.0.5")
    monkeypatch.syspath_prepend(str(tmp_path))
    group = _group(["loomdep[x]<1", "loomdep==6.0.5"], {"other": "1"})
    held = version_conflict(group, _LISTING, _LOCK)
    assert isinstance(held, cm.ConflictRecord)
    assert held.rules == (("version", cm.RULE_EXPLICIT_PIN),)
    first = held.candidates[0].claim
    assert (first.value, first.kind, first.agrees) == ("6.0.5", "manifest", ())


def test_a_list_of_no_claim_keeps_both_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A library caller's own words: as ``conflict/1`` states it."""
    _install(tmp_path, "6.0.5")
    monkeypatch.syspath_prepend(str(tmp_path))
    held = version_conflict(_group(["loomdep<1"]), "Source: mine", "")
    assert isinstance(held, UntypedConflict)
    assert [(c["value"], c["role"]) for c in held.candidates] == [
        ("<1", "declared"),
        ("6.0.5", "detected"),
    ]
    assert "installed metadata" in held.candidates[1].get("source", "")


def test_the_document(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _install(tmp_path / "site", "6.0.5")
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    project = tmp_path / "p"
    project.mkdir()
    (project / "demo.py").write_bytes(b"")
    (project / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        b'version = "1"\ndependencies = ["loomdep<1"]\n'
    )
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        text = generate_project_sbom(project, offline=True)
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    (package,) = [e for e in graph if e.get("name") == "loomdep"]
    assert package["software_packageVersion"] == "6.0.5"
    records = [
        json.loads(e["statement"])
        for e in graph
        if e.get("subject") == package["spdxId"] and '"conflict"' in e["statement"]
    ]
    (record,) = records
    assert [c["value"] for c in record["candidate"]] == ["6.0.5", "<1"]
    assert [code for code, _ in coded(caplog)].count(_CODE) == 1
