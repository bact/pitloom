# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package whose hash the lock has, and whose author and licence its installed
copy states, is not looked up on PyPI; the SBOM is the same.

See also: tests/assemble/test_deps_prefetch_groups.py (what is looked up of the
others), tests/assemble/test_pypi_no_answer.py (the run of lookups).
"""

# pylint: disable=protected-access

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _document_locked_deps, deps_pypi
from pitloom.assemble.spdx3._dep_groups import group_dependencies
from pitloom.assemble.spdx3._dep_local_fields import seems_filled_locally
from pitloom.core.bounded_calls import NoAnswerError
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.locked_hash import LockedHash
from pitloom.core.project import ProjectMetadata
from tests._assembling import build

_CREATED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_FULL = "Author: Ann\nLicense: MIT\n"


def _install(
    root: Path, monkeypatch: pytest.MonkeyPatch, headers: str, *names: str
) -> None:
    for name in names:
        info = root / "site" / f"{name.replace('-', '_')}-1.0.dist-info"
        info.mkdir(parents=True)
        (info / "METADATA").write_bytes(
            f"Metadata-Version: 2.1\nName: {name}\n{headers}".encode()
        )
    monkeypatch.syspath_prepend(str(root / "site"))


def _sbom(
    declared: list[str], locked: list[str], hashes: list[str], *, offline: bool = False
) -> str:
    return build(
        DocumentModel(
            project=ProjectMetadata(
                name="demo",
                version="1.0",
                dependencies=declared,
                locked_dependencies=locked,
                locked_dependency_hashes={
                    name: LockedHash("a" * 64) for name in hashes
                },
            ),
            creation_metadata=_CREATED,
        ),
        offline=offline,
    ).to_json()


@pytest.fixture(name="asked")
def _asked(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The names looked up; each has a record with every field."""
    asked: list[str] = []

    def answer(name: str, _version: str | None) -> dict[str, Any]:
        asked.append(name)
        return {
            "info": {"author": "Pat", "license_expression": "Zlib"},
            "urls": [{"digests": {"sha256": "b" * 64}}],
        }

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", answer)
    return asked


@pytest.mark.parametrize("declared", [["loom-a>=1"], []], ids=["declared", "locked"])
@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        (f"Version: 1.0\n{_FULL}", (True, False)),
        ("Version: 1.0.0\nMaintainer-email: a@b.org\nLicense: MIT\n", (True, False)),
        (
            "Version: 1.0\nAuthor-email: a@b.org\nLicense-Expression: MIT\n",
            (True, False),
        ),
        (
            "Version: 1.0\nMaintainer: Ann\n"
            "Classifier: Topic :: X\n"
            "Classifier: License :: OSI Approved :: MIT License\n",
            (True, False),
        ),
        (
            "Version: 1.0\nAuthor: Ann\nClassifier: License :: OSI Approved\n",
            (True, True),
        ),
        ("Version: 1.0\nLicense: MIT\n", (False, True)),
        ("Version: 1.0\nAuthor: UNKNOWN\nLicense: MIT\n", (False, True)),
        ("Version: 1.0\nAuthor: Ann\n", (False, True)),
        ("Version: 1.0\nAuthor: Ann\nLicense: UNKNOWN\n", (False, True)),
        ("Version: 1.0\nAuthor: Ann\nClassifier: Topic :: X\n", (False, True)),
        (f"Version: 2.0\n{_FULL}", (False, True)),
        (None, (False, True)),
    ],
    ids=(
        "full respelled address classifier names-none no-author unset-author "
        "no-licence unset-licence other-classifier other-version absent"
    ).split(),
)
def test_a_package_its_local_sources_fill_is_not_looked_up(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    asked: list[str],
    declared: list[str],
    headers: str | None,
    expected: tuple[bool, bool],
) -> None:
    """*expected*: whether what is stated seems to fill it, before the package is
    built, and whether it is looked up."""
    seems, looked_up = expected
    if headers is not None:
        _install(tmp_path, monkeypatch, headers, "loom-a")
    (group,) = group_dependencies(["loom-a==1.0"], "demo").groups
    hashes = {"loom-a": LockedHash("a" * 64)}
    assert seems_filled_locally(group, hashes, None) is seems

    made = _sbom(declared, ["loom-a==1.0"], ["loom-a"])
    assert asked == ["loom-a"] * looked_up
    asked.clear()
    monkeypatch.setattr(_document_locked_deps, "seems_filled_locally", lambda *_: False)
    assert _sbom(declared, ["loom-a==1.0"], ["loom-a"]) == made
    assert asked == ["loom-a"]


@pytest.mark.parametrize(
    ("declared", "hashes"),
    [(["loom-a"], []), (["loom-a==1.0"], ["loom-a"])],
    ids=["no-hash", "hash-of-another-version"],
)
def test_a_package_the_lock_gives_no_hash_is_looked_up(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    asked: list[str],
    declared: list[str],
    hashes: list[str],
) -> None:
    """With the others, not when it is built."""
    _install(tmp_path, monkeypatch, f"Version: 1.0\n{_FULL}", "loom-a")
    first: list[tuple[str, str]] = []
    look_up = deps_pypi._prefetch_pypi_release_infos

    def noted(pairs: Iterable[tuple[str, str]]) -> dict[Any, Any]:
        first.extend(listed := list(pairs))
        return look_up(listed)

    monkeypatch.setattr(_document_locked_deps, "_prefetch_pypi_release_infos", noted)
    locked = ["loom-a==3.0" if hashes else "loom-a==1.0"]
    made = json.loads(_sbom(declared, locked, hashes))
    assert first == [("loom-a", "1.0")] and asked == ["loom-a"]
    assert [
        one["verifiedUsing"][0]["hashValue"]
        for one in made["@graph"]
        if one.get("name") == "loom-a"
    ] == ["b" * 64]


def test_an_offline_run_looks_nothing_up(asked: list[str]) -> None:
    _sbom(["loom-a"], ["loom-b==1.0"], [], offline=True)
    assert not asked


def test_an_installed_copy_the_lock_does_not_hold_fills_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install(tmp_path, monkeypatch, f"Version: 1.0\n{_FULL}", "loom-a")
    (group,) = group_dependencies(
        ["loom-a"], "demo", several=[SeveralVersions("loom-a", ("2.0", "3.0"))]
    ).groups
    hashes = {"loom-a": LockedHash("a" * 64)}
    assert group.not_locked is not None
    assert not seems_filled_locally(group, hashes, None)


def test_a_later_lookup_is_of_the_same_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """PyPI gave no answer: it is not asked about the two whose licence is none
    after all, and the one line counts them."""
    asked: list[str] = []

    def no_answer(name: str, _version: str | None) -> None:
        asked.append(name)
        raise NoAnswerError

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", no_answer)
    monkeypatch.setattr(
        deps_pypi, "PYPI_LIMITS", deps_pypi.PYPI_LIMITS._replace(at_once=1)
    )
    vague = ["loom-a", "loom-b"]
    _install(
        tmp_path,
        monkeypatch,
        "Version: 1.0\nAuthor: A\nClassifier: License :: OSI Approved\n",
        *vague,
    )
    absent = [f"loom-z{place}" for place in range(9)]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        _sbom([], [f"{name}==1.0" for name in (*vague, *absent)], vague)
    assert asked == absent[:8]
    (line,) = [one for one in caplog.messages if "no answer to" in one]
    assert "no answer to 8 requests" in line and " 11 dependencies" in line


def test_the_documents_of_a_batch_are_one_run(asked: list[str]) -> None:
    """A document's run is part of the batch's: each release is looked up once."""
    with deps_pypi.one_pypi_run():
        for _ in range(2):
            _sbom(["loom-a"], ["loom-a==1.0"], [])
    assert asked == ["loom-a"]
