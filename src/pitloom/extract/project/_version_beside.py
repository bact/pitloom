# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dynamic ``[project]`` version that a file beside ``pyproject.toml``
states: ``setup.cfg`` or ``setup.py``, which setuptools keeps it from, and an
unpacked sdist's ``PKG-INFO``, which hatchling and setuptools-scm read before
they ask an SCM.

See also: :mod:`pitloom.extract.project.pyproject_dynamic` (the caller) and
:mod:`pitloom.extract.project._unresolved_version` (a version no file states).
"""

from __future__ import annotations

import email
from pathlib import Path
from typing import Any

from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

from pitloom.core import claim as cm
from pitloom.core.field_origin import stated_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract._core_metadata import CORE_METADATA_HEADERS
from pitloom.extract.project._setup_cfg_directives import read_listed_file
from pitloom.extract.project._setuptools_dynamic import read_setup_options
from pitloom.extract.project._setuptools_options import option_claim_entry
from pitloom.extract.project._unresolved_version import has_scm_table, table_at

__all__ = ["pkg_info_version", "version_beside"]

_PKG_INFO = "PKG-INFO"


def _is_version(text: object) -> bool:
    """Whether *text* is a version: ``UNKNOWN`` is none, nor is another
    text, which the metadata standard refuses."""
    try:
        Version(str(text))
    except InvalidVersion:
        return False
    return True


def _from_setup_files(
    project_dir: Path, data: dict[str, Any]
) -> tuple[str | None, str | None]:
    """The version ``setup.cfg`` or ``setup.py`` states, as setuptools
    merges them; none where ``pyproject.toml`` (*data*) gives another way to
    it. Quiet: a version not found is said once, by the caller's own line."""
    if has_scm_table(data) or "version" in table_at(
        data, "tool", "setuptools", "dynamic"
    ):
        return None, None
    option = read_setup_options(project_dir, quiet=True).get("version")
    if option is None or not _is_version(option.value):
        return None, None
    return str(option.value), option_claim_entry(option, "version")


def pkg_info_version(project_dir: Path, name: object) -> tuple[str | None, str | None]:
    """``(version, provenance entry)`` of the ``PKG-INFO`` in *project_dir*,
    when it is of the project *name*, or ``(None, None)``."""
    _, text = read_listed_file(project_dir, _PKG_INFO, "dynamic version")
    stated = email.message_from_string(text or "")
    version = str(stated.get("Version", "")).strip()
    same = canonicalize_name(str(stated.get("Name", ""))) == canonicalize_name(
        str(name)
    )
    if not same or not _is_version(version):
        return None, None
    source = cm.SourceRef(
        label=_PKG_INFO,
        kind=cm.KIND_CORE_METADATA,
        location=CORE_METADATA_HEADERS["version"],
    )
    return version, claims_entry(stated_claim("version", source))


def version_beside(
    project_dir: Path, data: dict[str, Any], backend: str | None
) -> tuple[str | None, str | None]:
    """``(version, provenance entry)`` for the dynamic version of *data*, a
    parsed ``pyproject.toml`` in *project_dir* built by *backend*, or
    ``(None, None)`` when no file beside it states one."""
    if backend in (None, "setuptools"):
        version, entry = _from_setup_files(project_dir, data)
        if version:
            return version, entry
    return pkg_info_version(project_dir, table_at(data, "project").get("name"))
