# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""AI model SBOM generator (``generate_model_sbom``); the enrichment fragment
generator and the project document id are re-exported from
:mod:`pitloom.assemble._model_enrich`.

See also: :mod:`pitloom.assemble._model_local` for the local-file steps
(read, hash, registry lookup) both generators share.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from pitloom._sbom_io import refuse_empty_output, write_sbom_output
from pitloom.assemble._model_enrich import enrich_model, project_document_id
from pitloom.assemble._model_local import (
    ModelRegistryHits,
    asks_for_scan,
    model_file_digests,
    model_folder,
    model_registry_hits,
    read_local_model,
)
from pitloom.assemble.spdx3.document import build_model
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import (
    ConfigOverrides,
    overrides_without,
    require_download_override,
    resolve_fetch_policy,
    resolve_standalone_config,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.git_state import GitState
from pitloom.core.hub_model_url import asked_of_hub_url
from pitloom.core.inert_options import (
    HF,
    MODEL_FILE,
    settle_configured,
    settle_inert,
)
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.provenance_scan_options import (
    ScanArgument,
    provenance_scan_argument,
)
from pitloom.core.run_route import run_settings_of
from pitloom.enrich import kit_runner, run_model_enrichers
from pitloom.enrich.base import EnrichmentResult
from pitloom.extract._model_licence_files import (
    read_target_licences,
    say_licence_beside,
)
from pitloom.extract.model_target import model_path_of
from pitloom.extract.remote import (
    is_huggingface_source,
    read_huggingface,
    require_hf_model_id,
)
from pitloom.extract.remote.pypi_url import is_pypi_url
from pitloom.id_registry import (
    IdRegistry,
    resolve_registry,
)
from pitloom.logging_config import configure_logging
from pitloom.messages import CodedValueError, url_text
from pitloom.messages.config import require_path_argument
from pitloom.messages.pypi import MODEL_URL_LINES, PYPI_URL_UNUSABLE
from pitloom.messages.targets import (
    MODEL_DIRECTORY_KIND,
    MODEL_FILE_KIND,
    input_not_found,
    is_input_dir,
    refuse_empty_input,
)

__all__ = ["enrich_model", "generate_model_sbom", "project_document_id"]


def _refuse_pypi_url(source: Path | str) -> None:
    """Raise ``pypi-url-unusable`` when *source* is a PyPI URL, which would
    otherwise be read as a missing local path.

    Raises:
        CodedValueError: It is one (raised, not logged: the caller says
            it once, as the Git route does).
    """
    if not isinstance(source, str) or not is_pypi_url(source):
        return
    error = CodedValueError(
        PYPI_URL_UNUSABLE,
        line=MODEL_URL_LINES,
        url=url_text(source.strip()),
    )
    raise error


def _require_licence_folder(folder: str | Path | None) -> None:
    """Refuse *folder*, the ``licence_folder`` a caller gives, unless it is
    ``None`` or a directory that is there.

    Raises:
        pitloom.messages.CodedTypeError: It is no path (``option-invalid``).
        pitloom.messages.CodedFileNotFoundError: Nothing is there, or no
            directory (``input-not-found``).
    """
    if folder is None:
        return
    require_path_argument(folder, "licence_folder")
    if not is_input_dir(folder):
        raise input_not_found(MODEL_DIRECTORY_KIND, folder)


def _set_licence_files(
    model: AiModelMetadata,
    folder: str | Path | None,
    model_path: Path,
    shown: str,
) -> None:
    """Record on *model*, at *model_path* and named *shown*, the licence files
    of its *folder*; and say that one beside the model given is not read, where
    the target is no folder that holds it."""
    if folder is not None:
        model.licence_files = read_target_licences(Path(folder), model_path)
        if not os.path.samefile(folder, model_path):
            return
    say_licence_beside(model_path, shown)


@checked_bools
# pylint: disable-next=too-many-arguments,too-many-locals
def generate_model_sbom(
    source: Path | str,
    *,
    offline: bool | None = None,
    output_path: Path | None = None,
    creation_metadata: CreationMetadata | None = None,
    pretty: bool | None = None,
    describe_relationship: bool | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    enrich: bool | None = None,
    max_source_metadata_bytes: int | None = None,
    pitloom_config: PitloomConfig | None = None,
    shown: str | None = None,
    max_download_bytes: int | None = None,
    check_url: Callable[[str], None] | None = None,
    credentials: CredentialPolicy | None = None,
    provenance_scan: ScanArgument = None,
    git_state: GitState | None = None,
    license_variant: str | None = None,
    licence_folder: str | Path | None = None,
) -> str:
    """Generate an Analyzed SPDX 3 AIBOM for a local model file or HF repository.

    Settings resolve as :func:`~pitloom.assemble.generate_wheel_sbom`
    describes: arguments, then an explicit *pitloom_config*, then the
    built-in defaults. Nothing is read from the current directory or from
    the model file's own directory.

    Some parameters apply to one source kind only, and warn when given for
    the other (see :data:`pitloom.core.inert_options.INERT`):
    *offline* and *max_download_bytes* for a Hugging Face source (a local
    file reaches the network only through *provenance_scan*, and *offline*
    then applies to it too), and *enrich*/*id_registry*/*provenance_scan*
    for a local file; a local folder, its one model file
    (:func:`~pitloom.extract.model_target.model_path_of`).

    A Hugging Face source's metadata files are downloaded as
    :func:`~pitloom.extract.remote.read_huggingface` describes, under the
    policy every remote route resolves
    (:func:`~pitloom.core.config_cascade.resolve_fetch_policy`): with
    *offline* (else *pitloom_config*'s) true nothing is fetched
    (``huggingface.offline``, ``offline-unusable``); each file is capped at
    *max_download_bytes* (else *pitloom_config*'s ``max-download-bytes``,
    else 512 MiB); *check_url* is called with each file's URL and each
    redirect target before it is requested (a local file does not use it).

    *shown* is how messages name a local model file (default: as given): a
    caller that copied it to a temporary directory names it as its user
    knows it (its path in a Git repository). The SBOM names the file by its
    own name alone either way.

    *git_state* is what the Git address of the file resolved to (set by
    :func:`~pitloom.assemble.generate_git_sbom`): the commit read on the
    model, and what the run record keeps of the address. A Hugging Face URL
    that names a revision is kept in the run record too, as its files are
    read at the default branch.

    *license_variant* (``"only"``, ``"or-later"``, ``"none"``) is the variant
    of the licence concluded where none is stated, as for
    :func:`~pitloom.assemble.generate_project_sbom`.

    *licence_folder* is the folder whose licence files are the local model's
    own: by default *source* when it is a folder, else none (a ``LICENSE``
    beside a file named may be of something else). A caller that resolved a
    folder to its one model file gives the folder. It is checked, and has no
    effect for a Hugging Face source.

    *credentials* (:class:`~pitloom.core.credential_policy.CredentialPolicy`)
    adds to the credentials *pitloom_config* accepts.

    *provenance_scan* (``True``, or a
    :class:`~pitloom.core.provenance_scan_options.ProvenanceScanOptions`)
    runs Cisco's Model Provenance Kit on a local model's folder
    (:mod:`pitloom.enrich.provenance_kit._runner`: ``provenancekit scan``,
    and ``compare`` against a declared base model's Hub id unless
    *offline*), whether or not *enrich* is set. The kit must be there: the
    call fails before the model is read when it is not. It has no effect
    for a Hugging Face source.

    Raises:
        pitloom.messages.CodedFileNotFoundError: With *provenance_scan*,
            no ``provenancekit`` is on ``PATH`` (``provenance-kit-missing``)
            or the command named is not there (``input-not-found``), before
            any model is read.
        pitloom.messages.CodedValueError: With *provenance_scan*, the
            kit's executable is a file not run
            (``provenance-scan-unusable/kit-command``), as early.
        pitloom.messages.CodedRuntimeError: With *provenance_scan*, the
            system would not start it (``provenance-scan-unusable/start``).
        pitloom.messages.CodedTypeError: An argument is of the wrong type
            (a path that is no ``str`` or ``os.PathLike``, a ``bool``
            that is not one): ``option-invalid``, before anything is read.
        CodedValueError: ``pypi-url-unusable``: *source* is a PyPI URL (a
            release is not a model), refused as ``loom model`` refuses it,
            before anything is read or fetched.
        pitloom.messages.CodedFileNotFoundError: *source* is given as empty
            (``input-not-found``), or *licence_folder* is no directory.
        pitloom.messages.CodedOSError: The system refused a write
            (``file-unwritable``): the ``-o`` copy at *output_path* (as
            given).
    """
    configure_logging()
    refuse_empty_output(output_path)
    require_path_argument(source, "source")
    _refuse_pypi_url(source)
    refuse_empty_input(source, MODEL_FILE_KIND)
    _require_licence_folder(licence_folder)
    if max_download_bytes is not None:
        require_download_override(max_download_bytes)  # even if inert
    source_str = str(source)
    is_hf = is_huggingface_source(source_str)
    if is_hf:
        source_str = source_str.strip()
        require_hf_model_id(source_str)  # refused before any option settles
    scan_given = provenance_scan_argument(provenance_scan)
    kind = HF if is_hf else MODEL_FILE
    inert = settle_inert(
        kind,
        source_str,
        {
            # With a scan, a local model's run may use the network too.
            "offline": (
                None
                if not is_hf and asks_for_scan(scan_given, pitloom_config)
                else offline
            ),
            "enrich": enrich,
            "id_registry": id_registry,
            "license_variant": license_variant,
            "max_download_bytes": max_download_bytes,
            "provenance_scan": scan_given,
        },
    )
    if pitloom_config is not None:
        settle_configured(kind, source_str, pitloom_config)
    overrides = ConfigOverrides(
        provenance=provenance,
        enrich=enrich,
        offline=offline,
        pretty=pretty,
        describe_relationship=describe_relationship,
        max_source_metadata_bytes=max_source_metadata_bytes,
        max_download_bytes=max_download_bytes,
        credentials=credentials,
        provenance_scan=scan_given,
        license_variant=license_variant,
    )
    # offline is kept: nothing used the network, as the run record then says.
    dropped = [name for name in inert if name != "offline"]
    cfg = resolve_standalone_config(
        pitloom_config, overrides_without(overrides, dropped)
    )
    # Made before the model is read: a kit that is not there fails fast. It
    # is never run on a Hub model, also when a caller's own config asks.
    runner = None if is_hf else kit_runner(cfg.enrich)
    enrichment_results: list[EnrichmentResult] = []
    asked: dict[str, str] | None = None

    resolved_registry: IdRegistry | None = None
    if is_hf:
        policy = resolve_fetch_policy(
            pitloom_config,
            offline=offline,
            max_download_bytes=max_download_bytes,
            check_url=check_url,
        )
        model = read_huggingface(source_str, policy=policy)
        asked = asked_of_hub_url(source_str, model.version)
        held, digest = ModelRegistryHits(), None
    else:
        model_path = model_path_of(Path(source), subject=source_str)
        # Resolved before read_local_model()/run_enrichers() below -- a
        # declared-but-missing/malformed registry should fail fast, never
        # after paying for a model read and enrichment first.
        resolved_registry = resolve_registry(
            id_registry,
            cfg.id_registry,
            None,
            refuse_credentials=cfg.credential_policy.refuse,
        )
        model = read_local_model(model_path, shown)
        if licence_folder is None and os.path.isdir(source):
            licence_folder = Path(source)
        _set_licence_files(model, licence_folder, model_path, shown or source_str)
        digest = model_file_digests(model_path)
        held = model_registry_hits(
            resolved_registry,
            model,
            model_path,
            lambda: None if digest is None else digest.sha256,
        )
        enrichment_results = run_model_enrichers(
            model, cfg.enrich, model_folder(model_path), runner
        )

    exporter = build_model(
        model,
        creation_metadata or cfg.used_creation_metadata(),
        entity_spdx_id=held.package,
        member_spdx_ids=held.members,
        registry=resolved_registry,
        provenance=cfg.provenance,
        enrichment_results=enrichment_results,
        digest=digest,
        run_settings=run_settings_of(
            cfg,
            kind,
            has_registry=resolved_registry is not None,
            build_options=None,
        ),
        git_state=git_state,
        asked=asked,
        licence_settings=cfg.licence_settings,
    )

    sbom_json = exporter.to_json(
        pretty=cfg.pretty,
        describe_relationship=bool(cfg.describe_relationship),
        credentials=cfg.credential_policy,
    )

    write_sbom_output(sbom_json, output_path)

    return sbom_json
