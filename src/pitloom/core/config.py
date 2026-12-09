# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Pitloom tool configuration: ``[tool.pitloom]`` of ``pyproject.toml`` (or
``[tool:pitloom]`` of ``setup.cfg``, or a file named by ``--config``).

See Also:
    :mod:`pitloom.core._config_types` for the ``PitloomConfig`` class definition.
    :mod:`pitloom.core._config_parse` for internal TOML parsing routines.
    :mod:`pitloom.core._config_parse_scan` for the file-scan key readers.
"""

from __future__ import annotations

from pitloom.core._config_keys import KNOWN_KEYS
from pitloom.core._config_legacy import (
    _MOVED_CREATION_KEYS,
    _MOVED_CREATION_KEYS_LIST_VALID,
    _MOVED_TOP_LEVEL_TABLES,
    _check_moved_creation_keys,
    _check_moved_flat_keys,
    _check_moved_top_level_tables,
)
from pitloom.core._config_parse import (
    _VALID_PRESERVE_SOURCE_METADATA,
    _VALID_PROVENANCE_DETAIL,
    _VALID_PROVENANCE_FORMATS,
    PYPROJECT_SOURCE,
    SETUP_CFG_SOURCE,
    _read_creators,
    _read_enrich_settings,
    _read_id_registry,
    _read_offline_setting,
    _read_provenance_settings,
    _read_tools,
    _read_use_lockfile_setting,
    parse_pitloom_config,
    pyproject_config_applies,
    read_pitloom_config,
    select_project_config,
)
from pitloom.core._config_parse_fragment import _read_fragments
from pitloom.core._config_parse_scan import (
    _read_content_type_overrides,
    _read_content_type_settings,
    _read_extract_file_header,
)
from pitloom.core._config_types import (
    _DEFAULT_PROVENANCE_SCHEMA,
    BOOL_KEYS,
    INT_KEYS,
    VALID_CONTENT_TYPE_DETECTORS,
    AssembleOptions,
    FragmentConfig,
    PitloomConfig,
)
from pitloom.core.content_type_config import ContentTypeConfig, ContentTypeOverride
from pitloom.core.creation import CreationMetadata, Creator, Tool
from pitloom.core.enrich_config import EnrichConfig
from pitloom.core.provenance import ProvenanceConfig

__all__ = [
    "AssembleOptions",
    "BOOL_KEYS",
    "ContentTypeConfig",
    "ContentTypeOverride",
    "CreationMetadata",
    "Creator",
    "EnrichConfig",
    "FragmentConfig",
    "INT_KEYS",
    "KNOWN_KEYS",
    "PitloomConfig",
    "ProvenanceConfig",
    "Tool",
    "VALID_CONTENT_TYPE_DETECTORS",
    "_DEFAULT_PROVENANCE_SCHEMA",
    "_MOVED_CREATION_KEYS",
    "_MOVED_CREATION_KEYS_LIST_VALID",
    "_MOVED_TOP_LEVEL_TABLES",
    "_VALID_PRESERVE_SOURCE_METADATA",
    "_VALID_PROVENANCE_DETAIL",
    "_VALID_PROVENANCE_FORMATS",
    "_check_moved_creation_keys",
    "_check_moved_flat_keys",
    "_check_moved_top_level_tables",
    "_read_content_type_overrides",
    "_read_content_type_settings",
    "_read_creators",
    "_read_enrich_settings",
    "_read_extract_file_header",
    "_read_fragments",
    "_read_id_registry",
    "_read_offline_setting",
    "_read_provenance_settings",
    "_read_tools",
    "_read_use_lockfile_setting",
    "parse_pitloom_config",
    "read_pitloom_config",
    "PYPROJECT_SOURCE",
    "SETUP_CFG_SOURCE",
    "pyproject_config_applies",
    "select_project_config",
]
