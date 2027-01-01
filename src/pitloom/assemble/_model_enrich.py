# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The AI model enrichment fragment generator (``enrich_model``) and the
identity of the project document a fragment merges into.

See also: :mod:`pitloom.assemble._model_generator` (the SBOM generator,
which re-exports the public names here) and
:mod:`pitloom.assemble._model_local` (the local-file steps both share).
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import logging
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from pitloom._sbom_io import refuse_empty_output, write_sbom_output
from pitloom.assemble._model_in_project import model_id_in_project
from pitloom.assemble._model_local import (
    asks_for_scan,
    model_file_sha256,
    model_folder,
    model_registry_id,
    model_registry_id_by_content,
    read_local_model,
    say_alias_hit,
)
from pitloom.assemble.spdx3._project_model_ids import unlisted_model_id
from pitloom.assemble.spdx3.document import build_enrichment_fragment
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import (
    ConfigOverrides,
    resolve_standalone_config,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.discovery_limit import one_run
from pitloom.core.document import DocumentModel, document_uuid, project_document_fields
from pitloom.core.given_path import TypedPath
from pitloom.core.inert_options import (
    ENRICH_STANDALONE,
    SDIST,
    settle_configured,
    settle_inert,
)
from pitloom.core.invocation import run_within
from pitloom.core.models import generate_spdx_id, get_wheel_files
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.option_names import option_name
from pitloom.core.project import FilesOrigin, ProjectMetadata, is_sdist_archive
from pitloom.core.provenance_scan_options import (
    ScanArgument,
    provenance_scan_argument,
)
from pitloom.core.unseen_payload import UnseenPayload
from pitloom.enrich import kit_runner, run_model_enrichers
from pitloom.extract.project import resolve_project_with_lockfile
from pitloom.extract.remote import (
    refuse_hub_enrich_source,
)
from pitloom.id_registry import (
    IdRegistry,
    registry_base_dir,
    registry_file_path,
    resolve_registry,
)
from pitloom.logging_config import configure_logging
from pitloom.messages.config import require_path_argument
from pitloom.messages.targets import MODEL_FILE_KIND, refuse_empty_input

__all__ = ["enrich_model", "project_document_id"]


@contextlib.contextmanager
def project_document(
    project_dir: Path,
    project_metadata: ProjectMetadata,
    registry: IdRegistry | None = None,
) -> Iterator[tuple[DocumentModel, str]]:
    """The document of *project_metadata* (no model read) and its
    ``doc_uuid``, resolved from *project_dir* as its SBOM's are; its files are
    there to be read within the block
    (:func:`~pitloom.core.document.project_document_fields`,
    :func:`~pitloom.core.document.document_uuid`).

    For a project directory, ``doc_uuid`` includes the Merkle root of
    :func:`~pitloom.core.models.get_wheel_files`'s resolved file set, so it
    changes whenever that set changes for this project -- including when a
    backend's file-discovery accuracy improves without any file on disk
    actually changing. An sdist target has no file walk, so no Merkle root;
    one that states no name is seeded by its file name. Callers merging an
    enrichment fragment against a previously-generated SBOM should
    regenerate that base SBOM first after a Pitloom upgrade that changes
    file discovery for this project's backend, or the fragment's element
    references may not match the base document's spdxIds.

    The file walk leaves out *registry*'s own file, as in the project's
    SBOM, so both compute the same Merkle root.
    """
    # Neither caller, enrich_model() nor project_document_id(), has an option
    # to allow a build; the cleanup still removes a PDM
    # discovery's build directory, once the block ends.
    merkle_root: str | None = None
    with contextlib.ExitStack() as cleanups:
        if not project_dir.is_file():  # an sdist has no file walk, as in its SBOM
            unseen = UnseenPayload()
            merkle_root, project_files, cleanup = get_wheel_files(
                project_dir,
                build_options=None,
                exclude_path=registry_file_path(registry),
                unseen=unseen,
            )
            cleanups.callback(cleanup)
            project_metadata.files = project_files
            project_metadata.unseen_payload = unseen
        doc = DocumentModel(
            files_origin=FilesOrigin(project_dir=project_dir),
            **project_document_fields(project_metadata, project_dir),
        )
        yield doc, document_uuid(doc, merkle_root)


@run_within(one_run)
def project_document_id(project_dir: Path) -> str:
    """The ``SpdxDocument`` id a ``loom project`` build of *project_dir*
    gives (without ``--allow-build``), resolved as
    :func:`project_document` resolves it; ``loom fragment list`` compares
    fragments with it."""
    configure_logging()
    metadata, config, _path = resolve_project_with_lockfile(project_dir, None)
    registry = resolve_registry(
        None,
        config.id_registry,
        registry_base_dir(project_dir),
        refuse_credentials=config.credential_policy.refuse,
    )
    with project_document(project_dir, metadata, registry) as (doc, doc_uuid):
        return generate_spdx_id(
            "SpdxDocument", doc_name=doc.project.name, doc_uuid=doc_uuid
        )


def _note_enrich_off(subject: str, config: PitloomConfig, enrich: bool | None) -> None:
    """One ``INFO:`` for ``enrich = false`` in *config*: enriching is what
    the caller asked for, so the key does not turn it off. None when the
    argument *enrich* is given: it decides."""
    if enrich is None and "enrich" in config.table_keys and not config.enrich_local:
        warn_no_effect(
            subject,
            (option_name("enrich", configured=True),),
            "for an enrichment fragment (enriching is what was asked for)",
            level=logging.INFO,
        )


def _settle_options(
    source: str,
    project_target: Path | str | None,
    given: Mapping[str, bool | None],
    config: PitloomConfig | None,
    settled_options: Iterable[str],
) -> None:
    """Say what of *given* (``offline``, ``use_lockfile``, ``enrich``) and of the
    explicit *config* an enrichment fragment for *source* cannot act on. An
    sdist *project_target* settles ``use_lockfile`` as a project; the project's
    own config is not read yet."""
    settle_inert(ENRICH_STANDALONE, source, {"offline": given["offline"]})
    lockfile = {"use_lockfile": given["use_lockfile"]}
    if project_target is None:
        settle_inert(ENRICH_STANDALONE, source, lockfile)
    elif is_sdist_archive(Path(project_target)):
        settle_inert(SDIST, project_target, lockfile)
    if config is not None:
        settle_configured(ENRICH_STANDALONE, source, config, settled_options)
        _note_enrich_off(source, config, given["enrich"])


@run_within(one_run)
@checked_bools
# pylint: disable-next=too-many-arguments,too-many-locals
def enrich_model(
    source: Path | str,
    *,
    offline: bool | None = None,
    output_path: Path | None = None,
    creation_metadata: CreationMetadata | None = None,
    pretty: bool | None = None,
    enrich: bool | None = None,
    project_target: Path | str | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    use_lockfile: bool | None = None,
    pitloom_config: PitloomConfig | None = None,
    credentials: CredentialPolicy | None = None,
    provenance_scan: ScanArgument = None,
    settled_options: Iterable[str] = (),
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

    *provenance_scan* (as :func:`generate_model_sbom` takes it) runs the
    Model Provenance Kit on the model's folder, also with ``enrich=False``;
    the kit must be there (the call fails before the model is read when it
    is not). *offline* (else *pitloom_config*'s ``offline``) keeps the
    kit's runs off the network, as for :func:`generate_model_sbom`;
    without *provenance_scan* nothing here uses the network.

    A ``[tool.pitloom]`` key set to ``true`` that a fragment cannot act on
    (``describe-relationship``, ``update-id-registry``) gets one ``INFO:``,
    from *pitloom_config* or, without one, the project's own table; not one
    named in *settled_options* (parameter names), whose option the caller
    was given and has warned about. ``enrich = false`` in *pitloom_config*
    gets one too, unless *enrich* is given: the call is itself the opt-in.

    Raises:
        pitloom.messages.CodedTypeError: An argument is of the wrong type
            (a path that is no ``str`` or ``os.PathLike``, a ``bool``
            that is not one): ``option-invalid``, before anything is read.
        pitloom.messages.CodedFileNotFoundError: *source* is given as empty
            (``input-not-found``).
        pitloom.messages.CodedValueError: *source* is a Hub target
            (``target-wrong-format``; ``hf-url-invalid`` naming no model).
        pitloom.messages.CodedOSError: The system refused a write
            (``file-unwritable``): the fragment at *output_path* (as
            given).
    """
    configure_logging()
    refuse_empty_output(output_path)
    require_path_argument(source, "source")
    if project_target is not None:
        require_path_argument(project_target, "project_target")
    refuse_empty_input(source, MODEL_FILE_KIND)
    source_str = str(source)
    refuse_hub_enrich_source(source_str)
    # The CLI passes use_lockfile through, so this is the one layer that
    # settles it, before any work (an sdist project target as a project).
    scan_given = provenance_scan_argument(provenance_scan)
    _settle_options(
        source_str,
        project_target,
        {
            # Without a scan nothing here uses the network, as for a local model.
            "offline": None if asks_for_scan(scan_given, pitloom_config) else offline,
            "use_lockfile": use_lockfile,
            "enrich": enrich,
        },
        pitloom_config,
        settled_options,
    )
    cfg = resolve_standalone_config(
        pitloom_config,
        ConfigOverrides(
            offline=offline,
            pretty=pretty,
            credentials=credentials,
            provenance_scan=scan_given,
        ),
    )
    accepted = cfg.credential_policy
    # Made before the model is read: a kit that is not there fails fast.
    runner = kit_runner(cfg.enrich)

    model_path = Path(source)
    # Registry resolved before read_local_model()/run_enrichers() below -- a
    # declared-but-missing/malformed registry should fail fast, never
    # after paying for a model read and enrichment first.
    base: tuple[Path, ProjectMetadata] | None = None
    if project_target is None:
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
        # project_document()'s own file walk.
        project_dir = TypedPath(project_target)  # named as given
        base_metadata, base_config, _ = resolve_project_with_lockfile(
            project_dir, use_lockfile, pitloom_config
        )
        if pitloom_config is None:
            settle_configured(
                ENRICH_STANDALONE, project_dir, base_config, settled_options
            )
        base = project_dir, base_metadata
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

    # Named as typed. Not grouped: the fragment lists no file of the model,
    # so it says none.
    model = read_local_model(model_path, source_str, group=False)
    # The fragment has no ai_AIPackage to hold the hash: it gates the lookup,
    # and is part of the ids of a model's own SBOM. A project's ids have none,
    # so there it is read for a lookup only. The argument is from the current
    # directory, the key from the registry's root (with --project-dir, the
    # project's registry).
    read_sha256 = functools.cache(functools.partial(model_file_sha256, model_path))
    base_doc_identity = None
    if base is None:
        entity_spdx_id = model_registry_id(
            resolved_registry, model, model_path, read_sha256
        )
    else:
        entity_spdx_id = None
        with project_document(*base, resolved_registry) as (doc, doc_uuid):
            base_doc_identity = doc.project.name, doc_uuid
            # An sdist's SBOM reads no model.
            if not base[0].is_file():
                entity_spdx_id = model_id_in_project(
                    doc,
                    doc_uuid,
                    base[0],
                    resolved_registry,
                    (model_path, model, read_sha256),
                )
        # The project's to say first: a registry can hold one id for two.
        if entity_spdx_id is None:
            entity_spdx_id = model_registry_id_by_content(
                resolved_registry, model, model_path, read_sha256
            ) or unlisted_model_id(model.resolve_name()[0], *base_doc_identity)
        elif resolved_registry is not None:
            say_alias_hit(
                resolved_registry, model, model_path, read_sha256, entity_spdx_id
            )

    # Calling enrich_model() is itself the opt-in, so the config's enrich
    # setting is no gate here; only an explicit enrich=False turns it off.
    enrich_config = dataclasses.replace(cfg.enrich, local=enrich is not False)
    results = run_model_enrichers(
        model, enrich_config, model_folder(model_path), runner
    )

    exporter = build_enrichment_fragment(
        model,
        results,
        creation_metadata or cfg.used_creation_metadata(),
        entity_spdx_id=entity_spdx_id,
        base_doc_identity=base_doc_identity,
        registry=resolved_registry,
        model_sha256=read_sha256() if base_doc_identity is None else None,
    )

    fragment_json = exporter.to_json(pretty=cfg.pretty, credentials=accepted)

    write_sbom_output(fragment_json, output_path)

    return fragment_json
