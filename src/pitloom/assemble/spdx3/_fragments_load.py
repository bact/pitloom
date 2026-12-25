# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a configured fragment is read from, how a line names it, and the
profiles its envelopes declare: the loading side of
:func:`pitloom.assemble.spdx3.fragments.merge_fragments`.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge).
"""

from __future__ import annotations

import os
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_rewrite import ENVELOPE_TYPES
from pitloom.core.config import FragmentConfig
from pitloom.core.given_path import given_spelling


def declared_profiles(fragment_set: spdx3.SHACLObjectSet) -> set[str]:
    """The ``profileConformance`` the fragment's own envelopes declare."""
    return {
        str(p)
        for obj in fragment_set.objects
        if isinstance(obj, ENVELOPE_TYPES)
        for p in getattr(obj, "profileConformance", None) or []
    }


def fragment_file(project_dir: Path, frag: FragmentConfig) -> Path:
    """*frag*'s path on disk."""
    return Path(frag.base_dir or project_dir) / frag.path


def shown_fragment(
    project_dir: Path | str, frag: FragmentConfig, *, of_directory: bool
) -> str:
    """How a line names *frag*: its path as configured, or, for a fragment
    of a directory (*of_directory*: ``loom merge``), the directory as the
    caller gave it joined with the file's name."""
    if not of_directory:
        return frag.path
    return os.path.join(os.fspath(given_spelling(project_dir)), frag.path)
