# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The options the project generator settles before it resolves its config.

See also:
- :mod:`pitloom.assemble._generators` for the project/sdist generator, the
  one caller.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from pitloom.core.config import PitloomConfig
from pitloom.core.inert_options import PROJECT
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.project import ProjectMetadata


def warn_if_metadata_without_config(
    project_metadata: ProjectMetadata | None,
    pitloom_config: PitloomConfig | None,
    target_path: Path,
) -> None:
    """Warn when *project_metadata* is pre-supplied without *pitloom_config*
    -- the metadata is re-read from *target_path* and the supplied value
    discarded, so silently doing so would violate "no silent deviations".

    *pitloom_config* alone is supported: it replaces the target's own
    ``[tool.pitloom]`` (an explicit ``--config``).
    """
    if project_metadata is None or pitloom_config is not None:
        return
    warn_no_effect(
        target_path,
        ["project_metadata"],
        "without pitloom_config (the project's metadata is read again from it)",
    )


def with_lockfile_choice(
    config: PitloomConfig, kind: str, use_lockfile: bool | None
) -> PitloomConfig:
    """*config* with the caller's *use_lockfile*, which decided the metadata
    read, kept for the run record; *config* itself when it was not given, or
    for an sdist (*kind*), where the option has no effect."""
    if use_lockfile is None or kind != PROJECT:
        return config
    return dataclasses.replace(config, use_lockfile=use_lockfile)
