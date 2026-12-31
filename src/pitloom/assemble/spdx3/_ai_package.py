# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""AI model package building and external references for SPDX 3.

See also: :mod:`pitloom.assemble.spdx3.ai` for model assembly into SBOM
documents, :mod:`pitloom.assemble.spdx3._ai_base_model` for base-model lineage.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_package_comment import package_comment
from pitloom.assemble.spdx3._display_text import (
    StatementEscapes,
    escaped_properties,
)
from pitloom.assemble.spdx3._license_package_claims import with_licence_claims
from pitloom.assemble.spdx3._provenance_artifact_metadata import (
    build_source_metadata_annotation,
)
from pitloom.assemble.spdx3.creation_info import to_spdx3_datetime
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.base_model_display import BaseIdentity
from pitloom.core.canonical_json import canonical_json
from pitloom.core.creation import iso_datetime_or_none
from pitloom.core.file_hash import HexDigests
from pitloom.core.invalid_claim import given_claims
from pitloom.core.model_format_entry import (
    format_entries,
    format_restated,
    is_readers_format_claim,
)
from pitloom.core.model_keys import INPUT_KEY, MODEL_FORMAT_KEY, OUTPUT_KEY
from pitloom.core.model_name_cap import (
    MODEL_NAME_CAP,
    cap_model_name,
)
from pitloom.core.model_parameters import (
    PARAMETER_COUNT_KEY,
    ParameterCountRejected,
    stated_parameter_count,
)
from pitloom.core.models import generate_spdx_id
from pitloom.core.path_below import nfc
from pitloom.core.purl import build_generic_purl, build_huggingface_purl
from pitloom.core.source_metadata import (
    SourceMetadata,
    model_cap,
    source_metadata,
    value_text,
)
from pitloom.core.untrusted_text import canonical_json_of_read
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    file_hashes,
    require_spdx_id,
)
from pitloom.extract._license_root import RootLicences
from pitloom.extract.ai_model.parameter_count import warn_parameter_count
from pitloom.messages import emit
from pitloom.messages.files import warn_over_cap
from pitloom.messages.model_fields import HYPERPARAMETER_CONFLICT, MODEL_FIELD_INVALID
from pitloom.messages.text import warn_text_unsafe

log = logging.getLogger(__name__)

# Valid SPDX 3 ai_safetyRiskAssessmentType enum values (lowercase).
_SAFETY_RISK_VALUES = {"high", "medium", "low", "serious"}


def _should_preserve_metadata(
    ai_model: AiModelMetadata,
    file_spdx_ids: dict[str, str],
    setting: str,
) -> bool:
    """Decide whether to embed *ai_model*'s verbatim original metadata (P1)."""
    if setting == "always":
        return True
    if setting == "never":
        return False
    rel = ai_model.format_info.file_path_relative
    shipped = bool(rel) and rel in file_spdx_ids
    return not shipped


def _source_metadata_blob(ai_model: AiModelMetadata) -> tuple[str, SourceMetadata]:
    """Return ``(format_tag, source metadata)`` for P1 preservation.

    A model file's metadata is its reader's ``raw_metadata`` and
    ``raw_metadata_types``. Only a model of no file format (a Hugging Face
    model) falls back to ``properties`` and the ``extra_data``/
    ``extra_lists`` slots, through the same
    :func:`~pitloom.core.source_metadata.source_metadata` as a reader: scalars
    as text, typed in ``value_type``.
    """
    fmt = str(ai_model.format_info.model_format)
    if ai_model.raw_metadata or fmt != str(AiModelFormat.UNKNOWN):
        return fmt, SourceMetadata(
            raw_metadata=dict(ai_model.raw_metadata),
            raw_metadata_types=dict(ai_model.raw_metadata_types),
        )
    blob: dict[str, Any] = {}
    blob.update(ai_model.properties)
    blob.update(ai_model.extra_data)
    blob.update(ai_model.extra_lists)
    if ai_model.extra_data or ai_model.extra_lists:
        fmt = "huggingface"
    return fmt, source_metadata(blob)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _emit_source_metadata(
    ai_model: AiModelMetadata,
    ai_pkg: spdx3.ai_AIPackage,
    file_spdx_ids: dict[str, str],
    preserve_source_metadata: str,
    max_source_metadata_bytes: int,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
) -> None:
    """Emit a verbatim artifact-metadata preservation Annotation for *ai_model*."""
    if not _should_preserve_metadata(ai_model, file_spdx_ids, preserve_source_metadata):
        return
    source_format, source = _source_metadata_blob(ai_model)
    annotation = build_source_metadata_annotation(
        subject_spdx_id=require_spdx_id(ai_pkg),
        source_format=source_format,
        metadata=source["raw_metadata"],
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        max_metadata_bytes=max_source_metadata_bytes,
        value_types=source["raw_metadata_types"],
        left_out=ai_model.raw_metadata_dropped + ai_model.raw_metadata_unread,
        where=_model_where(ai_model)[1],
    )
    if annotation is not None:
        exporter.add_annotation(annotation)


def _add_external_identifiers_and_refs(
    ai_pkg: spdx3.ai_AIPackage,
    ai_model: AiModelMetadata,
) -> None:
    """Add ExternalIdentifier and ExternalRef elements to an ai_AIPackage."""
    doi = ai_model.doi or ai_model.extra_data.get("hf.doi")
    if doi:
        ai_pkg.externalIdentifier.append(
            spdx3.ExternalIdentifier(
                externalIdentifierType=spdx3.ExternalIdentifierType.other,
                identifier=str(doi),
                comment="DOI",
            )
        )

    arxiv_ids = ai_model.arxiv_ids or ai_model.extra_lists.get("hf.arxiv") or []
    for arxiv_id in arxiv_ids:
        arxiv_str = str(arxiv_id)
        loc = (
            arxiv_str
            if arxiv_str.startswith(("http://", "https://"))
            else f"https://arxiv.org/abs/{arxiv_str}"
        )
        ai_pkg.externalRef.append(
            spdx3.ExternalRef(
                externalRefType=spdx3.ExternalRefType.documentation,
                locator=[loc],
                comment=f"arXiv:{arxiv_str}",
            )
        )

    url = ai_model.url or ai_model.extra_data.get("hf.url")
    if url:
        ai_pkg.externalRef.append(
            spdx3.ExternalRef(
                externalRefType=spdx3.ExternalRefType.altWebPage,
                locator=[str(url)],
                comment="Model page URL",
            )
        )


@dataclass(frozen=True)
class _LineageContext:
    creation_info: spdx3.CreationInfo
    doc_name: str
    doc_uuid: str
    exporter: Spdx3JsonExporter
    #: The identity of the base model each stub this document drew stands
    #: for, by its spdxId: a stub is found by it, not by its name (two
    #: models may share a name; a stub may have no locator).
    base_identities: dict[str, BaseIdentity] = field(default_factory=dict)
    #: The stubs this document drew named by a statement that names no Hub
    #: model id (a GGUF display name): a later one that does renames it.
    unnamed_stubs: set[str] = field(default_factory=set)
    #: Whether the document is an enrichment fragment, whose lineage has ids
    #: made of what it states (:mod:`pitloom.assemble.spdx3._ai_lineage_ids`).
    fragment: bool = False


def _model_where(ai_model: AiModelMetadata) -> tuple[str, str]:
    """The ``FORMAT=``/``FILE=`` values naming *ai_model* in a warning, as
    read: the ``file`` field masks, then escapes."""
    return (
        _source_metadata_blob(ai_model)[0],  # "huggingface" for a Hub model
        ai_model.shown_source,
    )


def cap_related_name(name: str, label: str, ai_model: AiModelMetadata) -> str:
    """*name*, of an element *ai_model* brings in (its *label*, e.g.
    ``"dataset name"``), cut as a model's own name is
    (:func:`~pitloom.core.model_name_cap.cap_model_name`), and said so."""
    capped = cap_model_name(name)
    if capped != name:
        warn_related_name_cut(label, ai_model)
    return capped


def warn_related_name_cut(label: str, ai_model: AiModelMetadata) -> None:
    """Say that a *label* (e.g. ``"model originator name"``) of *ai_model*
    was cut to the name cap."""
    warn_related_over_cap(f"{label} cut", ai_model)


def warn_related_over_cap(outcome: str, ai_model: AiModelMetadata) -> None:
    """Say that a text *ai_model* brings in is over the name cap, and what
    came of it (*outcome*)."""
    fmt, where = _model_where(ai_model)
    warn_over_cap(log, model_cap(MODEL_NAME_CAP, fmt), where, outcome)


def _checked_parameter_count(ai_model: AiModelMetadata) -> int | None:
    """*ai_model*'s parameter count, checked as a stated one: a value that is
    not a count (a hand-built one) gives none, with one ``WARNING:``."""
    try:
        return stated_parameter_count(ai_model.parameter_count)
    except ParameterCountRejected as exc:
        fmt, where = _model_where(ai_model)
        warn_parameter_count(log, exc, where, fmt)
        return None


def _hyperparameter_text(value: Any) -> str:
    """*value* as an ``ai_hyperparameter`` value: a list, a mapping or a
    NumPy array as its canonical JSON text, as in ``properties``, so a number
    inside it is spelt as one alone; anything else its :func:`value_text`."""
    if type(value).__module__ == "numpy" and getattr(value, "ndim", 0) > 0:
        value = value.tolist()
    if isinstance(value, (list, tuple, Mapping, set, frozenset)):
        return canonical_json_of_read(value)
    return value_text(value)


def _populate_ai_pkg_hyperparameters(
    ai_pkg: spdx3.ai_AIPackage, ai_model: AiModelMetadata
) -> bool:
    """Populate hyperparameters dictionary entries on ai_AIPackage, the
    parameter count among them; return whether the count was written."""
    items = [
        (str(key), _hyperparameter_text(val))
        for key, val in ai_model.hyperparameters.items()
    ]
    count = _checked_parameter_count(ai_model)
    if count is not None:
        kept = [item for item in items if item[0] != PARAMETER_COUNT_KEY]
        if len(kept) != len(items):
            fmt, where = _model_where(ai_model)
            emit(log, HYPERPARAMETER_CONFLICT, logging.WARNING, format=fmt, file=where)
        items = [*kept, (PARAMETER_COUNT_KEY, str(int(count)))]
    quantization = ai_model.quantization
    entries = [("quantization", quantization)] if quantization else []
    # Sorted by key: the source's own order must not change the output.
    entries += sorted(items, key=lambda item: item[0])
    if entries:
        ai_pkg.ai_hyperparameter = [
            spdx3.DictionaryEntry(key=key, value=text) for key, text in entries
        ]
    return count is not None


def _populate_ai_pkg_domains_and_safety(
    ai_pkg: spdx3.ai_AIPackage, ai_model: AiModelMetadata
) -> None:
    """Populate domain, limitations, and safety risk assessment fields."""
    combined_domains: list[str] = []
    seen_domains: set[str] = set()
    for d in list(ai_model.domain) + list(ai_model.usage.domains):
        if d not in seen_domains:
            combined_domains.append(d)
            seen_domains.add(d)
    if combined_domains:
        ai_pkg.ai_domain = combined_domains

    if ai_model.usage.limitations:
        ai_pkg.ai_limitation = "; ".join(ai_model.usage.limitations)

    if ai_model.usage.safety_risk_assessment:
        risk_val = ai_model.usage.safety_risk_assessment.lower()
        if risk_val in _SAFETY_RISK_VALUES:
            ai_pkg.ai_safetyRiskAssessment = getattr(
                spdx3.ai_SafetyRiskAssessmentType, risk_val, None
            )


def _populate_ai_pkg_io_application(
    ai_pkg: spdx3.ai_AIPackage, ai_model: AiModelMetadata
) -> None:
    """Populate informationAboutApplication JSON structure on ai_AIPackage:
    its keys singular, as every key Pitloom writes (``input``, ``output``,
    the provenance keys of the same values; owner, 2026-12-09)."""
    io_parts: dict[str, Any] = {}
    if ai_model.inputs:
        io_parts[INPUT_KEY] = ai_model.inputs
    if ai_model.outputs:
        io_parts[OUTPUT_KEY] = ai_model.outputs
    if ai_model.usage.intended_use:
        io_parts["intended_use"] = ai_model.usage.intended_use
    if ai_model.usage.unintended_use:
        io_parts["unintended_use"] = ai_model.usage.unintended_use
    if io_parts:
        ai_pkg.ai_informationAboutApplication = canonical_json(io_parts)


def finish_display_text(
    ai_model: AiModelMetadata,
    elements: Iterable[tuple[str, spdx3.Element]],
    *,
    escapes: StatementEscapes | None = None,
) -> None:
    """Escape the invisible and bidi controls in the display text of each
    of *elements*, built from *ai_model* and each labelled for the warning
    (``""`` for the model's own package), and say once which properties had
    one (``text-unsafe``), a ``statement`` or ``comment`` for each subject
    of *escapes*, the model's collector; quiet when none had."""
    changed = escaped_properties(elements, escapes=escapes)
    if changed:
        fmt, where = _model_where(ai_model)
        warn_text_unsafe(log, changed, format=fmt, file=where)


def finish_ai_package(
    ai_pkg: spdx3.ai_AIPackage,
    ai_model: AiModelMetadata,
    related: Iterable[tuple[str, spdx3.Element]] = (),
    *,
    escapes: StatementEscapes | None = None,
) -> None:
    """:func:`finish_display_text` for *ai_pkg*, built from *ai_model*, and
    the *related* elements the model brought in (its base model, its
    datasets), with *escapes*, the model's collector. Called by every
    surface once the last of them is written (the provenance ``comment``
    and Annotations included), so one model gives one warning. The
    ``spdxId`` keeps the name as resolved (its IRI percent-encodes these
    controls), so it still agrees with the registry; the artifact-metadata
    annotation keeps the model's metadata as read."""
    finish_display_text(ai_model, [("", ai_pkg), *related], escapes=escapes)


def _is_the_callers(entry: str | None) -> bool:
    """Whether *entry* is a library caller's own: a claim other than the one a
    reader recorded
    (:func:`~pitloom.core.model_format_entry.is_readers_format_claim`)."""
    claims = given_claims(entry, MODEL_FORMAT_KEY)
    return any(not is_readers_format_claim(one) for one in claims)


def package_provenance(
    ai_model: AiModelMetadata, licences: RootLicences
) -> dict[str, str]:
    """The provenance of *ai_model*'s package: its own entries with the
    name shown (:meth:`~pitloom.core.ai_metadata.AiModelMetadata.
    resolve_name`) and the claim of how Pitloom recognised its file's format
    (:func:`~pitloom.core.model_format_entry.format_entries`), unless a
    reader recorded its own claim of the format and the format still is that
    one, or a library caller gave theirs, and the claim of each of its *licences*
    (:func:`~pitloom.assemble.spdx3._license_package_claims.\
with_licence_claims`). The one provenance every
    surface writes for the package."""
    provenance = ai_model.resolve_name()[1]
    recorded = provenance.get(MODEL_FORMAT_KEY)
    if format_restated(ai_model.format_info) and not _is_the_callers(recorded):
        provenance.pop(MODEL_FORMAT_KEY, None)
    for key, entry in format_entries(ai_model.format_info).items():
        provenance.setdefault(key, entry)
    if licences.declared and not any(one.entry for one in licences.declared):
        return provenance  # with no source to name
    return with_licence_claims(provenance, licences)


def _release_time(ai_model: AiModelMetadata) -> datetime | None:
    """The model's release time as an SPDX 3 DateTime (UTC, a naive time read
    as UTC), or ``None`` when it states none or not an ISO 8601 time."""
    if not ai_model.release_time:
        return None
    parsed = iso_datetime_or_none(ai_model.release_time)
    if parsed is not None:
        return to_spdx3_datetime(parsed)
    fmt, where = _model_where(ai_model)
    emit(log, MODEL_FIELD_INVALID, logging.WARNING, format=fmt, file=where)
    return None


def _model_purl(ai_model: AiModelMetadata, digest: HexDigests | None) -> str | None:
    """A Hub model's ``pkg:huggingface`` PURL, else the model file's
    ``pkg:generic`` PURL named by its checksum. ``None`` when the source gives
    neither a repository nor a hashed file."""
    hub_id = ai_model.extra_data.get("hf.model_id")
    if isinstance(hub_id, str):
        return build_huggingface_purl(hub_id, ai_model.extra_data.get("hf.sha"))
    info = ai_model.format_info
    file_name = info.file_name
    if digest and file_name:
        if info.source_label == nfc(file_name):  # a file on disk: named in NFC
            file_name = info.source_label
        return build_generic_purl(file_name, checksum=f"sha256:{digest.sha256}")
    return None


def mint_model_id(ai_model: AiModelMetadata, doc_name: str, doc_uuid: str) -> str:
    """The next spdxId of a package named as *ai_model* is."""
    return generate_spdx_id(
        f"AIPackage-{ai_model.resolve_name()[0]}", doc_name=doc_name, doc_uuid=doc_uuid
    )


def _build_ai_package(
    ai_model: AiModelMetadata,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    entity_spdx_id: str | None = None,
    *,
    digest: HexDigests | None = None,
) -> spdx3.ai_AIPackage:
    """Build an ``ai_AIPackage`` SPDX 3 element from an :class:`AiModelMetadata`.

    *digest*, the model file's SHA-256 and SHA-512 when known, is its
    ``verifiedUsing`` (:func:`~pitloom.export.spdx3_json.file_hashes`).
    Its display text is escaped by :func:`finish_ai_package`, once its
    provenance comment is written too."""
    pkg_name, _ = ai_model.resolve_name()
    ai_pkg = spdx3.ai_AIPackage(
        spdxId=entity_spdx_id or mint_model_id(ai_model, doc_name, doc_uuid),
        name=pkg_name,
        creationInfo=creation_info,
    )

    if digest is not None:
        # A Hash of its own: never shared with the model's software_File.
        ai_pkg.verifiedUsing = file_hashes(digest)
    if ai_model.version:
        ai_pkg.software_packageVersion = ai_model.version
    release_time = _release_time(ai_model)
    if release_time:
        ai_pkg.releaseTime = release_time
    purl = _model_purl(ai_model, digest)
    if purl:
        ai_pkg.software_packageUrl = purl

    if ai_model.description:
        ai_pkg.description = ai_model.description

    type_of_model_values: list[str] = []
    if ai_model.type_of_model:
        type_of_model_values.append(ai_model.type_of_model)
    if ai_model.architecture:
        type_of_model_values.append(ai_model.architecture)
    if type_of_model_values:
        ai_pkg.ai_typeOfModel = type_of_model_values

    has_count = _populate_ai_pkg_hyperparameters(ai_pkg, ai_model)
    _populate_ai_pkg_domains_and_safety(ai_pkg, ai_model)
    _populate_ai_pkg_io_application(ai_pkg, ai_model)
    _add_external_identifiers_and_refs(ai_pkg, ai_model)

    # Provenance appends its own lines after these.
    comment = package_comment(ai_model, has_count)
    if comment:
        ai_pkg.comment = comment

    return ai_pkg
