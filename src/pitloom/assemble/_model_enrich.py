# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The AI model enrichment fragment generator (``enrich_model``) and the
document identity a fragment merges into.

See also: :mod:`pitloom.assemble._model_generator` (the SBOM) and
:mod:`pitloom.assemble._model_local` (the steps both share).
"""

from __future__ import annotations

import dataclasses
import functools
import logging
from collections.abc import Callable
from pathlib import Path

from pitloom._sbom_io import refuse_empty_output, write_sbom_output
from pitloom.assemble._model_local import (
    model_file_sha256,
    model_registry_id,
    read_local_model,
)
from pitloom.assemble.spdx3.document import build_enrichment_fragment
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import (
    ConfigOverrides,
    require_download_override,
    resolve_fetch_policy,
    resolve_standalone_config,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.enrich_config import ReportArgument, provenance_report_argument
from pitloom.core.given_path import TypedPath
from pitloom.core.inert_options import (
    ENRICH_STANDALONE,
    SDIST,
    settle_inert,
)
from pitloom.core.models import compute_doc_uuid, generate_spdx_id, get_wheel_files
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.option_names import option_name
from pitloom.core.project import ProjectMetadata, is_sdist_archive
from pitloom.core.provenance_scan_options import (
    ScanArgument,
    provenance_scan_argument,
)
from pitloom.enrich import kit_runner, run_enrichers
from pitloom.enrich.provenance_kit import load_reports
from pitloom.extract.project import resolve_project_with_lockfile
from pitloom.extract.remote import is_huggingface_source
from pitloom.id_registry import (
    IdRegistry,
    registry_base_dir,
    registry_file_path,
    resolve_registry,
)
from pitloom.logging_config import configure_logging
from pitloom.messages.config import (
    Parameter,
    invalid_value,
    require_path_argument,
)
from pitloom.messages.targets import MODEL_FILE_KIND, refuse_empty_input

log = logging.getLogger(__name__)


def doc_identity_of(
    project_dir: Path,
    project_metadata: ProjectMetadata,
    registry: IdRegistry | None = None,
) -> tuple[str, str]:
    """``(doc_name, doc_uuid)`` for *project_metadata*, resolved from
    *project_dir* (see :func:`~pitloom.core.models.compute_doc_uuid` for
    the content-addressing this ``doc_uuid`` is built from).

    For a project directory, ``doc_uuid`` includes the Merkle root of
    :func:`~pitloom.core.models.get_wheel_files`'s resolved file set, so it
    changes whenever that set changes for this project -- including when a
    backend's file-discovery accuracy improves without any file on disk
    actually changing. An sdist target has no file walk, so no Merkle root.
    Callers merging an enrichment fragment against a
    previously-generated SBOM should regenerate that base SBOM first
    after a Pitloom upgrade that changes file discovery for this
    project's backend, or the fragment's element references may not
    match the base document's spdxIds.

    The file walk leaves out *registry*'s own file, as in the project's
    SBOM, so both compute the same Merkle root.
    """
    # No build_options (no --allow-build) for either caller, enrich_model()
    # and project_document_id(), so the returned cleanup is a no-op.
    merkle_root: str | None = None
    if not project_dir.is_file():  # an sdist has no file walk, as in its SBOM
        merkle_root, project_files, _cleanup = get_wheel_files(
            project_dir, exclude_path=registry_file_path(registry)
        )
        _cleanup()
        project_metadata.files = project_files
    doc_uuid = compute_doc_uuid(
        name=project_metadata.name,
        version=project_metadata.version or "unknown",
        dependencies=project_metadata.dependencies,
        merkle_root=merkle_root,
        locked_dependencies=project_metadata.locked_dependencies,
        locked_dependencies_seed=project_metadata.locked_dependencies_seed(),
    )
    return project_metadata.name, doc_uuid


def project_document_id(project_dir: Path) -> str:
    """The ``SpdxDocument`` id a ``loom project`` build of *project_dir*
    gives (without ``--allow-build``), resolved as :func:`doc_identity_of`
    resolves it; ``loom fragment list`` compares fragments with it."""
    configure_logging()
    metadata, config, _path = resolve_project_with_lockfile(project_dir, None)
    registry = resolve_registry(
        None,
        config.id_registry,
        registry_base_dir(project_dir),
        refuse_credentials=config.credential_policy.refuse,
    )
    doc_name, doc_uuid = doc_identity_of(project_dir, metadata, registry)
    return generate_spdx_id("SpdxDocument", doc_name=doc_name, doc_uuid=doc_uuid)


# pylint: disable=too-many-arguments,too-many-locals
@checked_bools
def enrich_model(
    source: Path | str,
    *,
    output_path: Path | None = None,
    creation_metadata: CreationMetadata | None = None,
    pretty: bool | None = None,
    enrich: bool | None = None,
    project_target: Path | str | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    use_lockfile: bool | None = None,
    pitloom_config: PitloomConfig | None = None,
    credentials: CredentialPolicy | None = None,
    provenance_report: ReportArgument = None,
    provenance_scan: ScanArgument = None,
    max_download_bytes: int | None = None,
    check_url: Callable[[str], None] | None = None,
) -> str:
    """Run enrichment only for a local model file.

    Settings come from the arguments, then an explicit *pitloom_config*,
    then the built-in defaults; nothing is read from the current directory
    or from the model file's directory. The registry is *id_registry*,
    else the explicit config's ``id-registry``; with *project_target*, the
    project's own ``id-registry`` key applies instead, since that project
    is the document the fragment will merge into, and the credentials its
    config accepts join those of *pitloom_config* and *credentials*
    (:class:`~pitloom.core.credential_policy.CredentialPolicy`).
    *provenance_report* is as :func:`generate_model_sbom` takes it (a
    relative path against the current directory); the fragment then holds
    the kit's findings too, as it does those of a run of the kit with
    *provenance_scan* (as :func:`generate_model_sbom` takes it;
    *pitloom_config*'s ``offline`` then passes the kit no Hugging Face id).

    The model's declared base models are looked up on the Hugging Face Hub
    (their cards' datasets) under the policy every remote route resolves
    (:func:`~pitloom.core.config_cascade.resolve_fetch_policy`):
    *pitloom_config*'s ``offline`` fetches nothing; each card is capped at
    *max_download_bytes* (else *pitloom_config*'s ``max-download-bytes``,
    else 512 MiB); *check_url* is called with each URL before it is
    requested. With *enrich* ``False`` none is looked up, and
    *max_download_bytes* has no effect (one ``WARNING:``).

    Raises:
        pitloom.messages.CodedTypeError: An argument is of the wrong type
            (a path that is no ``str`` or ``os.PathLike``, a ``bool``
            that is not one): ``option-invalid``, before anything is read.
        pitloom.messages.CodedFileNotFoundError: *source* is given as empty,
            or a provenance report is not there (``input-not-found``).
        pitloom.messages.CodedValueError: A provenance report cannot be
            used, as :func:`generate_model_sbom` says.
        pitloom.messages.CodedOSError: The system refused a write
            (``file-unwritable``): the fragment at *output_path* (as
            given).
        pitloom.messages.CodedFileNotFoundError: With *provenance_scan*,
            no ``provenancekit`` is on ``PATH`` (``provenance-kit-missing``)
            or the command named is not there (``input-not-found``), before
            any model is read.
        pitloom.messages.CodedValueError: With *provenance_scan*, the
            kit's executable is a file not run
            (``provenance-scan-unusable/kit-command``), as early.
        pitloom.messages.CodedRuntimeError: With *provenance_scan*, the
            system would not start it (``provenance-scan-unusable/start``).
    """
    configure_logging()
    refuse_empty_output(output_path)
    require_path_argument(source, "source")
    if project_target is not None:
        require_path_argument(project_target, "project_target")
    refuse_empty_input(source, MODEL_FILE_KIND)
    if max_download_bytes is not None:
        require_download_override(max_download_bytes)  # even if inert
    reports_given = provenance_report_argument(provenance_report)
    source_str = str(source)
    if is_huggingface_source(source_str):
        raise invalid_value(Parameter("source"), "local-model", got=source_str)
    if enrich is False and max_download_bytes is not None:
        # Calling enrich_model() is itself the opt-in: only enrich=False is
        # off, and then no base model card is downloaded.
        warn_no_effect(
            source_str,
            (option_name("max_download_bytes"),),
            "with enrichment off (no base model card is downloaded)",
        )
    # The CLI passes use_lockfile through, so this is the one layer that
    # settles it, before any work (an sdist project target as a project).
    if project_target is None:
        settle_inert(ENRICH_STANDALONE, source_str, {"use_lockfile": use_lockfile})
    elif is_sdist_archive(Path(project_target)):
        settle_inert(SDIST, project_target, {"use_lockfile": use_lockfile})
    scan_given = provenance_scan_argument(provenance_scan)
    cfg = resolve_standalone_config(
        pitloom_config,
        ConfigOverrides(
            pretty=pretty,
            credentials=credentials,
            provenance_report=reports_given,
            provenance_scan=scan_given,
        ),
    )
    accepted = cfg.credential_policy
    # Read before the model: a report that cannot be used, or a kit that is
    # not there, fails fast.
    reports = load_reports(cfg.enrich.provenance_reports)
    runner = kit_runner(cfg.enrich)

    model_path = Path(source)
    # Registry resolved before read_local_model()/run_enrichers() below -- a
    # declared-but-missing/malformed registry should fail fast, never
    # after paying for a model read and enrichment first.
    if project_target is None:
        base_doc_identity = None
        resolved_registry = resolve_registry(
            id_registry,
            cfg.id_registry,
            None,
            refuse_credentials=accepted.refuse,
        )
    else:
        # The project the fragment merges into, resolved as its base SBOM
        # is: its identity and registry come from the config that SBOM
        # used (an explicit config, else the project's own). Registry
        # resolved right after resolve_project_with_lockfile(), before
        # doc_identity_of()'s own file walk.
        project_dir = TypedPath(project_target)  # named as given
        base_metadata, base_config, _ = resolve_project_with_lockfile(
            project_dir, use_lockfile, pitloom_config
        )
        # Accepted, but given for the project's SBOM, not this fragment: a
        # fingerprint of them that matches nothing here is not stale.
        accepted = accepted.inheriting(base_config.credential_policy)
        # An sdist's directory is not its project, as in its base SBOM.
        resolved_registry = resolve_registry(
            id_registry,
            base_config.id_registry,
            registry_base_dir(project_dir),
            refuse_credentials=accepted.refuse,
        )
        base_doc_identity = doc_identity_of(
            project_dir, base_metadata, resolved_registry
        )

    # Not grouped: the fragment lists no file of the model, so it says none.
    model = read_local_model(model_path, group=False)
    # Calling enrich_model() is itself the opt-in, so the config's enrich
    # setting is no gate here; only an explicit enrich=False turns it off.
    enrich_config = dataclasses.replace(cfg.enrich, local=enrich is not False)
    policy = resolve_fetch_policy(
        pitloom_config, max_download_bytes=max_download_bytes, check_url=check_url
    )
    results = run_enrichers(
        model,
        enrich_config,
        model_path.parent,
        reports=reports,
        runner=runner,
        policy=policy,
    )

    # Hashed only to gate the lookup: the fragment has no ai_AIPackage. The
    # argument is from the current directory, the key from the registry's
    # root (with --project-dir, the project's registry).
    entity_spdx_id = model_registry_id(
        resolved_registry,
        model,
        model_path,
        functools.partial(model_file_sha256, model_path),
    )

    exporter = build_enrichment_fragment(
        model,
        results,
        creation_metadata or cfg.creation_metadata,
        entity_spdx_id=entity_spdx_id,
        base_doc_identity=base_doc_identity,
        registry=resolved_registry,
    )

    fragment_json = exporter.to_json(pretty=cfg.pretty, credentials=accepted)

    write_sbom_output(fragment_json, output_path)

    return fragment_json
