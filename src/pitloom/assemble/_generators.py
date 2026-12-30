# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Project (and sdist) SBOM generator.

See also:
- :mod:`pitloom.assemble._generators_shared` for the helpers shared with
  the other generators.
- :mod:`pitloom.assemble._generators_wheel` for the built-wheel generator.
- :mod:`pitloom.assemble._generators_env` for the installed-environment
  generator.
- :mod:`pitloom.assemble._generators_pypi` for an sdist named by a PyPI URL,
  which it delegates to and which reads the download here.
- :mod:`pitloom.assemble._generators_project_options` for the options it
  settles before it resolves its config.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3_bindings

from pitloom._sbom_io import (
    refuse_empty_output,
    refuse_empty_path,
    write_sbom_output,
)
from pitloom.assemble._generators_project_options import (
    warn_if_metadata_without_config,
)
from pitloom.assemble._generators_pypi import generate_pypi_sbom
from pitloom.assemble._generators_shared import (
    _sync_registry,
    archive_file_of,
    archive_project_dir,
    settle_registry_update,
)
from pitloom.assemble.spdx3.document import build
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core._models_wheel_dispatch import _noop_cleanup
from pitloom.core.acquisition import Acquisition
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.build_options import BuildOptions
from pitloom.core.build_signals import TerminationGuard
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import (
    ConfigOverrides,
    apply_overrides,
    overrides_without,
    require_download_override,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.document import DocumentModel, project_document_fields
from pitloom.core.git_state import GitState
from pitloom.core.given_path import TypedPath
from pitloom.core.inert_options import (
    PROJECT,
    SDIST,
    project_target_kind,
    settle_inert,
)
from pitloom.core.models import get_wheel_files
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.project import FilesOrigin, ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.provenance_scan_options import (
    ScanArgument,
    provenance_scan_argument,
)
from pitloom.core.run_route import run_settings_of
from pitloom.core.unseen_payload import UnseenPayload
from pitloom.core.walk_rules import without_registry_copies
from pitloom.enrich import kit_runner, run_enrichers_for_models, without_scan
from pitloom.extract.project import resolve_project_with_lockfile
from pitloom.extract.project._project_unnamed import warn_project_unnamed
from pitloom.extract.remote.huggingface import refuse_hub_model_target
from pitloom.extract.remote.pypi import SDIST as SDIST_FILE
from pitloom.extract.remote.pypi_url import is_pypi_url
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.id_registry import (
    IdRegistry,
    registry_base_dir,
    registry_copy,
    registry_file_path,
    resolve_registry,
)
from pitloom.logging_config import configure_logging
from pitloom.messages.config import require_path_argument
from pitloom.messages.targets import refuse_empty_input


def _settled_project(
    target: Path,
    use_lockfile: bool | None,
    metadata: ProjectMetadata | None,
    config: PitloomConfig | None,
    allow_build: bool,
) -> tuple[ProjectMetadata, PitloomConfig]:
    """*metadata* and *config* when both are given, else both read from
    *target* (with *allow_build*), with a ``WARNING:`` when the project has no name."""
    if metadata is None or config is None:
        warn_if_metadata_without_config(metadata, config, target)
        metadata, config, _ = resolve_project_with_lockfile(
            target, use_lockfile, config, allow_build=allow_build
        )
    warn_project_unnamed(target, metadata)
    return metadata, config


@checked_bools
# pylint: disable-next=too-many-arguments,too-many-locals
def generate_project_sbom(
    project_target: Path | str,
    *,
    output_path: Path | None = None,
    creation_metadata: CreationMetadata | None = None,
    pretty: bool | None = None,
    describe_relationship: bool | None = None,
    project_metadata: ProjectMetadata | None = None,
    pitloom_config: PitloomConfig | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    enrich: bool | None = None,
    extract_file_header: bool | None = None,
    scan_model_usage: bool | None = None,
    trust_model_files: bool | None = None,
    content_type: bool | None = None,
    content_type_detector: str | None = None,
    license_variant: str | None = None,
    read_dependency_license_files: bool | None = None,
    offline: bool | None = None,
    update_id_registry: bool | None = None,
    use_lockfile: bool | None = None,
    build_options: BuildOptions = BuildOptions(),
    max_source_metadata_bytes: int | None = None,
    project_dir: Path | str | None = None,
    check_url: Callable[[str], None] | None = None,
    max_download_bytes: int | None = None,
    acquisition: Acquisition | None = None,
    git_state: GitState | None = None,
    credentials: CredentialPolicy | None = None,
    provenance_scan: ScanArgument = None,
) -> str:
    """Generate a Source SPDX 3 SBOM for a Python project or sdist archive.

    *project_target* may be a PyPI project or release URL (a ``str``; a
    :class:`~pathlib.Path` is always local): the release's sdist is
    downloaded and read (:func:`~pitloom.assemble.generate_pypi_sbom`, which
    never reads the sdist's own ``[tool.pitloom]``): *check_url* is called
    with every URL of the release lookup and the download before it is
    requested (a dependency's licence lookup does not pass through it), and
    *max_download_bytes* caps the file; *project_metadata* then has no effect,
    with one ``WARNING:``. For a local target *check_url* is not used and
    *max_download_bytes* has no effect (one ``WARNING:``; an invalid value
    raises all the same). *acquisition* records how an sdist was downloaded
    (set by :func:`~pitloom.assemble.generate_pypi_sbom`): one provenance
    record on the main package, nothing else. *git_state* is what a Git
    address resolved to (set by :func:`~pitloom.assemble.generate_git_sbom`):
    the commit read on the main package, and what the run record keeps of
    the address.

    ``build_options`` (see :class:`~pitloom.core.build_options.BuildOptions`),
    unlike every other flag-shaped parameter here, deliberately has no
    ``pitloom_config.*`` fallback to defer to when unset. A caller must
    pass ``BuildOptions(allow=True)`` explicitly every time it wants
    Pitloom to execute the target project's own PEP 517 build backend;
    there is no config-cascade layer for it, since the config file lives
    in the (untrusted) project being scanned and must never be able to
    silently opt itself into code execution. For an sdist archive target
    every given build flag is ignored with one ``WARNING:`` each.

    Settings come from the arguments, then *pitloom_config*, then the
    target's own ``[tool.pitloom]``, then the built-in defaults.
    *pitloom_config* alone replaces the target's config (``--config``); the
    project metadata is still read from *project_target*, and its lock-file
    cascade follows ``use_lockfile``, else *pitloom_config*'s
    ``use-lockfile``.

    ``use_lockfile`` only affects metadata resolved by this call: if the
    caller pre-supplies BOTH ``project_metadata`` and ``pitloom_config``
    together, this parameter has no effect -- the lock-file cascade
    decision was already made when that metadata was produced, and the run
    record's ``lock_file_use`` is that of *pitloom_config*.
    *project_metadata* alone is not supported: it is re-read from
    *project_target*, with a ``WARNING:`` explaining why (see "no silent
    deviations" in AGENTS.md).

    For an sdist archive, ``extract_file_header``, ``content_type``,
    ``enrich``, ``scan_model_usage``, ``use_lockfile`` and
    ``trust_model_files`` have no effect, and for a directory
    ``trust_model_files`` has none; each warns when given (see
    :data:`pitloom.core.inert_options.INERT`). ``max_model_extract_bytes``
    is no parameter here: a caller forwarding it settles it with
    :func:`~pitloom.core.inert_options.forward_options` and
    :func:`~pitloom.core.inert_options.project_target_kind`.

    *project_dir* names the project directory an sdist archive was built
    from: its members are then keyed below that directory's path from the
    registry's root (a registry above the project, a monorepo), as
    ``embed-wheel --project-dir`` keys a wheel's. Nothing is read from it;
    without a registry it has no effect, with one ``WARNING:``, and for a
    directory target it has none (that directory is the project).

    *credentials* (:class:`~pitloom.core.credential_policy.CredentialPolicy`)
    adds to the credentials *pitloom_config* accepts; it never replaces them.

    *license_variant* (``"only"``, ``"or-later"``, ``"none"``) is the variant
    concluded, for the project and its dependencies, where nothing states
    one: ``GPL-2.0-only``, ``GPL-2.0-or-later`` or ``GPL-2.0``; a declared
    licence never changes. *read_dependency_license_files* reads an installed
    dependency's own licence files also beside an SPDX licence its metadata
    states. Both mean the same in every generator that takes them.

    *provenance_scan* (``True``, or a
    :class:`~pitloom.core.provenance_scan_options.ProvenanceScanOptions`)
    runs Cisco's Model Provenance Kit on each local AI model folder of a
    project directory (:mod:`pitloom.enrich.provenance_kit._runner`),
    whether or not *enrich* is set. The kit must be there: the call fails
    before anything is scanned or built when it is not
    (``provenance-kit-missing``, ``input-not-found``,
    ``provenance-scan-unusable/kit-command``,
    ``provenance-scan-unusable/start``). No ``[tool.pitloom]`` key sets it.
    It has no effect for an sdist archive or a PyPI URL.

    Raises:
        pitloom.messages.CodedTypeError: An argument is of the wrong type
            (a path that is no ``str`` or ``os.PathLike``, a ``bool``
            that is not one): ``option-invalid``, before anything is read.
        pitloom.messages.CodedValueError: *project_dir* is given as ``""``
            (``option-invalid``), refused before anything is read: never
            read as the current directory.
        FileNotFoundError: *project_dir* is given for an sdist and is not a
            directory; *project_target* is given as empty
            (``input-not-found``).
        ValueError: *project_target* is a Hugging Face model URL
            (``target-wrong-format``), or a malformed one
            (``hf-url-invalid``):
            :func:`~pitloom.extract.remote.huggingface.refuse_hub_model_target`.
        pitloom.extract.remote.errors.RemoteSourceError: a PyPI URL's sdist
            could not be fetched or verified (``pypi.*``).
        pitloom.messages.CodedOSError: The system refused a write
            (``file-unwritable``): the ``-o`` copy at *output_path* (as
            given).
    """
    configure_logging()
    refuse_empty_output(output_path)
    require_path_argument(project_target, "project_target")
    if project_dir is not None:
        refuse_empty_path(project_dir, "project_dir")
    refuse_empty_input(project_target, "project path")
    refuse_hub_model_target(project_target)
    scan_given = provenance_scan_argument(provenance_scan)
    if isinstance(project_target, str) and is_pypi_url(project_target):
        if project_metadata is not None:
            warn_no_effect(
                project_target,
                ("project_metadata",),
                "for a PyPI URL target (the metadata is read from the downloaded "
                "sdist)",
            )
        return generate_pypi_sbom(
            project_target,
            kind=SDIST_FILE,
            check_url=check_url,
            max_download_bytes=max_download_bytes,
            output_path=output_path,
            creation_metadata=creation_metadata,
            pretty=pretty,
            describe_relationship=describe_relationship,
            pitloom_config=pitloom_config,
            id_registry=id_registry,
            provenance=provenance,
            enrich=enrich,
            extract_file_header=extract_file_header,
            scan_model_usage=scan_model_usage,
            trust_model_files=trust_model_files,
            content_type=content_type,
            content_type_detector=content_type_detector,
            license_variant=license_variant,
            read_dependency_license_files=read_dependency_license_files,
            offline=offline,
            update_id_registry=update_id_registry,
            use_lockfile=use_lockfile,
            build_options=build_options,
            max_source_metadata_bytes=max_source_metadata_bytes,
            project_dir=project_dir,
            credentials=credentials,
            provenance_scan=scan_given,
        )
    if max_download_bytes is not None:
        require_download_override(max_download_bytes)  # even if inert
    # Named as given in a message (a URL's "//" kept).
    target_path = TypedPath(project_target)

    # A cheap stat, before any project-metadata/lock-file read, so the
    # build-flag WARNING: is the first thing this call logs.
    build_options = build_options.settle_target(target_path)

    kind = project_target_kind(target_path)
    if kind == SDIST:
        # Every option is passed, so an INERT[SDIST] entry needs no change
        # here.
        inert = settle_inert(
            SDIST,
            target_path,
            {
                "pretty": pretty,
                "describe_relationship": describe_relationship,
                "enrich": enrich,
                "extract_file_header": extract_file_header,
                "scan_model_usage": scan_model_usage,
                "trust_model_files": trust_model_files,
                "content_type": content_type,
                "content_type_detector": content_type_detector,
                "license_variant": license_variant,
                "read_dependency_license_files": read_dependency_license_files,
                "max_source_metadata_bytes": max_source_metadata_bytes,
                "offline": offline,
                "id_registry": id_registry,
                "update_id_registry": update_id_registry,
                "creation_metadata": creation_metadata,
                "use_lockfile": use_lockfile,
                "project_dir": project_dir,
                "max_download_bytes": max_download_bytes,
                "provenance_scan": scan_given,
            },
        )
    else:
        inert = settle_inert(
            PROJECT,
            target_path,
            {
                "trust_model_files": trust_model_files,
                "project_dir": project_dir,
                "max_download_bytes": max_download_bytes,
            },
        )

    project_metadata, pitloom_config = _settled_project(
        target_path,
        use_lockfile,
        project_metadata,
        pitloom_config,
        build_options.allow,
    )

    overrides = ConfigOverrides(
        provenance=provenance,
        enrich=enrich,
        extract_file_header=extract_file_header,
        scan_model_usage=scan_model_usage,
        content_type=content_type,
        content_type_detector=content_type_detector,
        license_variant=license_variant,
        read_dependency_license_files=read_dependency_license_files,
        offline=offline,
        pretty=pretty,
        describe_relationship=describe_relationship,
        update_id_registry=settle_registry_update(
            update_id_registry, id_registry, pitloom_config, target_path
        ),
        max_source_metadata_bytes=max_source_metadata_bytes,
        credentials=credentials,
        provenance_scan=scan_given,
    )
    cfg = apply_overrides(pitloom_config, overrides_without(overrides, inert))
    # Looked for before the scan and any build: a kit that is not there
    # fails fast. None for an sdist archive, whose models are not scanned,
    # also when a library caller's own config asks for the scan.
    enrich_config = cfg.enrich if target_path.is_dir() else without_scan(cfg.enrich)
    runner = kit_runner(enrich_config)

    resolved_registry = resolve_registry(
        id_registry,
        cfg.id_registry,
        registry_base_dir(target_path),
        refuse_credentials=cfg.credential_policy.refuse,
    )
    sdist_project_dir = (
        archive_project_dir(project_dir, resolved_registry, target_path)
        if target_path.is_file()
        else None
    )

    # Owns SIGTERM/SIGHUP handling for the whole lifetime of a
    # build-and-read result: once a build ran, a signal until the end of
    # this block removes its extraction directory before the process
    # ends (see pitloom.core.build_signals). Without a build, inert.
    unseen = UnseenPayload()
    with TerminationGuard():
        if target_path.is_file():
            # Warned above, before metadata resolution -- nothing left to
            # warn about here. An sdist's copy of an in-tree registry is
            # left out as discovery leaves out the file.
            merkle_root = None
            project_files = without_registry_copies(
                project_metadata.files,
                registry_copy(resolved_registry, sdist_project_dir),
                in_sdist=True,
            )
            cleanup_discovery: Callable[[], None] = _noop_cleanup
        else:
            merkle_root, project_files, cleanup_discovery = get_wheel_files(
                target_path,
                scan_file_headers=cfg.extract_file_header,
                detect_content_type=cfg.content_type.enabled,
                content_type_detector=cfg.content_type.detector,
                content_type_overrides=cfg.content_type.overrides,
                build_options=build_options,
                exclude_path=registry_file_path(resolved_registry),
                unseen=unseen,
            )

        # cleanup_discovery (removes --allow-build's extraction directory
        # or a PDM discovery's build directory) must stay alive -- and this
        # whole block must run inside its try -- through every step below
        # that either re-reads a ProjectFile's bytes from disk via
        # physical_path (AI-model scanning, enrichment) or could itself
        # raise before reaching them (the fresh-containers copy): any of
        # these raising before cleanup_discovery() runs would leak that
        # temp directory. Nothing after this block reads file bytes again
        # (document assembly only uses distribution_path/physical_path as
        # string keys, never re-opens the file).
        try:
            # `project_files` becomes the metadata's authoritative file
            # list. Every other dict/list field gets its own fresh copy too,
            # so nothing downstream can mutate the caller's own
            # `project_metadata`.
            project_metadata = project_metadata.replace_with_fresh_containers(
                files=project_files, unseen_payload=unseen
            )

            ai_models = (
                scan_project_for_ai_models(
                    target_path,
                    project_files,
                    scan_usage=cfg.scan_model_usage is True,
                    usage_hint=lambda: cfg.scan_model_usage is None,
                )
                if target_path.is_dir()
                else []
            )

            enrichment_results_by_model = run_enrichers_for_models(
                ai_models, enrich_config, target_path, runner=runner
            )
        finally:
            cleanup_discovery()

    doc = DocumentModel(
        creation_metadata=creation_metadata or cfg.used_creation_metadata(),
        ai_models=ai_models,
        acquisition=acquisition,
        archive_file=archive_file_of(target_path, acquisition),
        git_state=git_state,
        files_origin=(
            FilesOrigin(project_dir=sdist_project_dir, archive=True, sdist=True)
            if target_path.is_file()
            else FilesOrigin(project_dir=target_path)
        ),
        # An sdist that states no name, or a project stated as UNKNOWN, is
        # "unknown": a placeholder.
        **project_document_fields(project_metadata, target_path),
    )
    exporter = build(
        doc,
        merkle_root=merkle_root,
        sbom_type=spdx3_bindings.software_SbomType.source,
        registry=resolved_registry,
        enrichment_results_by_model=enrichment_results_by_model,
        **cfg.assemble_options,
        run_settings=run_settings_of(
            cfg,
            kind,
            has_registry=resolved_registry is not None,
            build_options=build_options,
        ),
    )

    if target_path.is_dir():
        merge_fragments(target_path, cfg.fragments, exporter)

    # Before the registry is written: a refused SBOM leaves it unchanged.
    sbom_json = exporter.to_json(
        pretty=cfg.pretty,
        describe_relationship=bool(cfg.describe_relationship),
        credentials=cfg.credential_policy,
    )

    _sync_registry(exporter, resolved_registry, cfg.update_id_registry)

    write_sbom_output(sbom_json, output_path)

    return sbom_json
