# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package that a project's runtime dependencies and one of its extras both
need: the versions of the two count together. A base and its extra never hold
two versions in one environment, so two mean a fork, by marker.

See also: test_extra_pins.py (the pins of the extras), test_uv_references.py
(which entry a uv.lock reference is about).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.lock_origin import LockOrigin
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata
from pitloom.extract.lock.cascade import apply_locked_dependencies
from tests._code_records import coded

pytestmark = pytest.mark.platform  # files

_LOCKS = ["uv.lock", "poetry.lock", "pdm.lock"]
_SOURCE = 'source = { registry = "https://pypi.org/simple" }'
_PYPROJECT = """\
[project]
name = "demo"
version = "0.1"
[project.optional-dependencies]
x = ["numpy"]
"""


def _uv(runtime: list[str], extra: list[str], via: str) -> str:
    """The shape of a real ``uv lock`` of ``pandas; python_version<'3.11'``
    with the extra ``numpy``; *via*: a package the extra needs numpy through,
    if not directly."""

    def refs(versions: list[str]) -> str:
        return ", ".join(
            f'{{ name = "numpy", version = "{version}", {_SOURCE} }}'
            for version in versions
        )

    needed = f'{{ name = "{via}" }}' if via else refs(extra)
    entries = [
        '[[package]]\nname = "demo"\nversion = "0.1"\nsource = { virtual = "." }\n'
        'dependencies = [{ name = "pandas" }]\n[package.optional-dependencies]\n'
        f"x = [{needed}]\n",
        f'[[package]]\nname = "pandas"\nversion = "2"\n{_SOURCE}\n'
        f"dependencies = [{refs(runtime)}]\n",
    ]
    if via:
        entries.append(
            f'[[package]]\nname = "{via}"\nversion = "1"\n{_SOURCE}\n'
            f"dependencies = [{refs(extra)}]\n"
        )
    for version in dict.fromkeys([*runtime, *extra]):
        entries.append(
            f'[[package]]\nname = "numpy"\nversion = "{version}"\n{_SOURCE}\n'
        )
    return "version = 1\n\n" + "\n".join(entries)


def _grouped(name: str, runtime: list[str], extra: list[str]) -> str:
    """A ``poetry.lock`` or ``pdm.lock``: each entry says what needs it."""
    poetry = name == "poetry.lock"
    text = ""
    for number, version in enumerate(dict.fromkeys(["2", *runtime, *extra])):
        package = "numpy" if number else "pandas"
        base = package == "pandas" or version in runtime
        if poetry:
            needs = f'optional = {str(not base).lower()}\ngroups = ["main"]'
        else:
            groups = ["default"] * base + ["x"] * (number > 0 and version in extra)
            needs = f"groups = {groups}"
        text += f'[[package]]\nname = "{package}"\nversion = "{version}"\n{needs}\n'
    if poetry:
        return f'{text}[extras]\nx = ["numpy"]\n[metadata]\nlock-version = "2.1"\n'
    return f'{text}[metadata]\nlock_version = "4.5"\n'


def _read(
    root: Path, caplog: pytest.LogCaptureFixture, name: str, lock: str
) -> tuple[list[str], LockOrigin, list[tuple[str | None, str]]]:
    (root / "pyproject.toml").write_bytes(_PYPROJECT.encode())
    (root / name).write_bytes(lock.encode())
    metadata = ProjectMetadata(
        name="demo", dependencies=["pandas", 'numpy; extra == "x"']
    )
    with caplog.at_level(logging.WARNING):
        apply_locked_dependencies(metadata, root)
    origin = metadata.locked_dependencies_origin
    assert origin is not None
    return metadata.locked_dependencies or [], origin, coded(caplog)


def _lock(name: str, runtime: list[str], extra: list[str]) -> str:
    if name == "uv.lock":
        return _uv(runtime, extra, "")
    return _grouped(name, runtime, extra)


@pytest.mark.parametrize("name", _LOCKS)
@pytest.mark.parametrize(
    ("runtime", "extra"),
    [
        (["2.2.6"], ["2.2.6", "2.4.6", "2.5.5"]),
        (["2.2.6"], ["2.4.6"]),
        (["2.2.6", "2.4.6"], ["2.5.5"]),
        ([], ["2.2.6", "2.4.6"]),
    ],
    ids=["more", "another", "third", "extra-only"],
)
def test_a_fork_between_the_runtime_and_an_extra(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    runtime: list[str],
    extra: list[str],
) -> None:
    """No pin, one line and one record, of every version."""
    pins, origin, lines = _read(tmp_path, caplog, name, _lock(name, runtime, extra))
    versions = tuple(sorted({*runtime, *extra}))
    assert pins == ["pandas==2"]
    assert origin.several_versions == (SeveralVersions("numpy", versions),)
    [(code, text)] = lines
    assert code == "lock-entry-conflict"
    assert text.endswith("dropped " + ", ".join(map(repr, versions)))


@pytest.mark.parametrize("name", _LOCKS)
@pytest.mark.parametrize("runtime", [["2.2.6"], []], ids=["same", "extra-only"])
def test_one_version_is_pinned(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, runtime: list[str]
) -> None:
    pins, origin, lines = _read(tmp_path, caplog, name, _lock(name, runtime, ["2.2.6"]))
    assert sorted(pins) == ["numpy==2.2.6", "pandas==2"]
    assert (origin.several_versions, lines) == ((), [])


def test_a_uv_fork_through_what_an_extra_needs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The extra needs another version through a package of its own."""
    lock = _uv(["2.2.6"], ["2.4.6"], "scipy")
    pins, origin, lines = _read(tmp_path, caplog, "uv.lock", lock)
    assert pins == ["pandas==2"]
    assert origin.several_versions == (SeveralVersions("numpy", ("2.2.6", "2.4.6")),)
    assert len(lines) == 1


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        ("poetry.lock", 'true\ngroups = ["main"]', 'true\ngroups = ["dev"]'),
        ("pdm.lock", "['x']", "['dev']"),
    ],
)
def test_a_version_of_a_group_is_no_candidate(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, old: str, new: str
) -> None:
    lock = _lock(name, ["2.2.6"], ["2.4.6"])
    assert old in lock
    pins, origin, lines = _read(tmp_path, caplog, name, lock.replace(old, new))
    assert sorted(pins) == ["numpy==2.2.6", "pandas==2"]
    assert not lines
    assert not any(several.versions for several in origin.several_versions)
