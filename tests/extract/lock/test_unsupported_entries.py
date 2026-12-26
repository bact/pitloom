# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the lock entries Pitloom does not support
(:func:`pitloom.extract.lock.common.unsupported_entries`): noted by package
while the cascade reads a lock, kept on its
:class:`~pitloom.core.lock_origin.LockOrigin` and written as ``partial``
outcomes of the lock source.

See also: tests/core/test_lock_origin.py (the outcomes of an origin).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pitloom.core.lock_origin import LockOrigin, lock_outcomes
from pitloom.extract.lock.common import (
    note_unsupported_entry,
    unsupported_entries,
    unsupported_names,
)
from pitloom.extract.project import read_project

pytestmark = pytest.mark.platform  # files

_LOCKS = Path(__file__).parents[2] / "fixtures" / "real-world-locks"
_PROJECT = '[project]\nname = "demo"\nversion = "1.0.0"\n'


def _copy(tmp_path: Path, fmt: str, name: str) -> Path:
    target = tmp_path / name
    shutil.copytree(_LOCKS / fmt / name, target)
    return target


@pytest.mark.parametrize(
    ("fmt", "name", "unsupported"),
    [
        ("uv", "flask-3.1.3", ()),
        ("pylock", "pdfly-1612f426", ("pdfly",)),
        ("pipfile", "responder-2.0.0", ("responder",)),
        ("uv", "abi3audit-0.0.26", ()),
    ],
    ids=["uv-several-versions", "pylock-directory", "pipfile-path", "none"],
)
def test_the_cascade_keeps_the_unsupported_entries(
    tmp_path: Path, fmt: str, name: str, unsupported: tuple[str, ...]
) -> None:
    metadata = read_project(_copy(tmp_path, fmt, name))[0]
    origin = metadata.locked_dependencies_origin
    assert origin is not None and origin.unsupported == unsupported
    assert [o.note for o in metadata.lock_source_outcomes()] == list(unsupported)


def _pipfile(tmp_path: Path, default: dict[str, object]) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "pyproject.toml").write_bytes(_PROJECT.encode())
    lock = {"_meta": {"pipfile-spec": 6}, "default": default}
    (root / "Pipfile.lock").write_bytes(json.dumps(lock).encode())
    return root


def test_a_version_that_is_no_exact_pin_is_unsupported(tmp_path: Path) -> None:
    root = _pipfile(
        tmp_path, {"idna": {"version": ">=3"}, "six": {"version": "==1.16.0"}}
    )
    metadata = read_project(root)[0]
    assert metadata.locked_dependencies == ["six==1.16.0"]
    assert metadata.locked_dependencies_origin == LockOrigin(
        "Pipfile.lock", "resolved_lockfile", unsupported=("idna",)
    )


def test_an_empty_lock_and_no_lock_have_no_outcome(tmp_path: Path) -> None:
    """A lock that resolves to zero entries is used and complete; with no
    lock there is no origin at all."""
    empty = read_project(_pipfile(tmp_path, {}))[0]
    assert empty.locked_dependencies == []
    assert empty.locked_dependencies_origin is not None
    assert empty.lock_source_outcomes() == ()
    bare = tmp_path / "bare"
    bare.mkdir()
    (bare / "pyproject.toml").write_bytes(_PROJECT.encode())
    metadata = read_project(bare)[0]
    assert metadata.locked_dependencies_origin is None
    assert metadata.lock_source_outcomes() == ()


def test_a_pin_file_refused_whole_gives_no_partial(tmp_path: Path) -> None:
    """A requirements.txt with a line that is no exact pin is not read at
    all: no lock, so no partial outcome."""
    root = tmp_path / "proj"
    root.mkdir()
    (root / "pyproject.toml").write_bytes(_PROJECT.encode())
    (root / "requirements.txt").write_bytes(b"idna>=3\nsix==1.16.0\n")
    metadata = read_project(root)[0]
    assert metadata.locked_dependencies_origin is None
    assert metadata.lock_source_outcomes() == ()


def test_a_poetry_lock_read_first_keeps_its_unsupported_entries(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "pyproject.toml").write_bytes(
        b'[tool.poetry]\nname = "demo"\nversion = "1.0.0"\n'
    )
    (root / "poetry.lock").write_bytes(
        b'[[package]]\nname = "local"\nversion = "1.0"\ngroups = ["main"]\n'
        b'[package.source]\ntype = "directory"\nurl = "../local"\n\n'
        b'[[package]]\nname = "idna"\nversion = "3.10"\ngroups = ["main"]\n'
        b'[metadata]\nlock-version = "2.1"\n'
    )
    metadata = read_project(root)[0]
    assert metadata.locked_dependencies_origin == LockOrigin(
        "poetry.lock", "resolved_lockfile", unsupported=("local",)
    )


def test_names_are_noted_only_while_a_list_is_open() -> None:
    note_unsupported_entry("outside")
    with unsupported_entries() as found:
        note_unsupported_entry("Foo_Bar")
        note_unsupported_entry("foo-bar")
        note_unsupported_entry("Abc")
    note_unsupported_entry("after")
    assert found == ["Foo_Bar", "foo-bar", "Abc"]
    assert unsupported_names(found) == ("Abc", "Foo_Bar")


def test_a_new_list_each_time() -> None:
    with unsupported_entries() as first:
        note_unsupported_entry("a")
    with unsupported_entries() as second:
        pass
    assert (first, second) == (["a"], [])


@pytest.mark.parametrize("name", ["a|b", "a\nb", "a\x1bb"])
def test_attacker_text_in_an_outcome_note_stays_one_value(name: str) -> None:
    from pitloom.core import claim as cm  # pylint: disable=import-outside-toplevel

    (outcome,) = lock_outcomes(
        LockOrigin("uv.lock", "resolved_lockfile", None, (name,))
    )
    text = cm.outcome_string(outcome)
    assert "\n" not in text and "\x1b" not in text
    assert cm.outcome_text_problems(text) == ()
