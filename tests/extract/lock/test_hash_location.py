# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The location of a lock's hash leads back to that digest in the file, on
every real lock of the fixtures and for the keys a path must quote.

See also: tests/assemble/test_dep_hash_claims.py (the claim that holds it).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from pitloom.core.locked_hash import LockedHash
from pitloom.extract.lock.common import load_lock_json, load_lock_toml
from pitloom.extract.lock.pdm import extract_pdm_lock_dependencies
from pitloom.extract.lock.pdm_hash import extract_pdm_lock_hashes
from pitloom.extract.lock.pipfile import extract_pipfile_lock_dependencies
from pitloom.extract.lock.pipfile_hash import extract_pipfile_lock_hashes
from pitloom.extract.lock.poetry import extract_poetry_lock_dependencies
from pitloom.extract.lock.poetry_hash import extract_poetry_lock_hashes
from pitloom.extract.lock.pylock import extract_pylock_dependencies
from pitloom.extract.lock.pylock_hash import extract_pylock_hashes
from pitloom.extract.lock.uv import extract_uv_lock_dependencies
from pitloom.extract.lock.uv_hash import extract_uv_lock_hashes

pytestmark = pytest.mark.platform

_LOCKS = Path(__file__).parents[2] / "fixtures" / "real-world-locks"
_Pins = Callable[[Path], Any]
_Hashes = Callable[[Path, "list[str]"], "dict[str, LockedHash] | None"]
_READERS: dict[str, tuple[str, _Pins, _Hashes]] = {
    "pdm": ("pdm.lock", extract_pdm_lock_dependencies, extract_pdm_lock_hashes),
    "pipfile": (
        "Pipfile.lock",
        extract_pipfile_lock_dependencies,
        extract_pipfile_lock_hashes,
    ),
    "poetry": (
        "poetry.lock",
        extract_poetry_lock_dependencies,
        extract_poetry_lock_hashes,
    ),
    "pylock": ("pylock.toml", extract_pylock_dependencies, extract_pylock_hashes),
    "uv": ("uv.lock", extract_uv_lock_dependencies, extract_uv_lock_hashes),
}
_STEP = re.compile(r'\[(\d+)\]|"((?:[^"\\]|\\.)*)"|([A-Za-z0-9_-]+)|\.')


def _at(project: Path, name: str, location: str) -> object:
    """The value of lock *name* at *location*: a JSON Pointer in a JSON
    file, else a dotted key with places in lists."""
    keys: list[str | int]
    if name == "Pipfile.lock":
        value: Any = load_lock_json(project / name)
        parts = location.split("/")
        assert parts.pop(0) == "#"
        keys = [p.replace("~1", "/").replace("~0", "~") for p in parts]
    else:
        value = load_lock_toml(project / name)
        assert "".join(m.group(0) for m in _STEP.finditer(location)) == location
        keys = [
            int(m[1]) if m[1] else m[3] or json.loads(f'"{m[2]}"')
            for m in _STEP.finditer(location)
            if m.group(0) != "."
        ]
    found = cast(Any, value)
    for key in keys:
        found = cast(Any, found[int(key)] if isinstance(found, list) else found[key])
    return cast(object, found)


def _digest_at(project: Path, name: str, found: LockedHash) -> str:
    assert found.location is not None
    value = _at(project, name, found.location)
    assert isinstance(value, str)
    return value.removeprefix("sha256:")


@pytest.mark.parametrize("kind", _READERS)
def test_each_real_locks_location_holds_the_digest(kind: str) -> None:
    name, pins, hashes = _READERS[kind]
    checked = 0
    for project in sorted((_LOCKS / kind).iterdir()):
        read = pins(project)
        dependencies = read[0] if isinstance(read, tuple) else read
        for found in (hashes(project, dependencies or []) or {}).values():
            assert _digest_at(project, name, found) == found.digest
            checked += 1
    assert checked > 5


def test_a_name_that_needs_quotes(tmp_path: Path) -> None:
    """The older ``poetry.lock`` layout and ``Pipfile.lock`` key a digest by
    the package's name as written."""
    digest = "a" * 64
    (tmp_path / "poetry.lock").write_text(
        '[[package]]\nname = "ruamel.yaml"\nversion = "1.0"\n\n'
        '[metadata]\nlock-version = "1.1"\n\n[metadata.files]\n'
        '"Ruamel.Yaml" = [\n'
        '    {file = "ruamel.yaml-0.9.tar.gz", hash = "sha256:' + "b" * 64 + '"},\n'
        '    {file = "ruamel.yaml-1.0.tar.gz", hash = "sha256:' + digest + '"},\n]\n',
        encoding="utf-8",
    )
    found = extract_poetry_lock_hashes(tmp_path, ["ruamel-yaml==1.0"]) or {}
    assert found == {
        "ruamel-yaml": LockedHash(digest, 'metadata.files."Ruamel.Yaml"[1].hash')
    }
    located = found["ruamel-yaml"]
    assert _digest_at(tmp_path, "poetry.lock", located) == digest

    entry = {"version": "==1.0", "hashes": ["md5:0", f"sha256:{digest}"]}
    (tmp_path / "Pipfile.lock").write_text(
        json.dumps({"_meta": {"pipfile-spec": 6}, "default": {"A.b": entry}}),
        encoding="utf-8",
    )
    found = extract_pipfile_lock_hashes(tmp_path, ["a-b==1.0"]) or {}
    assert found == {"a-b": LockedHash(digest, "#/default/A.b/hashes/1")}


def test_an_entry_not_read_keeps_its_place(tmp_path: Path) -> None:
    """The place counts every entry of the file's list, one that is skipped
    too."""
    digest = "c" * 64
    (tmp_path / "uv.lock").write_text(
        "version = 1\n"
        '[[package]]\nname = "no-version"\n'
        '[[package]]\nname = "x"\nversion = "1.0"\nwheels = [\n'
        '  { url = "https://h/x-1.0-py3-none-any.whl", hash = "md5:0" },\n'
        f'  {{ url = "https://h/x-1.0-py2-none-any.whl", hash = "sha256:{digest}" }},'
        "\n]\n",
        encoding="utf-8",
    )
    assert extract_uv_lock_hashes(tmp_path, ["x==1.0"]) == {
        "x": LockedHash(digest, "package[1].wheels[1].hash")
    }
