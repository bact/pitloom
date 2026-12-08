# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PyTorch PT2 Archive metadata extractor (``.pt2``).

A PT2 Archive is what ``torch.export.save`` and the AOTInductor packager
write: a ZIP of the exported program, its weights and extra files. It is not
an ExecuTorch program (``.pte``, a FlatBuffer), which this reader does not
read.

References:
    - https://docs.pytorch.org/docs/stable/user_guide/torch_compiler/export.html

See also: :mod:`pitloom.extract.ai_model._pt2_graph` (``models/model.json``
and the weights config).
"""

from __future__ import annotations

import copy
import json
import logging
import zipfile
from collections.abc import Callable
from pathlib import Path
from zipfile import ZipFile

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    SourceMetadata,
    source_element_text,
    source_metadata,
)
from pitloom.core.canonical_json import canonical_json
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_originators import (
    ORIGINATORS_PROVENANCE_KEY,
    originator_names,
)
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.quote_source import quote_source
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.extract.ai_model._content_claims import json_pointer, record_model_claim
from pitloom.extract.ai_model._pt2_graph import (
    read_pt2_graph,
    read_pt2_parameter_count,
    warn_pt2_unread,
)
from pitloom.extract.ai_model.archive_member import (
    open_model_zip,
    read_archive_member,
    record_archive_contents,
)
from pitloom.extract.ai_model.limits import ModelLimitExceeded
from pitloom.logging_config import one_line
from pitloom.messages import (
    Line,
    emit,
)
from pitloom.messages.model_fields import (
    MODEL_FIELD_UNREADABLE,
    PT2_EXTRA_LINE,
    PT2_META_LINE,
    PT2_TAGS_LINE,
    PT2_VERSION_LINE,
)

log = logging.getLogger(__name__)

#: The member of ``extra/`` naming the author, under the archive's root.
_AUTHOR_MEMBER = "extra/author"


def _read_pt2_meta_entry(
    zf: ZipFile,
    meta_entry: str,
    label: str,
    provenance: dict[str, str],
) -> str | None:
    """The name a PT2 metadata JSON entry of *zf* states under ``name``,
    else ``model_name``, with its claim in *provenance* (read at that key
    of the member); ``None`` when it states none or cannot be read.

    Args:
        zf: Open ZipFile handle.
        meta_entry: ZIP member path to the metadata JSON file.
        label: The archive's file name, as read.
        provenance: Provenance dict updated in-place.
    """
    try:
        meta = json.loads(read_archive_member(zf, meta_entry))
        if isinstance(meta, dict):
            for key in ("name", "model_name"):
                name: str | None = meta.get(key)
                if name:
                    location = f"{meta_entry}#{json_pointer(key)}"
                    text = f"{meta_entry}.{key}"
                    record_model_claim(provenance, "name", label, location, text)
                    return name
    except ModelLimitExceeded:
        raise
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        _warn_unread(PT2_META_LINE, exc, ("name",), entry=meta_entry)
    return None


def _resolve_pt2_version(
    read_text: Callable[[str, str], str | None],
) -> tuple[str | None, str]:
    """Resolve the ``extra/`` version value, preferring ``model_version``
    over ``version``. Each candidate is read at most once -- reusing the
    result to pick the provenance key, rather than re-reading
    ``extra/model_version`` a second time, avoids logging the same read
    failure's WARNING twice."""
    version = read_text("extra/model_version", "version")
    if version is not None:
        return version, "model_version"
    return read_text("extra/version", "version"), "version"


def _warn_unread(line: Line, exc: Exception, lost: tuple[str, ...], entry: str) -> None:
    """The ``model-field-unreadable`` warning of *line* for the read of
    member *entry* that raised *exc*: the fields *lost*."""
    warn_pt2_unread(log, line, exc, lost, entry)


def _read_pt2_text(zf: ZipFile, full: str, field: str) -> str | None:
    """The stripped text of member *full*; ``None`` when empty or unreadable
    (a ``WARNING:`` for the latter). A member over the cap is not absorbed."""
    try:
        text = read_archive_member(zf, full)
        return text.decode("utf-8", errors="replace").strip() or None
    except ModelLimitExceeded:
        raise
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        _warn_unread(PT2_EXTRA_LINE, exc, (field,), entry=full)
        return None


def _detect_root_prefix(file_list: list[str]) -> str:
    """Detect a common root directory prefix from the ZIP file list.

    PT2 Archives often nest all content under a single root directory
    (the model name).  Returns that prefix with a trailing slash, or an
    empty string if the archive has no common root.

    Args:
        file_list: List of ZIP member paths.

    Returns:
        The common root prefix (e.g. ``"rich_model/"``), or ``""``.
    """
    if not file_list:
        return ""
    first = file_list[0]
    slash = first.find("/")
    if slash < 0:
        return ""
    candidate = first[: slash + 1]
    if all(f.startswith(candidate) for f in file_list):
        return candidate
    return ""


def _read_pt2_extra_files(
    zf: ZipFile,
    prefix: str,
    label: str,
    properties: dict[str, str],
    provenance: dict[str, str],
) -> tuple[str | None, str | None, str | None, str | None, list[object] | None]:
    """Read metadata from the ``extra/`` directory of a PT2 Archive.

    PT2 Archives may include individual UTF-8 files under
    ``{prefix}extra/`` carrying human-readable metadata:

    - ``name``          -> :attr:`~AiModelMetadata.name`
    - ``description``   -> :attr:`~AiModelMetadata.description`
    - ``model_version`` or ``version`` -> :attr:`~AiModelMetadata.version`
    - ``license``       -> :attr:`~AiModelMetadata.license`
    - ``author``        -> ``properties["author"]``
    - ``tags``          -> ``properties["tags"]`` (JSON array serialised as
      comma-separated string, or raw value if not JSON)

    Args:
        zf: Open ZipFile handle.
        prefix: Common root prefix (e.g. ``"rich_model/"``), or ``""``.
        label: The archive's file name, as read.
        properties: Properties dict updated in-place with ``author`` / ``tags``.
        provenance: Provenance dict updated in-place: each field's claim,
            read at its member (the whole text is the value).

    Returns:
        Tuple of ``(name, description, version, license_expr, tags)``;
        *tags* is the ``extra/tags`` list, or ``None`` when the file holds
        none or not a JSON array.
    """
    file_list = set(zf.namelist())
    name: str | None = None
    description: str | None = None
    version: str | None = None
    license_expr: str | None = None

    def _read_text(rel_path: str, field: str) -> str | None:
        full = f"{prefix}{rel_path}"
        return _read_pt2_text(zf, full, field) if full in file_list else None

    def _record(field: str, rel_path: str) -> None:
        location = f"{prefix}{rel_path}"
        record_model_claim(provenance, field, label, location, rel_path)

    name = _read_text("extra/name", "name")
    if name:
        _record("name", "extra/name")

    description = _read_text("extra/description", "description")
    if description:
        _record("description", "extra/description")

    version, version_key = _resolve_pt2_version(_read_text)
    if version:
        _record("version", f"extra/{version_key}")

    # The licence's written form changes with every licence's (wiring step 7).
    license_expr = _read_text("extra/license", "license")
    if license_expr:
        _record("license", "extra/license")

    author = _read_text(_AUTHOR_MEMBER, "properties.author")
    if author:
        properties["author"] = author
        _record("properties.author", _AUTHOR_MEMBER)

    tags: list[object] | None = None
    tags_raw = _read_text("extra/tags", "properties.tags")
    if tags_raw:
        properties["tags"], tags = _parse_pt2_tags(tags_raw)
        _record("properties.tags", "extra/tags")

    return name, description, version, license_expr, tags


def _tag_text(tag: object) -> str:
    """One ``extra/tags`` element as text: an array or an object as its
    :func:`~pitloom.core.canonical_json.canonical_json` (key order and
    number spelling fixed), anything else its
    :func:`~pitloom.core.ai_metadata.source_element_text`.

    RFC 8785 cannot write a lone surrogate (``"\\ud800"``, which
    ``json.loads`` accepts) in a string or a key, and raises
    :class:`ValueError`: a collection holding one is written from a copy with
    each escaped
    (:func:`~pitloom.core.untrusted_text.escape_lone_surrogates_in`), as a
    string tag is by :func:`~pitloom.extract.ai_model.limits.cap_and_warn`.
    *tag* itself stays as read, so that call still says so once."""
    if not isinstance(tag, (list, dict)):
        return source_element_text(tag)
    try:
        return canonical_json(tag)
    except ValueError as exc:
        reraise_internal(exc)
        return canonical_json(escape_lone_surrogates_in(copy.deepcopy(tag))[0])


def _parse_pt2_tags(tags_raw: str) -> tuple[str, list[object] | None]:
    """``(property text, list)`` of an ``extra/tags`` file: a JSON array is
    its elements' :func:`_tag_text` comma-joined, and the list itself;
    anything else is its raw text and ``None``."""
    try:
        tags = json.loads(tags_raw)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        emit(
            log,
            MODEL_FIELD_UNREADABLE,
            logging.WARNING,
            line=PT2_TAGS_LINE,
            error=one_line(exc),
            fields=("properties.tags (kept as raw string)",),
        )
        return tags_raw, None
    if isinstance(tags, list):
        return ", ".join(_tag_text(t) for t in tags), tags
    return tags_raw, None


def _read_pt2_format_version(
    zf: ZipFile, prefix: str, file_list: list[str], source: str
) -> tuple[str | None, str | None]:
    """Read the PT2 Archive's ``archive_version`` if present."""
    if f"{prefix}archive_version" in file_list:
        try:
            arch_ver = (
                read_archive_member(zf, f"{prefix}archive_version")
                .decode("utf-8", errors="replace")
                .strip()
            )
            if arch_ver:
                return arch_ver, provenance_segment(
                    source, "Field", f"{prefix}archive_version"
                )
        except ModelLimitExceeded:
            raise
        # pylint: disable-next=broad-exception-caught
        except Exception as exc:
            reraise_internal(exc)
            _warn_unread(
                PT2_VERSION_LINE,
                exc,
                ("version (archive_version fallback)",),
                entry=f"{prefix}archive_version",
            )
    return None, None


def _find_pt2_metadata_entry(
    zf: ZipFile, file_list: list[str], label: str, provenance: dict[str, str]
) -> str | None:
    """The name of the first simple PT2 metadata JSON entry stating one."""
    for meta_entry in ("METADATA.json", "metadata.json", "extra/metadata.json"):
        if meta_entry in file_list:
            name = _read_pt2_meta_entry(zf, meta_entry, label, provenance)
            if name:
                return name
    return None


# pylint: disable-next=too-many-locals
def _read_pt2_zip(
    zf: ZipFile,
    label: str,
) -> tuple[
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    dict[str, str],
    dict[str, str],
    list[dict[str, object]],
    list[dict[str, object]],
    SourceMetadata,
    str | None,
]:
    """Read metadata from a PT2 Archive ZIP of the file *label*; the last
    item is the PyTorch version that exported it."""
    source = provenance_source(label)
    file_list = zf.namelist()
    description: str | None = None
    version: str | None = None
    license_expr: str | None = None
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}

    natives = record_archive_contents(file_list, label, properties, provenance)

    prefix = _detect_root_prefix(file_list)

    # The root ``version`` file is the export schema version, not the model's:
    # it is the format version when no ``archive_version`` gives one.
    schema_version: str | None = None
    if "version" in file_list:
        schema_version = (
            read_archive_member(zf, "version").decode("utf-8", errors="replace").strip()
            or None
        )

    format_version, prov_fv = _read_pt2_format_version(zf, prefix, file_list, source)
    if prov_fv:
        provenance["format_version"] = prov_fv
    elif schema_version:
        format_version = schema_version
        provenance["format_version"] = provenance_segment(
            source, "Field", "version file"
        )

    name = _find_pt2_metadata_entry(zf, file_list, label, provenance)

    # Rich format: extra/ metadata directory (updates properties/provenance
    # in-place; returns scalar fields that may override the above).
    extra_name, extra_desc, extra_ver, extra_license, tags = _read_pt2_extra_files(
        zf, prefix, label, properties, provenance
    )
    if tags is not None:
        natives["tags"] = tags

    # extra/ values override METADATA.json when both are present.
    if extra_name:
        name = extra_name
    if extra_desc:
        description = extra_desc
    # extra/model_version is the semantic model version; always preferred.
    if extra_ver:
        version = extra_ver
    if extra_license:
        license_expr = extra_license

    # Signature inputs / outputs and torch_version from models/model.json
    # (updates provenance in place).
    graph = read_pt2_graph(zf, prefix, label, provenance)

    return (
        name,
        description,
        version,
        license_expr,
        format_version,
        properties,
        provenance,
        graph.inputs,
        graph.outputs,
        source_metadata(properties, natives),
        graph.torch_version,
    )


def read_pytorch_pt2(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a PyTorch PT2 Archive file (``.pt2``).

    A PT2 Archive is the ZIP ``torch.export.save`` writes (not an ExecuTorch
    ``.pte``). Two layout variants are supported:

    **Simple format** -- a root-level ``version`` file (the export schema
    version: ``format_info.format_version`` when there is no
    ``archive_version``, never the model's version) and optionally a
    ``METADATA.json`` with ``name`` / ``model_name``.  No pickle inspection
    is performed.

    **Rich format** -- a single root directory
    (e.g. ``model_name/``) containing:

    - ``archive_version``      -> ``format_info.format_version``
    - ``extra/name``           -> :attr:`~AiModelMetadata.name`
    - ``extra/description``    -> :attr:`~AiModelMetadata.description`
    - ``extra/model_version``  -> :attr:`~AiModelMetadata.version` (preferred)
    - ``extra/license``        -> :attr:`~AiModelMetadata.license`
    - ``extra/author``         -> ``properties["author"]``
    - ``extra/tags``           -> ``properties["tags"]``
    - ``models/model.json``    -> :attr:`~AiModelMetadata.inputs` /
      :attr:`~AiModelMetadata.outputs` (the signature's user inputs and
      outputs), ``torch_version`` -> ``format_info.framework_version``
    - ``data/weights/model_weights_config.json`` ->
      :attr:`~AiModelMetadata.parameter_count` (the sizes of every stored
      weight, parameters and buffers, a shared one once; no tensor is read)

    ``format_info.framework`` is ``pytorch``.

    Args:
        model_path: Path to a ``.pt2`` file.

    Returns:
        AiModelMetadata with available fields populated.

    Raises:
        ValueError: If the file is not a valid ZIP archive.
        pitloom.extract.ai_model.limits.ModelLimitExceeded: The archive or one
            of its members is over a bound (``open_model_zip``,
            ``read_archive_member``).
    """
    try:
        if not zipfile.is_zipfile(str(model_path)):
            raise ValueError(
                f"PT2 Archive must be a ZIP file, got: {quote_source(model_path)}"
            )
    except OSError as exc:
        raise ValueError(
            f"Failed to open PT2 Archive: {quote_source(model_path)}"
        ) from exc

    with open_model_zip(model_path) as zf:
        (
            name,
            description,
            version,
            license_expr,
            format_version,
            properties,
            provenance,
            inputs,
            outputs,
            raw,
            torch_version,
        ) = _read_pt2_zip(zf, model_path.name)
        prefix = _detect_root_prefix(zf.namelist())
        parameter_count = read_pt2_parameter_count(
            zf, prefix, model_path.name, provenance, str(model_path)
        )

    originators = originator_names(properties.get("author"))
    if originators:  # the author member's text, read as the one originator
        record_model_claim(
            provenance,
            ORIGINATORS_PROVENANCE_KEY,
            model_path.name,
            f"{prefix}{_AUTHOR_MEMBER}",
            _AUTHOR_MEMBER,
        )

    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.PYTORCH_PT2,
            format_version=format_version,
            framework="pytorch",
            framework_version=torch_version,
        ),
        name=name,
        description=description,
        version=version,
        license=license_expr,
        properties=properties,
        **raw,
        originators=originators,
        provenance=provenance,
        inputs=inputs,
        outputs=outputs,
        parameter_count=parameter_count,
    )
