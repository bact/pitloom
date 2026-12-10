# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The facets of the project-metadata claims (wiring step 4, PR 4.1): each
kind of site carries what ``claims.md`` and the owner's answers give,
while its entry stays today's string.

See also: tests/extract/project/test_project_metadata_claims.py (the
strings).
"""

from __future__ import annotations

from pathlib import Path

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom.core import claim as cm
from pitloom.core import legacy_entry
from pitloom.core.claim import entry as ce
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import stand_in_entry
from pitloom.extract._core_metadata import (
    archive_metadata_source,
    core_metadata_claim,
)
from pitloom.extract.env import root_stand_ins
from pitloom.extract.project import _setup_cfg_directives as setup_cfg_directives
from pitloom.extract.project import _setuptools_claims as setuptools_claims
from pitloom.extract.project._setup_cfg_directives import version_file_claim
from pitloom.extract.project._setuptools_claims import split_claim
from pitloom.extract.project.hatchling import metadata_from_hatchling
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.extract.project.setuptools import read_setuptools
from pitloom.extract.project.setuptools_cfg import read_setup_cfg_options
from pitloom.extract.project.setuptools_py import read_setup_py_options

pytestmark = pytest.mark.platform

_CFG = """\
[metadata]
name = demo
summary = s
author_email = a@x.org, b@x.org
"""
_PY = 'from setuptools import setup\nsetup(name="demo", author="B")\n'


def _facets(claim: cm.Claim | None) -> tuple[object, ...]:
    assert claim is not None
    source = claim.source
    assert source is not None
    return (claim.field, source.label, source.kind, source.location, claim.method)


@pytest.mark.parametrize(
    ("file", "key", "expected"),
    [
        ("setup.cfg", "name", ("name", "setup.cfg", "manifest", "metadata.name", None)),
        (
            "setup.cfg",
            "author_email",
            ("authors", "setup.cfg", "manifest", "metadata.author_email", None),
        ),
        (
            "setup.cfg",
            "description",
            ("description", "setup.cfg", "manifest", "metadata.summary", None),
        ),
        ("setup.py", "name", ("name", "setup.py", "manifest", "name", "parsed")),
        ("setup.py", "author", ("authors", "setup.py", "manifest", "author", "parsed")),
    ],
)
def test_a_setuptools_option_claim_has_its_key_and_class(
    tmp_path: Path, file: str, key: str, expected: tuple[object, ...]
) -> None:
    """A ``setup.cfg`` key is read where it is; a ``setup.py`` keyword is
    ``parsed`` (Q7), located at the keyword; the entry keeps today's text."""
    (tmp_path / "setup.cfg").write_text(_CFG, encoding="utf-8")
    (tmp_path / "setup.py").write_text(_PY, encoding="utf-8")
    read = read_setup_cfg_options if file == "setup.cfg" else read_setup_py_options
    options = read(tmp_path)
    option = (options[0] if isinstance(options, tuple) else options)[key]
    assert _facets(option.claim) == expected
    assert option.claim is not None and not cm.claim_problems(option.claim)
    assert option.origin is not None
    assert option.source.endswith(f"Field: {option.origin.field}")


def test_a_split_author_claim_is_list_split_and_an_email_only_entry_is_not(
    tmp_path: Path,
) -> None:
    (tmp_path / "setup.cfg").write_text(_CFG, encoding="utf-8")
    option = read_setup_cfg_options(tmp_path)[0]["author_email"]
    assert option.claim is not None
    split = split_claim(option.claim)
    assert (split.method, split.technique) == ("parsed", "list-split")
    assert not cm.claim_problems(split)
    entry = read_setuptools(tmp_path, quiet=True)[0].provenance["authors"]
    assert entry == (
        "Source: setup.cfg | Kind: manifest | Location: metadata.author_email | "
        "Asserter: originator | Basis: declared"
    )


@pytest.mark.parametrize(
    ("field", "header"),
    [
        ("name", "Name"),
        ("version", "Version"),
        ("description", "Summary"),
        ("requires_python", "Requires-Python"),
        ("keywords", "Keywords"),
        ("dependencies", "Requires-Dist"),
        ("urls", None),
        ("authors", None),
    ],
)
def test_a_core_metadata_claim_is_located_at_its_header(
    field: str, header: str | None
) -> None:
    claim = core_metadata_claim(
        field, archive_metadata_source("PKG-INFO", "a.tgz", "sdist PKG-INFO")
    )
    assert _facets(claim) == (field, "PKG-INFO", "core-metadata", header, None)
    assert claim.source is not None and claim.source.container == "a.tgz"


_HATCH = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0"
dependencies = ["requests"]
"""


def test_each_route_keeps_the_kind_of_its_dependencies_source(tmp_path: Path) -> None:
    """The kind is stored beside the origin: the CLI reader's claim is a
    manifest's, the Hatchling hook's a build backend's, and each still
    stands for the string it wrote."""
    (tmp_path / "pyproject.toml").write_text(_HATCH, encoding="utf-8")
    found = read_pyproject(tmp_path / "pyproject.toml")[0].stated_dependencies_claims()
    hatch = hatchling_metadata_core.ProjectMetadata(str(tmp_path), PluginManager())
    held = metadata_from_hatchling(hatch, tmp_path).stated_dependencies_claims()
    assert found is not None and held is not None
    (cli,), (hook,) = found, held
    assert cli.kind == cm.KIND_MANIFEST
    assert hook.kind == cm.KIND_BUILD_BACKEND
    assert cli.source is not None and hook.source is not None
    assert cli.source.location == hook.source.location == "project.dependencies"


def test_the_environment_root_is_a_stand_in_printed_as_today() -> None:
    stand_ins = root_stand_ins()
    assert [(s.field, s.technique, s.value) for s in stand_ins] == [
        ("name", "stand-in-root", "deployed-environment"),
        ("version", "stand-in-root", "0.0.0"),
        ("description", "stand-in-root", "Deployed Python environment"),
    ]
    old = "Source: Pitloom generator | Method: synthetic environment root"
    assert [stand_in_entry(s, "Pitloom generator") for s in stand_ins] == [old] * 3


def test_a_stand_in_with_no_old_word_is_refused() -> None:
    stand_in = cm.StandIn(field="name", technique=cm.STAND_IN_NAME, value="unknown")
    with pytest.raises(InternalError, match="old word"):
        stand_in_entry(stand_in, "x")


def test_an_attr_version_claim_is_located_at_the_attribute(tmp_path: Path) -> None:
    """``attr:`` reads the attribute it names, at ``module-attribute``."""
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = p\nversion = attr: p.VERSION_X\n", encoding="utf-8"
    )
    (tmp_path / "p.py").write_text('VERSION_X = "1.0"\n', encoding="utf-8")
    option = read_setup_cfg_options(tmp_path)[0]["version"]
    assert option.source == (
        "Source: p.py | Kind: package-file | Location: VERSION_X | "
        "Asserter: originator | Method: parsed | Technique: module-attribute | "
        "Basis: declared"
    )
    claim = version_file_claim("p.py", "attr_directive", "VERSION_X")
    assert _facets(claim) == ("version", "p.py", "package-file", "VERSION_X", "parsed")
    assert claim.technique == "module-attribute"


def _spy_claims(monkeypatch: pytest.MonkeyPatch, module: object) -> list[cm.Claim]:
    """Every claim *module* writes through its ``claims_entry``, in order."""
    seen: list[cm.Claim] = []
    real = legacy_entry.claims_entry

    def spy(*claims: cm.Claim) -> ce.ClaimEntry:
        seen.extend(claims)
        return real(*claims)

    monkeypatch.setattr(module, "claims_entry", spy)
    return seen


def test_the_reader_writes_a_split_author_field_as_list_split(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through ``read_setuptools``: the ``authors`` entry is written from a
    ``list-split`` claim when the field was split, a ``read`` one when not,
    nor for a name field read as one author though it holds a joiner."""
    seen = _spy_claims(monkeypatch, setuptools_claims)
    authors: list[cm.Claim] = []
    for names in ("Ann <a@x.org>; Bob <b@x.org>", "Ann", "Smith, John"):
        root = tmp_path / str(len(authors))
        root.mkdir()
        cfg = f"[metadata]\nname = demo\nauthor = {names}\n"
        (root / "setup.cfg").write_text(cfg, encoding="utf-8")
        seen.clear()
        read_setuptools(root, quiet=True)
        authors.append([c for c in seen if c.field == "authors"][-1])
    assert [(c.method, c.technique) for c in authors] == [
        ("parsed", "list-split"),
        (None, None),
        (None, None),
    ]


def test_the_reader_writes_an_attr_version_at_its_attribute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _spy_claims(monkeypatch, setup_cfg_directives)
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = p\nversion = attr: p.VERSION_X\n", encoding="utf-8"
    )
    (tmp_path / "p.py").write_text('VERSION_X = "1.0"\n', encoding="utf-8")
    read_setup_cfg_options(tmp_path)
    assert [_facets(c) for c in seen] == [
        ("version", "p.py", "package-file", "VERSION_X", "parsed")
    ]
