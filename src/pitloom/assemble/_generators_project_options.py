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

from collections.abc import Callable
from pathlib import Path

from pitloom.core.config import PitloomConfig
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.inert_options import PROJECT, settle_inert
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


def enrichment_policy(
    target: Path,
    enriching: bool,
    max_download_bytes: int | None,
    resolve: Callable[[], RemoteFetchPolicy],
) -> RemoteFetchPolicy | None:
    """The fetch policy (*resolve*'s) of the enrichment of the project
    directory *target* when *enriching*: it downloads its models' base model
    cards. Otherwise ``None``, *max_download_bytes* settled as having no
    effect (nothing else here downloads); ``None`` for an sdist archive
    (settled already)."""
    if not target.is_dir():
        return None
    if not enriching:
        settle_inert(PROJECT, target, {"max_download_bytes": max_download_bytes})
        return None
    return resolve()
