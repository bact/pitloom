# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for a package a lock pins at several versions: noted by the
readers while the cascade reads a lock
(:func:`pitloom.extract.lock.common.several_versions_entries`), one pin per
release (:func:`pitloom.extract.lock.common.distinct_pins`), kept on the
:class:`~pitloom.core.lock_origin.LockOrigin` and held as a typed record
(:func:`pitloom.core.lock_origin.lock_conflicts`), not written.

See also: tests/core/test_locked_conflict.py (the record),
tests/extract/lock/test_unsupported_entries.py (the sibling collector),
tests/assemble/test_locked_conflicts_document.py (the document's records).
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.lock_origin import lock_conflicts
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.extract.lock.common import (
    distinct_pins,
    note_several_versions,
    several_versions_entries,
    several_versions_names,
)
from pitloom.extract.project import read_project

pytestmark = pytest.mark.platform  # files

_PROJECT = b'[project]\nname = "app"\nversion = "0.1"\ndependencies = ["a", "b"]\n'


def _project(tmp_path: Path, lock_name: str, lock: str) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "pyproject.toml").write_bytes(_PROJECT)
    (root / lock_name).write_bytes(lock.encode())
    return root


@pytest.mark.parametrize(
    ("pins", "expected"),
    [
        ([("x", "1.0"), ("x", "1.0.0"), ("x", "2")], ("x==1.0", "x==2")),
        ([("X", "1.0"), ("x", "1.0")], ("X==1.0",)),
        ([("x", "===", "1.0"), ("x", "1.0.0")], ("x==1.0.0", "x===1.0")),
        ([("x", "===", "1.0"), ("x", "==", "1.0")], ("x==1.0",)),
    ],
    ids=["pep440-equal", "name-spelling", "arbitrary-exact", "arbitrary-same-text"],
)
def test_one_pin_per_release(
    pins: list[tuple[str, ...]], expected: tuple[str, ...]
) -> None:
    """``1.0`` and ``1.0.0`` are one release; ``===`` compares the text."""
    for order in itertools.permutations(pins):
        assert distinct_pins(order) == expected  # type: ignore[arg-type]


def test_notes_are_kept_only_while_a_list_is_open() -> None:
    note_several_versions("outside", ("outside==1", "outside==2"))
    with several_versions_entries() as found:
        note_several_versions("Foo_Bar", ("Foo_Bar==1", "Foo_Bar==2"))
        note_several_versions("foo-bar", ("foo-bar==1", "foo-bar==2"))
        note_several_versions("Abc", ("Abc==1", "Abc==2"))
    note_several_versions("after", ("after==1", "after==2"))
    assert [s.package for s in found] == ["Foo_Bar", "foo-bar", "Abc"]
    assert [s.package for s in several_versions_names(found)] == ["Abc", "Foo_Bar"]
    with several_versions_entries() as second:
        pass
    assert not second


_PYLOCK = (
    'lock-version = "1.0"\ncreated-by = "hand"\n'
    '[[packages]]\nname = "a"\nversion = "3.5.0"\n'
    '[[packages]]\nname = "a"\nversion = "3.4.0"\n'
    '[[packages]]\nname = "A"\nversion = "3.4"\n'
    '[[packages]]\nname = "b"\nversion = "1.0"\n'
)
_POETRY = (
    '[[package]]\nname = "a"\nversion = "1.0"\ngroups = ["main"]\n\n'
    '[[package]]\nname = "a"\nversion = "2.0"\ngroups = ["main"]\n\n'
    '[[package]]\nname = "b"\nversion = "1.0"\ngroups = ["main"]\n'
    '[metadata]\nlock-version = "2.1"\n'
)
_PIPFILE = json.dumps({"_meta": {"pipfile-spec": 6}, "default": {}})


def test_a_pylock_keeps_its_package_at_several_versions(tmp_path: Path) -> None:
    metadata = read_project(_project(tmp_path, "pylock.toml", _PYLOCK))[0]
    assert metadata.locked_dependencies == ["b==1.0"]
    origin = metadata.locked_dependencies_origin
    assert origin is not None
    assert origin.several_versions == (SeveralVersions("a", ("A==3.4", "a==3.5.0")),)
    (record,) = lock_conflicts(origin)
    assert [c.value for c in record.candidates] == ["A==3.4", "a==3.5.0"]
    assert record.rules == (("locked_dependency", cm.RULE_NO_RULE),)
    assert not cm.conflict_problems(record)


def test_a_poetry_lock_read_first_keeps_its_package(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "pyproject.toml").write_bytes(
        b'[tool.poetry]\nname = "app"\nversion = "0.1"\n'
    )
    (root / "poetry.lock").write_bytes(_POETRY.encode())
    origin = read_project(root)[0].locked_dependencies_origin
    assert origin is not None and origin.source == "poetry.lock"
    assert origin.several_versions == (SeveralVersions("a", ("a==1.0", "a==2.0")),)


_UV_TOP = (
    'version = 1\n[[package]]\nname = "app"\nversion = "0.1"\n'
    'source = {editable = "."}\ndependencies = [{name = "a"}, {name = "b"}]\n'
    '[[package]]\nname = "a"\nversion = "1"\ndependencies = [{name = "dup"}]\n'
    '[[package]]\nname = "b"\nversion = "1"\ndependencies = [{name = "dup"}]\n'
)


def test_a_uv_lock_keeps_its_package_once_per_walk(tmp_path: Path) -> None:
    lock = _UV_TOP + (
        '[[package]]\nname = "dup"\nversion = "2"\n'
        '[[package]]\nname = "dup"\nversion = "1"\n'
    )
    origin = read_project(_project(tmp_path, "uv.lock", lock))[0]
    assert origin.locked_dependencies_origin is not None
    assert origin.locked_dependencies_origin.several_versions == (
        SeveralVersions("dup", ("dup==1", "dup==2")),
    )


@pytest.mark.parametrize(
    ("entries", "expected", "dropped"),
    [
        ('[[package]]\nname = "dup"\n', (), "'2', 'no version'"),
        ('[[package]]\nname = "dup"\nversion = ""\n', (), "'', '2'"),
        (
            '[[package]]\nname = "dup"\n[[package]]\nname = "dup"\nversion = "3"\n',
            (SeveralVersions("dup", ("dup==2", "dup==3")),),
            "'2', '3', 'no version'",
        ),
        ('[[package]]\nname = "dup"\nversion = 3\n', (), "'2', '3'"),
    ],
    ids=["no-version", "empty-version", "two-stated", "not-text"],
)
def test_a_uv_entry_with_no_version_is_no_candidate(
    entries: str,
    expected: tuple[SeveralVersions, ...],
    dropped: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Step 8 Q16 (ruled 2026-12-21): an entry with no version, or an empty
    one, is absent, so no candidate of the record of several versions; the
    releases the others state are. ``dup`` is still dropped with the
    ``lock-entry-conflict`` line, which lists every entry: which entry a
    reference names is not settled."""
    lock = _UV_TOP + entries + '[[package]]\nname = "dup"\nversion = "2"\n'
    with caplog.at_level("WARNING"):
        origin = read_project(_project(tmp_path, "uv.lock", lock))[0]
    assert origin.locked_dependencies == ["a==1", "b==1"]
    assert origin.locked_dependencies_origin is not None
    assert origin.locked_dependencies_origin.several_versions == expected
    assert f"dropped {dropped}\n" in caplog.text


def test_a_lock_with_no_package_at_several_versions_holds_none(
    tmp_path: Path,
) -> None:
    origin = read_project(_project(tmp_path, "Pipfile.lock", _PIPFILE))[0]
    assert origin.locked_dependencies_origin is not None
    assert origin.locked_dependencies_origin.several_versions == ()
    assert not lock_conflicts(origin.locked_dependencies_origin)


def test_a_pin_file_refused_whole_holds_no_record(tmp_path: Path) -> None:
    """A requirements.txt naming one package at two versions is not read at
    all (the whole file is refused, as today): no lock, so no record."""
    root = _project(tmp_path, "requirements.txt", "six==1.15.0\nsix==1.16.0\n")
    assert read_project(root)[0].locked_dependencies_origin is None
