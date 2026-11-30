# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""AI model SBOM generator (``generate_model_sbom``); the enrichment fragment
generator and the document identity live in
:mod:`pitloom.assemble._model_enrich`, re-exported here.

See also: :mod:`pitloom.assemble._model_local` (the local-file steps both
share).
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from pathlib import Path

from pitloom._sbom_io import refuse_empty_output, write_sbom_output
from pitloom.assemble._model_enrich import enrich_model, project_document_id
from pitloom.assemble._model_local import (
    model_file_digests,
    model_folder,
    model_registry_id,
    read_local_model,
)
from pitloom.assemble.spdx3.document import build_model
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import (
    ConfigOverrides,
    enrichment_requested,
    require_download_override,
    resolve_fetch_policy,
    resolve_standalone_config,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.enrich_config import ReportArgument, provenance_report_argument
from pitloom.core.inert_options import (
    HF,
    MODEL_FILE,
    settle_inert,
)
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.provenance_scan_options import (
    ScanArgument,
    provenance_scan_argument,
)
from pitloom.enrich import kit_runner, run_enrichers, without_scan
from pitloom.enrich.base import EnrichmentResult
from pitloom.enrich.provenance_kit import load_reports
from pitloom.extract.model_target import model_path_of
from pitloom.extract.remote import is_huggingface_source, read_huggingface
from pitloom.extract.remote.pypi_url import is_pypi_url
from pitloom.id_registry import (
    IdRegistry,
    resolve_registry,
)
from pitloom.logging_config import configure_logging
from pitloom.messages import CodedValueError, url_text
from pitloom.messages.config import (
    require_path_argument,
)
from pitloom.messages.pypi import (
    MODEL_URL_LINES,
    PYPI_URL_UNUSABLE,
)
from pitloom.messages.targets import MODEL_FILE_KIND, refuse_empty_input

__all__ = ["enrich_model", "generate_model_sbom", "project_document_id"]

log = logging.getLogger(__name__)


def _unused_fetch_options(
    offline: bool | None,
    max_download_bytes: int | None,
    enriching: bool,
    scanned: bool,
) -> dict[str, object]:
    """The fetch options of a model run for
    :func:`~pitloom.core.inert_options.settle_inert`, each ``None`` (not
    settled: it acts) where it acts on a local model file: both with
    enrichment on (the base model cards are downloaded under them),
    *offline* with a provenance scan too (the kit is passed no Hub id). A
    Hugging Face model's row lists neither."""
    return {
        "offline": None if enriching or scanned else offline,
        "max_download_bytes": None if enriching else max_download_bytes,
    }


# pylint: disable=too-many-arguments,too-many-locals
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


@checked_bools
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
    provenance_report: ReportArgument = None,
    provenance_scan: ScanArgument = None,
) -> str:
    """Generate an Analyzed SPDX 3 AIBOM for a local model file or HF repository.

    Settings resolve as :func:`~pitloom.assemble.generate_wheel_sbom`
    describes: arguments, then an explicit *pitloom_config*, then the
    built-in defaults. Nothing is read from the current directory or from
    the model file's own directory.

    Some parameters apply to one source kind only, and warn when given for
    the other (see :data:`pitloom.core.inert_options.INERT`): *id_registry*
    for a local file; *offline* and *max_download_bytes* for a Hugging Face
    source, and for a local file only with enrichment on (*enrich*, else
    *pitloom_config*'s), which looks its declared base models up on the Hub
    -- *offline* also with *provenance_scan*. A local folder is its one
    model file (:func:`~pitloom.extract.model_target.model_path_of`).

    A Hugging Face source's metadata files are downloaded as
    :func:`~pitloom.extract.remote.read_huggingface` describes, under the
    policy every remote route resolves
    (:func:`~pitloom.core.config_cascade.resolve_fetch_policy`): with
    *offline* (else *pitloom_config*'s) true nothing is fetched
    (``huggingface.offline``, ``offline-unusable``); each file is capped at
    *max_download_bytes* (else *pitloom_config*'s ``max-download-bytes``,
    else 512 MiB); *check_url* is called with each file's URL and each
    redirect target before it is requested. The same policy applies to the
    base model cards a local file's enrichment downloads; without
    enrichment a local file does not use it.

    *shown* is how messages name a local model file (default: as given): a
    caller that copied it to a temporary directory names it as its user
    knows it (its path in a Git repository). The SBOM names the file by its
    own name alone either way.

    *credentials* (:class:`~pitloom.core.credential_policy.CredentialPolicy`)
    adds to the credentials *pitloom_config* accepts.

    *provenance_report* names Model Provenance Kit reports (a path, or a
    list of them; else *pitloom_config*'s ``provenance-report``; a relative
    one against the current directory), each read before the model, whether
    or not *enrich* is set, and applied to the model when its subject is the
    model's folder or Hub id (:mod:`pitloom.enrich.provenance_kit`).

    *provenance_scan* (``True``, or a
    :class:`~pitloom.core.provenance_scan_options.ProvenanceScanOptions`)
    runs Cisco's Model Provenance Kit on a local model's folder
    (:mod:`pitloom.enrich.provenance_kit._runner`: ``provenancekit scan``,
    and ``compare`` against each declared base model's Hub id unless
    *offline*), whether or not *enrich* is set; it has no effect for a
    Hugging Face source. With it, *offline* applies to a local model too.

    Raises:
        pitloom.messages.CodedTypeError: An argument is of the wrong type
            (a path that is no ``str`` or ``os.PathLike``, a ``bool``
            that is not one): ``option-invalid``, before anything is read.
        CodedValueError: ``pypi-url-unusable``: *source* is a PyPI URL (a
            release is not a model), refused as ``loom model`` refuses it,
            before anything is read or fetched.
        pitloom.messages.CodedFileNotFoundError: A provenance report is not
            there (``input-not-found``).
        pitloom.messages.CodedValueError: A provenance report cannot be read,
            or is no kit report (``file-unreadable``, ``json-malformed``,
            ``provenance-report-malformed``).
        pitloom.messages.CodedFileNotFoundError: *source* is given as empty
            (``input-not-found``).
        pitloom.messages.CodedOSError: The system refused a write
            (``file-unwritable``): the ``-o`` copy at *output_path* (as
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
    _refuse_pypi_url(source)
    refuse_empty_input(source, MODEL_FILE_KIND)
    if max_download_bytes is not None:
        require_download_override(max_download_bytes)  # even if inert
    reports_given = provenance_report_argument(provenance_report)
    scan_given = provenance_scan_argument(provenance_scan)
    source_str = str(source)
    is_hf = is_huggingface_source(source_str)
    if is_hf:
        source_str = source_str.strip()
    # A local model's enrichment looks its base models up on the Hub, and its
    # scan runs a program that may use the network: then the fetch options
    # act on it too.
    enriching = enrichment_requested(enrich, pitloom_config)
    settle_inert(
        HF if is_hf else MODEL_FILE,
        source_str,
        {
            **_unused_fetch_options(
                offline, max_download_bytes, enriching, scan_given is not None
            ),
            "enrich": enrich,
            "id_registry": id_registry,
            "provenance_scan": scan_given,
        },
    )
    if is_hf:
        scan_given = None
    cfg = resolve_standalone_config(
        pitloom_config,
        ConfigOverrides(
            provenance=provenance,
            enrich=enrich,
            offline=offline,
            pretty=pretty,
            describe_relationship=describe_relationship,
            max_source_metadata_bytes=max_source_metadata_bytes,
            credentials=credentials,
            provenance_report=reports_given,
            provenance_scan=scan_given,
        ),
    )
    enrichment_results: list[EnrichmentResult] = []
    # Read before the model: a report that cannot be used, or a kit that is
    # not there, fails fast. The kit is never run on a Hub model.
    reports = load_reports(cfg.enrich.provenance_reports)
    runner = None if is_hf else kit_runner(cfg.enrich)

    resolved_registry: IdRegistry | None = None
    # What every download of this run may do: the Hub model's files, else a
    # local model's base model cards (with enrichment on).
    fetch_policy = functools.partial(
        resolve_fetch_policy,
        pitloom_config,
        offline=offline,
        max_download_bytes=max_download_bytes,
        check_url=check_url,
    )
    if is_hf:
        policy = fetch_policy()
        model = read_huggingface(source_str, policy=policy)
        entity_spdx_id = digest = None
        if cfg.enrich.provenance_reports or cfg.enrich.local:
            # No card enrichment (the Hub's card is read natively: no folder
            # holds one); the kit's reports, and the datasets of each base
            # model's own card when enrichment is on. No runner: the kit is
            # never run on a Hub model, also when a library caller's own
            # config asks for it.
            enrichment_results = run_enrichers(
                model, without_scan(cfg.enrich), None, reports=reports, policy=policy
            )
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
        digest = model_file_digests(model_path)
        entity_spdx_id = model_registry_id(
            resolved_registry,
            model,
            model_path,
            lambda: None if digest is None else digest.sha256,
        )
        enrichment_results = run_enrichers(
            model,
            cfg.enrich,
            model_folder(model_path),
            reports=reports,
            runner=runner,
            policy=fetch_policy() if enriching else None,
        )

    exporter = build_model(
        model,
        creation_metadata or cfg.creation_metadata,
        entity_spdx_id=entity_spdx_id,
        registry=resolved_registry,
        provenance=cfg.provenance,
        enrichment_results=enrichment_results,
        digest=digest,
    )

    sbom_json = exporter.to_json(
        pretty=cfg.pretty,
        describe_relationship=bool(cfg.describe_relationship),
        credentials=cfg.credential_policy,
    )

    write_sbom_output(sbom_json, output_path)

    return sbom_json
