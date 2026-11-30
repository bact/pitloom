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
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3_bindings

from pitloom._sbom_io import (
    refuse_empty_output,
    refuse_empty_path,
    write_sbom_output,
)
from pitloom.assemble._generators_pypi import generate_pypi_sbom
from pitloom.assemble._generators_shared import _sync_registry, archive_project_dir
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
    enrichment_requested,
    require_download_override,
    resolve_fetch_policy,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.document import DocumentModel
from pitloom.core.enrich_config import (
    EnrichConfig,
    ReportArgument,
    provenance_report_argument,
)
from pitloom.core.fetch_policy import RemoteFetchPolicy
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
from pitloom.core.provenance_finding import KitReport
from pitloom.core.provenance_scan_options import (
    ScanArgument,
    provenance_scan_argument,
)
from pitloom.core.walk_rules import without_registry_copies
from pitloom.enrich import kit_runner, run_enrichers_for_models, without_scan
from pitloom.enrich.provenance_kit import KitRunner, load_reports
from pitloom.extract.project import resolve_project_with_lockfile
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


def _warn_if_metadata_without_config(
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


def _enrichment_policy(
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


def _kit_inputs(
    config: EnrichConfig, target: Path
) -> tuple[list[KitReport], KitRunner | None]:
    """The Model Provenance Kit reports *config* names and its runner
    (:func:`~pitloom.enrich.kit_runner`), for the project directory
    *target*: read and looked for before the scan and any build, so a
    report that cannot be used, or a kit that is not there, fails fast.
    Neither for an sdist archive, whose models are not scanned.

    Raises:
        pitloom.messages.CodedFileNotFoundError: A report, or the kit, is
            not there.
        pitloom.messages.CodedValueError: A report cannot be used, or the
            kit's executable is refused.
    """
    if not target.is_dir():
        return [], None
    return load_reports(config.provenance_reports, target), kit_runner(config)


# pylint: disable=too-many-arguments,too-many-locals,too-many-positional-arguments
@checked_bools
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
    content_type_method: str | None = None,
    offline: bool | None = None,
    update_id_registry: bool | None = None,
    use_lockfile: bool | None = None,
    build_options: BuildOptions = BuildOptions(),
    max_source_metadata_bytes: int | None = None,
    project_dir: Path | str | None = None,
    check_url: Callable[[str], None] | None = None,
    max_download_bytes: int | None = None,
    acquisition: Acquisition | None = None,
    credentials: CredentialPolicy | None = None,
    provenance_report: ReportArgument = None,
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
    with one ``WARNING:``. For a local directory with enrichment on (*enrich*,
    else the config's), its AI models' declared base models are looked up on
    the Hugging Face Hub under the same policy (*offline*, *check_url*,
    *max_download_bytes*, else the config's); otherwise, and for an sdist
    archive, *check_url* is not used and *max_download_bytes* has no effect
    (one ``WARNING:``; an invalid value raises all the same). *acquisition*
    records how an sdist was downloaded (set by
    :func:`~pitloom.assemble.generate_pypi_sbom`): one provenance record on
    the main package, nothing else.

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
    decision was already made when that metadata was produced.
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

    *provenance_report* names Model Provenance Kit reports (a path, or a
    list of them), in place of the config's ``provenance-report``; a
    relative one resolves against the project directory, as the config's
    does. Each is read before the project's models are scanned, whatever
    *enrich* says, and applied to the models it is about
    (:mod:`pitloom.enrich.provenance_kit`); no effect on an sdist.

    *provenance_scan* (``True``, or a
    :class:`~pitloom.core.provenance_scan_options.ProvenanceScanOptions`)
    runs Cisco's Model Provenance Kit on the folder of each AI model the
    project holds that the kit reads, as
    :func:`~pitloom.assemble.generate_model_sbom` does; no
    ``[tool.pitloom]`` key sets it, and it has no effect on an sdist.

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
        pitloom.messages.CodedFileNotFoundError: With *provenance_scan*,
            no ``provenancekit`` is on ``PATH`` (``provenance-kit-missing``)
            or the command named is not there (``input-not-found``), before
            any model is read or any build runs.
        pitloom.messages.CodedValueError: With *provenance_scan*, the
            kit's executable is a file not run
            (``provenance-scan-unusable/kit-command``), as early.
        pitloom.messages.CodedRuntimeError: With *provenance_scan*, the
            system would not start it (``provenance-scan-unusable/start``).
    """
    configure_logging()
    refuse_empty_output(output_path)
    require_path_argument(project_target, "project_target")
    if project_dir is not None:
        refuse_empty_path(project_dir, "project_dir")
    refuse_empty_input(project_target, "project path")
    refuse_hub_model_target(project_target)
    reports_given = provenance_report_argument(provenance_report)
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
            content_type_method=content_type_method,
            offline=offline,
            update_id_registry=update_id_registry,
            use_lockfile=use_lockfile,
            build_options=build_options,
            max_source_metadata_bytes=max_source_metadata_bytes,
            project_dir=project_dir,
            credentials=credentials,
            provenance_report=reports_given,
            provenance_scan=scan_given,
        )
    if max_download_bytes is not None:
        require_download_override(max_download_bytes)  # even if inert
    # Named as given in a message (a URL's "//" kept).
    target_path = TypedPath(project_target)

    # A cheap stat, before any project-metadata/lock-file read, so the
    # build-flag WARNING: is the first thing this call logs.
    build_options = build_options.settle_target(target_path)

    if project_target_kind(target_path) == SDIST:
        # Every option is passed, so an INERT[SDIST] entry needs no change
        # here.
        settle_inert(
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
                "content_type_method": content_type_method,
                "max_source_metadata_bytes": max_source_metadata_bytes,
                "offline": offline,
                "id_registry": id_registry,
                "update_id_registry": update_id_registry,
                "creation_metadata": creation_metadata,
                "use_lockfile": use_lockfile,
                "project_dir": project_dir,
                "max_download_bytes": max_download_bytes,
                "provenance_report": reports_given,
                "provenance_scan": scan_given,
            },
        )
        reports_given = None
        scan_given = None
    else:
        settle_inert(
            PROJECT,
            target_path,
            {"trust_model_files": trust_model_files, "project_dir": project_dir},
        )

    if project_metadata is None or pitloom_config is None:
        _warn_if_metadata_without_config(project_metadata, pitloom_config, target_path)
        project_metadata, pitloom_config, _ = resolve_project_with_lockfile(
            target_path, use_lockfile, pitloom_config
        )

    # Settled before the overrides apply, as every other option is: without
    # enrichment nothing here downloads.
    policy = _enrichment_policy(
        target_path,
        enrichment_requested(enrich, pitloom_config),
        max_download_bytes,
        functools.partial(
            resolve_fetch_policy,
            pitloom_config,
            offline=offline,
            max_download_bytes=max_download_bytes,
            check_url=check_url,
        ),
    )
    cfg = apply_overrides(
        pitloom_config,
        ConfigOverrides(
            provenance=provenance,
            enrich=enrich,
            extract_file_header=extract_file_header,
            scan_model_usage=scan_model_usage,
            content_type=content_type,
            content_type_method=content_type_method,
            offline=offline,
            pretty=pretty,
            describe_relationship=describe_relationship,
            update_id_registry=update_id_registry,
            max_source_metadata_bytes=max_source_metadata_bytes,
            credentials=credentials,
            provenance_report=reports_given,
            provenance_scan=scan_given,
        ),
    )
    reports, runner = _kit_inputs(cfg.enrich, target_path)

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
                content_type_method=cfg.content_type.method,
                content_type_overrides=cfg.content_type.overrides,
                build_options=build_options,
                exclude_path=registry_file_path(resolved_registry),
            )

        # cleanup_discovery (a no-op unless --allow-build's build-and-read
        # sourced project_files) must stay alive -- and this whole block
        # must run inside its try -- through every step below that either
        # re-reads a ProjectFile's bytes from disk via physical_path (AI-
        # model scanning, enrichment) or could itself raise before reaching
        # them (the fresh-containers copy): any of these raising before
        # cleanup_discovery() runs would leak the build-and-read temp
        # directory. Nothing after this block reads file bytes again
        # (document assembly only uses distribution_path/physical_path as
        # string keys, never re-opens the file).
        try:
            # `project_files` becomes the metadata's authoritative file
            # list. Every other dict/list field gets its own fresh copy too,
            # so nothing downstream can mutate the caller's own
            # `project_metadata`.
            project_metadata = project_metadata.replace_with_fresh_containers(
                files=project_files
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
                ai_models,
                # An sdist archive has no runner (_kit_inputs): the scan has
                # no effect there, also when a library caller's own config
                # asks for it.
                cfg.enrich if target_path.is_dir() else without_scan(cfg.enrich),
                target_path,
                reports=reports,
                runner=runner,
                policy=policy,
            )
        finally:
            cleanup_discovery()

    doc = DocumentModel(
        project=project_metadata,
        creation_metadata=creation_metadata or cfg.creation_metadata,
        ai_models=ai_models,
        acquisition=acquisition,
        files_origin=(
            FilesOrigin(project_dir=sdist_project_dir, archive=True, sdist=True)
            if target_path.is_file()
            else FilesOrigin(project_dir=target_path)
        ),
    )
    exporter = build(
        doc,
        merkle_root=merkle_root,
        sbom_type=spdx3_bindings.software_SbomType.source,
        registry=resolved_registry,
        enrichment_results_by_model=enrichment_results_by_model,
        **cfg.assemble_options,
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
