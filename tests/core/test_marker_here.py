# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An environment marker is false here only when that is certain.

See also: tests/assemble/test_deps_pin_not_here.py (the pin it drops),
tests/extract/lock/test_pylock_markers.py (the tree over groups).
"""

from __future__ import annotations

import pytest
from packaging.markers import Marker, default_environment

from pitloom.core import marker_here
from pitloom.core.marker_here import is_false_here, is_true_here

_LINUX = {
    "implementation_name": "cpython",
    "implementation_version": "3.12.1",
    "os_name": "posix",
    "platform_machine": "x86_64",
    "platform_release": "6.1.0-generic",
    "platform_system": "Linux",
    "platform_version": "#1 SMP",
    "python_full_version": "3.12.1",
    "platform_python_implementation": "CPython",
    "python_version": "3.12",
    "sys_platform": "linux",
}


@pytest.fixture(name="linux")
def _linux(monkeypatch: pytest.MonkeyPatch) -> None:
    """The running interpreter is CPython 3.12.1 on Linux."""
    monkeypatch.setattr(marker_here, "default_environment", lambda: dict(_LINUX))


#: Markers every ``packaging`` in range decides as Pitloom does.
_DECIDED = {
    'python_version < "3.8"': True,
    'python_version >= "3.8"': False,
    'python_version < "3.12"': True,
    'python_version == "3.12.*"': False,
    'python_version ~= "3.9"': False,
    '"3.8" > python_version': True,
    '"3.8" < python_version': False,
    'python_full_version < "3.12.1"': True,
    'python_version in "2.7 3.4"': True,
    'python_version not in "3.12 3.13"': True,
    'sys_platform == "win32"': True,
    'sys_platform != "win32"': False,
    'sys_platform != "linux"': True,
    '"linux" in sys_platform': False,
    '"win" in sys_platform': True,
    'platform_python_implementation == "PyPy"': True,
    "os_name == 'a\"b'": True,
    # "and" binds tighter than "or".
    'os_name == "posix" or os_name == "nt" and os_name == "nt"': False,
    '(os_name == "posix" or os_name == "nt") and os_name == "nt"': True,
}


@pytest.mark.usefixtures("linux")
@pytest.mark.parametrize(("marker", "false_here"), _DECIDED.items())
def test_a_decided_marker(marker: str, false_here: bool) -> None:
    """Each agrees with ``packaging``'s own answer for the environment."""
    assert is_false_here(Marker(marker)) is false_here
    assert is_true_here(Marker(marker)) is not false_here
    assert Marker(marker).evaluate(dict(_LINUX)) is not false_here


@pytest.mark.usefixtures("linux")
@pytest.mark.parametrize(
    ("marker", "false_here"),
    [
        ('extra == "x"', False),
        ('"x" in extras', False),
        ('"x" in dependency_groups', False),
        ('python_version < "3.8" and extra == "x"', True),
        ('extra == "x" and python_version < "3.8"', True),
        ('python_version >= "3.8" and extra == "x"', False),
        ('sys_platform == "win32" or extra == "x"', False),
        ('platform_release >= "999"', False),
        ('platform_version === "1"', False),
        ('python_version < "abc"', False),
        # Both sides a literal, and a literal spelt as a variable.
        ('"sys_platform" == sys_platform', True),
        ('"os_name" != os_name', False),
    ],
)
def test_an_unknown_clause_never_makes_it_false(marker: str, false_here: bool) -> None:
    assert is_false_here(Marker(marker)) is false_here


@pytest.mark.parametrize("release", ["11", "23.1.0"], ids=["windows", "macos"])
@pytest.mark.parametrize(
    "marker",
    [
        'platform_release == "11.0"',
        'platform_release == "11.*"',
        'platform_release == "23.*"',
        '"23.1" == platform_release',
    ],
)
def test_a_release_that_is_a_version_is_not_decided(
    release: str, marker: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``packaging`` compares it as a version or as a text by its own
    release, and may call it true."""
    environment = {**_LINUX, "platform_release": release}
    monkeypatch.setattr(marker_here, "default_environment", lambda: environment)
    assert not is_false_here(Marker(marker))
    assert is_false_here(Marker('platform_release == "6.1.0-generic"'))


def test_no_marker_is_not_false() -> None:
    assert is_false_here(None) is False
    assert is_true_here(None) is True


@pytest.mark.parametrize(
    ("full_version", "false_here"),
    [("3.15.0a1+", True), ("nonsense", False)],
    ids=["development-build", "not-a-version"],
)
def test_an_odd_interpreter_version(
    full_version: str, false_here: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A development build's trailing ``+`` is read as ``packaging`` reads
    it; a version that is none decides nothing."""
    monkeypatch.setattr(
        marker_here,
        "default_environment",
        lambda: {**_LINUX, "python_full_version": full_version},
    )
    assert is_false_here(Marker('python_full_version < "3.9"')) is false_here


def test_the_running_interpreter_is_what_is_asked() -> None:
    here = default_environment()["python_version"]
    assert is_false_here(Marker(f'python_version != "{here}"'))
    assert not is_false_here(Marker(f'python_version == "{here}"'))


@pytest.mark.usefixtures("linux")
@pytest.mark.parametrize(
    "marker", ['extra == "x"', 'python_version != "3.12,"', 'python_version < "3,<4"']
)
def test_an_unknown_marker_is_neither(marker: str) -> None:
    """An extra; a comma, which would make one version several clauses."""
    assert not is_false_here(Marker(marker))
    assert not is_true_here(Marker(marker))
