# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Deployed SBOM generator for the active installed environment.

See also:
- :mod:`pitloom.assemble._generators_shared` for the helpers shared with the
  other generators.
- :mod:`pitloom.assemble._generators` for the project/sdist generator.
- :mod:`pitloom.assemble._generators_wheel` for the built-wheel generator,
  which resolves its settings the same way.
"""

from __future__ import annotations

from pathlib import Path

from pitloom._sbom_io import refuse_empty_output, write_sbom_output
from pitloom.assemble._generators_shared import _sync_registry, settle_registry_update
from pitloom.assemble.spdx3.document import build_deployed
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import ConfigOverrides, resolve_standalone_config
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.document import DocumentModel
from pitloom.core.inert_options import ENV
from pitloom.core.installed_packages import installed_packages_on
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.run_route import run_settings_of
from pitloom.extract.env import packages_path, read_environment
from pitloom.extract.env_left_out import (
    packages_left_out,
    say_other_copies,
    say_versions_left_out,
    search_path,
)
from pitloom.extract.installed_misnamed import say_misnamed
from pitloom.id_registry import IdRegistry, resolve_registry
from pitloom.logging_config import configure_logging


@checked_bools
# pylint: disable-next=too-many-arguments,too-many-locals
def generate_env_sbom(
    *,
    output_path: Path | None = None,
    creation_metadata: CreationMetadata | None = None,
    pretty: bool | None = None,
    describe_relationship: bool | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    offline: bool | None = None,
    content_type_detector: str | None = None,
    license_variant: str | None = None,
    read_dependency_license_files: bool | None = None,
    update_id_registry: bool | None = None,
    max_source_metadata_bytes: int | None = None,
    pitloom_config: PitloomConfig | None = None,
    credentials: CredentialPolicy | None = None,
) -> str:
    """Generate a Deployed SPDX 3 SBOM for the current installed environment:
    the active one (``VIRTUAL_ENV``, else ``CONDA_PREFIX``), as ``pipdeptree``
    finds it, else the one Pitloom runs in. One ``INFO:`` says which.

    Settings and the registry resolve exactly as
    :func:`~pitloom.assemble.generate_wheel_sbom` describes: arguments, then
    an explicit *pitloom_config*, then the built-in defaults, with nothing
    borrowed from the current directory.

    ``content_type_detector`` applies here for one of its two jobs only: it
    steers whether each installed package's originator enrichment fetches a
    remote authors file. The per-file ``contentType`` half needs file
    scanning, which reading an installed environment never performs.

    *credentials* (:class:`~pitloom.core.credential_policy.CredentialPolicy`)
    adds to the credentials *pitloom_config* accepts.

    Raises:
        pitloom.messages.CodedOSError: The system refused a write
            (``file-unwritable``): the ``-o`` copy at *output_path* (as
            given).
    """
    configure_logging()
    refuse_empty_output(output_path)
    update_id_registry = settle_registry_update(
        update_id_registry, id_registry, pitloom_config, "env"
    )
    cfg = resolve_standalone_config(
        pitloom_config,
        ConfigOverrides(
            provenance=provenance,
            offline=offline,
            content_type_detector=content_type_detector,
            license_variant=license_variant,
            read_dependency_license_files=read_dependency_license_files,
            pretty=pretty,
            describe_relationship=describe_relationship,
            update_id_registry=update_id_registry,
            max_source_metadata_bytes=max_source_metadata_bytes,
            credentials=credentials,
        ),
    )
    # Resolved before the expensive read_environment() call (pipdeptree)
    # below -- a declared-but-missing/malformed registry should fail fast,
    # never after paying for a full environment scan first.
    resolved_registry = resolve_registry(
        id_registry,
        cfg.id_registry,
        None,
        refuse_credentials=cfg.credential_policy.refuse,
    )
    environment = read_environment()
    folders = search_path(environment.python)
    path = packages_path(environment, folders)

    doc = DocumentModel(
        project=environment.metadata,
        creation_metadata=creation_metadata or cfg.used_creation_metadata(),
        ai_models=[],
    )
    left_out = packages_left_out(environment.tree, folders, environment.unnamed)
    with installed_packages_on(path):
        say_other_copies(environment.tree, folders)
        say_misnamed(folders)
        say_versions_left_out(environment.unversioned)
        exporter = build_deployed(
            doc,
            env_tree=environment.tree,
            left_out=left_out,
            registry=resolved_registry,
            **cfg.assemble_options,
            run_settings=run_settings_of(
                cfg,
                ENV,
                has_registry=resolved_registry is not None,
                build_options=None,
            ),
        )

    # Before the registry is written: a refused SBOM leaves it unchanged.
    sbom_json = exporter.to_json(
        pretty=cfg.pretty,
        describe_relationship=bool(cfg.describe_relationship),
        credentials=cfg.credential_policy,
    )

    _sync_registry(exporter, resolved_registry, cfg.update_id_registry)

    write_sbom_output(sbom_json, output_path)

    return sbom_json
