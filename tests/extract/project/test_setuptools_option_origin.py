# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A setuptools option carries the file and field that state it as typed
facts (:class:`pitloom.core.field_origin.FieldOrigin`), and its provenance
string says the same: the readers that need them read the facts.

See also: tests/extract/project/test_setuptools_cfg.py,
tests/extract/project/test_setuptools_py.py.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin
from pitloom.core.internal_error import InternalError
from pitloom.extract.project import read_project
from pitloom.extract.project._setuptools_options import (
    SetupOption,
    SetupOptions,
    option_origin,
    read_listed_requirements,
    stated_option,
)
from pitloom.extract.project.setuptools_cfg import read_setup_cfg_options
from pitloom.extract.project.setuptools_py import read_setup_py_options
from tests._claim_entries import claim_entry

pytestmark = pytest.mark.platform  # files

_CFG = """\
[metadata]
name = demo
version = 1.0
description = d
long_description = text
license = MIT
keywords = a, b
author = A
author_email = a@example.org
url = https://example.org
project_urls =
    Docs = https://example.org/docs
classifiers =
    License :: OSI Approved :: MIT License

[options]
python_requires = >=3.10
install_requires =
    requests

[options.extras_require]
test = pytest
"""
_PY = """\
from setuptools import setup
from tests._claim_entries import claim_entry

setup(name="demo", version="2.0", description="d", license="MIT",
      keywords=["a"], author="A", author_email="a@example.org",
      url="https://example.org", python_requires=">=3.10",
      install_requires=["requests"], extras_require={"test": ["pytest"]})
"""
#: Built with a source of their own; nothing reads a file or field of them.
_WITHOUT_ORIGIN = {"version"}


def _options(tmp_path: Path) -> list[SetupOptions]:
    (tmp_path / "setup.cfg").write_text(_CFG, encoding="utf-8")
    (tmp_path / "setup.py").write_text(_PY, encoding="utf-8")
    return [read_setup_cfg_options(tmp_path)[0], read_setup_py_options(tmp_path)]


def test_the_provenance_string_is_made_from_the_origin() -> None:
    origin = FieldOrigin("setup.cfg", "options.install_requires")
    text = claim_entry("setup.cfg | Kind: manifest", "options.install_requires")
    option = stated_option(
        ["a"], origin, "install_requires", given=False, declared=False
    )
    assert option == SetupOption(["a"], text, False, False, origin, option.claim)
    assert option_origin(option) is origin


def test_every_option_read_states_its_file_and_field(tmp_path: Path) -> None:
    """The string and the facts of each option agree, for both files."""
    cfg, py = _options(tmp_path)
    assert len(cfg) >= 12 and len(py) >= 10  # the readers read the options
    assert {key for key, option in cfg.items() if option.origin is None} == (
        _WITHOUT_ORIGIN
    )
    assert all(option.origin is not None for key, option in py.items())
    for file, options in (("setup.cfg", cfg), ("setup.py", py)):
        for option in options.values():
            if option.origin is None:
                continue
            assert option.claim is not None
            assert option.source == str(cm.claim_text(option.claim))
            source = option.claim.source
            assert source is not None
            assert option.origin.file == source.label
            # An origin names the author's pair by its first option.
            table, _, key = str(source.location).rpartition(".")
            assert option.origin.field.startswith(table)
            assert key.removesuffix("_email") in option.origin.field
            assert option.origin.file == file


def test_an_option_without_an_origin_is_an_internal_error() -> None:
    """A reader needing the field of an option built by hand, with only a
    string, does not read it back from the string."""
    by_hand = SetupOption(["a"], "Source: setup.cfg | Field: options.x")
    with pytest.raises(InternalError, match="without an origin"):
        read_listed_requirements({"install_requires": by_hand})


def test_extras_alone_state_the_list_when_the_project_table_has_none(
    tmp_path: Path,
) -> None:
    """The requirements an extra's marker moves to the base list are credited
    to ``setup.py``, though no ``[project]`` list stands beside them."""
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "app"\nversion = "1.0"\n'
        b'dynamic = ["optional-dependencies"]\n'
        b'[tool.poetry.dependencies]\nsix = "1.15.0"\n'
    )
    (tmp_path / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(name='app', version='1.0', "
        b"extras_require={\":python_version>'3'\": ['six==1.15.0']})\n"
    )
    metadata = read_project(tmp_path)[0]
    assert [d.partition(";")[0] for d in metadata.dependencies] == ["six==1.15.0"]
    claims = metadata.dependencies_claims
    assert [c.source.label for c in claims if c.source] == ["setup.py"]
