# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An option of ``setup.cfg`` over the interpolation cap, beside ``setup.py``.

See also: tests/core/test_setup_cfg_length.py (the cap)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract.project.setuptools import read_setuptools
from pitloom.extract.project.setuptools_cfg import read_setup_cfg
from pitloom.messages import code_of

pytestmark = pytest.mark.platform


@pytest.mark.parametrize("read", [read_setup_cfg, read_setuptools])
def test_a_name_over_the_cap_is_said_so(
    tmp_path: Path, read: Callable[[Path], object]
) -> None:
    """The project has none, and none is made up."""
    text = f"[metadata]\nl = {'x' * 40_000}\nname = %(l)s%(l)s\n"
    (tmp_path / "setup.cfg").write_text(text, encoding="utf-8")
    with pytest.raises((ValueError, FileNotFoundError)) as caught:
        read(tmp_path)
    assert code_of(caught.value) == "over-cap"
    assert f"FILE={tmp_path / 'setup.cfg'}: [metadata] name is larger than the " in (
        str(caught.value)
    )
    assert "65536-character setup-cfg-interpolation cap" in str(caught.value)


def test_a_name_over_the_cap_leaves_that_of_setup_py(tmp_path: Path) -> None:
    """And the settings of the file, which does name the project."""
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nl = {'x' * 40_000}\nname = %(l)s%(l)s\n"
        "[tool:pitloom]\ncreator-name = Ann\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\nsetup(name='demo', version='1')\n",
        encoding="utf-8",
    )
    metadata, config = read_setuptools(tmp_path)
    assert metadata.name == "demo"
    assert [creator.name for creator in config.creators] == ["Ann"]


def _read(tmp_path: Path, option: str, setup: str) -> ProjectMetadata:
    """The project whose ``setup.cfg`` has an *option* over the cap."""
    named = "" if option == "name" else "name = p\n"
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\n{named}l = {'x' * 40_000}\n{option} = %(l)s%(l)s\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.py").write_text(
        f"from setuptools import setup\nsetup({setup})\n", encoding="utf-8"
    )
    return read_setuptools(tmp_path)[0]


@pytest.mark.parametrize("setup", ["", "name='UNKNOWN'", "name=''", "name=f()"])
def test_a_placeholder_is_no_name_beside_one_over_the_cap(
    tmp_path: Path, setup: str
) -> None:
    with pytest.raises(FileNotFoundError) as caught:
        _read(tmp_path, "name", setup)
    assert code_of(caught.value) == "over-cap"


@pytest.mark.parametrize(
    ("option", "setup", "field", "none"),
    [
        ("license", "license='UNKNOWN'", "license_name", None),
        ("classifiers", "license='UNKNOWN'", "license_name", None),
        ("url", "url='UNKNOWN'", "urls", {}),
        ("version", "version='UNKNOWN'", "version", None),
        ("author", "author='UNKNOWN'", "authors", []),
        ("author_email", "author_email='UNKNOWN'", "authors", []),
        (
            "url",
            "url='https://example.org'",
            "urls",
            {"Homepage": "https://example.org"},
        ),
        ("license", "license='MIT'", "license_name", "MIT"),
    ],
)
def test_a_placeholder_gives_way_to_a_value_over_the_cap(
    tmp_path: Path, option: str, setup: str, field: str, none: object
) -> None:
    """So the project has none; a real value of ``setup.py`` stands."""
    assert getattr(_read(tmp_path, option, setup), field) == none
