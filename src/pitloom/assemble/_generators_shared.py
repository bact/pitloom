# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Helpers shared by every SBOM generator.

See also:
- :mod:`pitloom.assemble._generators` for the project/sdist generator.
- :mod:`pitloom.assemble._generators_wheel` for the built-wheel generator.
- :mod:`pitloom.assemble._generators_env` for the installed-environment generator.
- :mod:`pitloom.assemble._model_generator` for AI model SBOM generation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3_bindings

from pitloom.core.acquisition import Acquisition, ArchiveFile
from pitloom.core.config import PitloomConfig
from pitloom.core.file_hash import sha256_digest
from pitloom.core.given_path import TypedPath
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.option_names import option_name
from pitloom.core.spdx_type import compact_type
from pitloom.core.wheel_canonical_name import SDIST_KIND, WHEEL_KIND
from pitloom.core.wheel_dist_info import is_wheel_path
from pitloom.export.hashes import sha256_of
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    IdRegistry,
    persist_registry,
)
from pitloom.logging_config import unsaid_lines
from pitloom.messages.targets import input_not_found, is_input_dir

# dataset_DatasetPackage is never harvested: a dataset id is pinned
# deliberately, by `loom id generate -e NAME:dataset_DatasetPackage` or
# `loom id import`, never from a run's fallback id. An ai_AIPackage is
# harvested only when hashed (see _harvestable).
_AUTO_HARVEST_EXCLUDED_TYPES = frozenset({DATASET_PACKAGE_TYPE})


#: Why an archive's *project_dir* does nothing without a registry.
_PROJECT_DIR_NO_REGISTRY = (
    "without an ID registry (it only sets the registry key prefix)"
)

#: Why ``update_id_registry`` does nothing without a registry.
_UPDATE_NO_REGISTRY = "without an ID registry (there is none to write ids to)"


def archive_project_dir(
    project_dir: Path | str | None, registry: IdRegistry | None, subject: object
) -> Path | None:
    """The project directory an sdist or wheel was built from, resolved, for
    ``FilesOrigin.project_dir``: its members are then keyed below that
    directory's prefix in *registry*, as ``embed-wheel --project-dir`` keys
    them. ``None`` when not given, and, with one ``WARNING:``, when there is
    no *registry* for it to act on.

    Raises:
        FileNotFoundError: *project_dir* is given and is not a directory.
    """
    if project_dir is None:
        return None
    path = Path(project_dir).resolve()
    if not is_input_dir(path):
        raise input_not_found("project directory", TypedPath(project_dir))
    if registry is None:
        warn_no_effect(subject, (option_name("project_dir"),), _PROJECT_DIR_NO_REGISTRY)
        return None
    return path


def archive_file_of(path: Path, acquisition: Acquisition | None) -> ArchiveFile | None:
    """The kind and SHA-256 of the wheel or sdist at *path*, read in chunks;
    ``None`` for a project directory, and for a download, whose *acquisition*
    holds them."""
    if acquisition is not None or not path.is_file():
        return None
    kind = WHEEL_KIND if is_wheel_path(path) else SDIST_KIND
    return ArchiveFile(kind=kind, sha256=sha256_digest(path).hex())


def names_registry(
    id_registry: str | Path | IdRegistry | None, config: PitloomConfig | None
) -> bool:
    """Whether a run is given an ID registry
    (:func:`~pitloom.id_registry.resolve_registry`'s own rule): *id_registry*,
    or *config*'s."""
    return id_registry is not None or (
        config is not None and config.id_registry is not None
    )


def settle_registry_update(
    update: bool | None,
    id_registry: str | Path | IdRegistry | None,
    config: PitloomConfig | None,
    subject: object,
) -> bool | None:
    """*update* (``update_id_registry`` as given, ``None`` when not); for
    ``True``, ``None`` with one ``WARNING:`` against *subject* when no ID
    registry is named (:func:`names_registry`): there is none to write to.
    ``False`` asks for no write, which is what such a run does, so nothing is
    said. A key of the configuration file is no option of this run, so it is
    not noted."""
    if not update or names_registry(id_registry, config):
        return update
    warn_no_effect(subject, (option_name("update_id_registry"),), _UPDATE_NO_REGISTRY)
    return None


def _harvestable(obj: Any) -> bool:
    """Return whether *obj* is safe for auto-harvest: not a dataset (see
    ``_AUTO_HARVEST_EXCLUDED_TYPES``), and an ``ai_AIPackage`` only when it
    carries a SHA-256. A hashed model's entry is content-gated and keyed by
    its file (one with no recorded key is left out unless the document
    holds that file: :func:`pitloom.id_registry._harvest._model_file_keys`);
    an unhashed model's name depends on which AI-format libraries extracted
    it."""
    type_name = compact_type(obj)
    if type_name == AI_PACKAGE_TYPE:
        return sha256_of(obj) is not None
    return type_name not in _AUTO_HARVEST_EXCLUDED_TYPES


def _sync_registry(
    exporter: Spdx3JsonExporter,
    registry: IdRegistry | None,
    update_id_registry: bool,
) -> None:
    """Harvest newly-minted ids from *exporter* back into *registry*.

    Elements that never looked the registry up
    (:attr:`~pitloom.export.spdx3_json.Spdx3JsonExporter.registry_non_readers`)
    are left out: neither written nor counted as a holder of their name,
    so the one element that does look a name up is written even when a
    non-reader shares its name. Each element is written under the key its
    lookup recorded
    (:attr:`~pitloom.export.spdx3_json.Spdx3JsonExporter.registry_keys`),
    else under its name.

    No-op when no registry was resolved or auto-update was disabled; a
    registry with no on-disk path to save to is not harvested into (the
    no-path ``WARNING:``, when a harvest would change it: a copy is
    harvested into, its lines unsaid). Saving and its log lines are
    :func:`~pitloom.id_registry.persist_registry`'s.
    """
    if registry is None or not update_id_registry:
        return
    filtered = spdx3_bindings.SHACLObjectSet()
    non_readers = exporter.registry_non_readers
    for obj in exporter.object_set.objects:
        if _harvestable(obj) and getattr(obj, "spdxId", None) not in non_readers:
            filtered.add(obj)

    keys, hashes = exporter.registry_keys, exporter.registry_hashes
    if registry.path is None:
        with unsaid_lines():
            new_ids, changed = _unsaved_copy(registry).harvest(
                filtered, keys=keys, hashes=hashes
            )
    else:
        new_ids, changed = registry.harvest(filtered, keys=keys, hashes=hashes)
    persist_registry(registry, new_ids, changed)


def _unsaved_copy(registry: IdRegistry) -> IdRegistry:
    """A copy of *registry*, with no file, to try a harvest on."""
    return IdRegistry(
        registry.namespace,
        dict(registry.elements),
        project_root=registry.project_root,
        id_counters=registry.id_counters,
        refuse_credentials=registry.refuse_credentials,
    )
