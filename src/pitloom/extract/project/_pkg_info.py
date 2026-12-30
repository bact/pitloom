# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The version the ``PKG-INFO`` beside a project's own files states: that of an
unpacked sdist, which a build wrote.

See also: :mod:`pitloom.extract.project._version_beside` (a project with a
``[project]`` table) and :mod:`pitloom.extract.project.setuptools` (one
without).
"""

from __future__ import annotations

import email
from pathlib import Path

from packaging.utils import canonicalize_name

from pitloom.core import claim as cm
from pitloom.core.claim_entry import claims_entry
from pitloom.core.field_origin import stated_claim
from pitloom.core.pep440 import parse_version
from pitloom.extract._core_metadata import CORE_METADATA_HEADERS
from pitloom.extract.project._setup_cfg_directives import read_listed_file

__all__ = ["pkg_info_version"]

_PKG_INFO = "PKG-INFO"


def pkg_info_version(project_dir: Path, name: object) -> tuple[str | None, str | None]:
    """``(version, provenance entry)`` of the ``PKG-INFO`` in *project_dir*,
    when it is of the project *name*, or ``(None, None)``."""
    _, text = read_listed_file(project_dir, _PKG_INFO, "dynamic version")
    stated = email.message_from_string(text or "")
    version = str(stated.get("Version", "")).strip()
    same = canonicalize_name(str(stated.get("Name", ""))) == canonicalize_name(
        str(name)
    )
    if not same or parse_version(version) is None:
        return None, None
    source = cm.SourceRef(
        label=_PKG_INFO,
        kind=cm.KIND_CORE_METADATA,
        location=CORE_METADATA_HEADERS["version"],
    )
    return version, claims_entry(stated_claim("version", source))
