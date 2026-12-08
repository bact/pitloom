# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PyTorch classic format metadata extractor (.pt, .pth).

References:
    - https://docs.pytorch.org/docs/stable/notes/serialization.html
    - https://www.loc.gov/preservation/digital/formats/fdd/fdd000644.shtml
"""

from __future__ import annotations

import ast
import dataclasses
import io
import logging
from pathlib import Path
from typing import IO, Any
from zipfile import ZipFile

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    SourceMetadata,
    source_metadata,
)
from pitloom.core.claim import PARSED, TECHNIQUE_FORMAT_SIGNATURE
from pitloom.core.installed_tool import installed_tool
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import LegacyForm, record_legacy_claim
from pitloom.core.provenance import provenance_source
from pitloom.core.quote_source import quote_source
from pitloom.extract.ai_model import archive_member
from pitloom.extract.ai_model._content_claims import (
    content_source,
    measured_claim,
    model_claim,
)
from pitloom.extract.ai_model._pickle_bounds import first_pickle
from pitloom.extract.ai_model.archive_member import (
    open_archive_member,
    open_model_zip,
    record_archive_contents,
)
from pitloom.extract.ai_model.limits import ModelLimitExceeded, ModelOverCap
from pitloom.extract.stderr_capture import capture_stderr
from pitloom.logging_config import one_line
from pitloom.messages import (
    RELAY_EXTRA,
    Line,
    emit,
)
from pitloom.messages.files import Cap
from pitloom.messages.model_fields import (
    FICKLING_PARSE_LINE,
    FICKLING_WALK_LINE,
    MODEL_FIELD_UNREADABLE,
    PICKLE_MEMBER_LINE,
)

log = logging.getLogger(__name__)


def _dotted_name(node: Any) -> str | None:
    """Extract dotted identifier from an AST Name or Attribute node."""
    if isinstance(node, ast.Name):
        return str(node.id)
    if isinstance(node, ast.Attribute):
        parent = _dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else str(node.attr)
    return None


# What of fickling's own stderr output a warning quotes.
_FICKLING_STDERR_CHARS = 200
#: What comes before fickling's own words on stderr, relayed as they are.
FICKLING_PREFIX = "fickling: "


def _constructed_class(call: ast.Call) -> str | None:
    """The class *call* instantiates: ``Cls()``, ``Cls.__new__(Cls)``
    (protocol 2+) or ``_reconstructor(Cls, ...)`` (protocols 0 and 1);
    ``None`` unless its final component is title-case."""
    name = _dotted_name(call.func)
    if name is None:
        return None
    head, _, last = name.rpartition(".")
    if last == "__new__" and head:
        name = head
    elif last == "_reconstructor" and call.args:
        name = _dotted_name(call.args[0])
    if name and name.rsplit(".", 1)[-1][:1].isupper():
        return name
    return None


#: The variable fickling's AST assigns the unpickled object to.
_RESULT_VARIABLE = "result"


def _top_class(pickled: Any) -> str | None:
    """The class of the pickle's top-level object.

    Follows fickling's ``result`` assignment through variable aliases to the
    call that built the object. ``None`` when that object is not a class
    instance (a plain ``dict``, a tensor, a class itself) -- a class built
    deeper in the pickle names a part, not the whole.
    """
    values: dict[str, ast.expr] = {}
    for stmt in pickled.ast.body:
        if (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
        ):
            values.setdefault(stmt.targets[0].id, stmt.value)
    node = values.get(_RESULT_VARIABLE)
    seen: set[str] = set()
    while isinstance(node, ast.Name) and node.id not in seen:
        seen.add(node.id)
        node = values.get(node.id)
    if isinstance(node, ast.Call):
        return _constructed_class(node)
    return None


#: What a pickle that fickling could not read leaves unset.
_TYPE_ONLY = ("type_of_model",)


def _warn_type_unread(line: Line, exc: Exception) -> None:
    """The ``model-field-unreadable`` warning of *line* for fickling's
    *exc*: no ``type_of_model``."""
    emit(
        log,
        MODEL_FIELD_UNREADABLE,
        logging.WARNING,
        line=line,
        error=one_line(exc),
        fields=_TYPE_ONLY,
    )


def _bounded_pickle(pkl_file: IO[bytes]) -> bytes | None:
    """The first pickle of *pkl_file*, verified bounded; ``None`` (with a
    warning) when it is not a well-formed pickle.

    An archive member arrives already bounded
    (:func:`~pitloom.extract.ai_model.archive_member.open_archive_member`), so
    only a raw pickle file can run past
    :data:`archive_member.MAX_ARCHIVE_MEMBER_BYTES` here.

    Raises:
        ModelLimitExceeded: Too many opcodes, a decimal number over
            :data:`~pitloom.extract.ai_model._pickle_bounds.MAX_PICKLE_DECIMAL_DIGITS`
            digits, or no complete pickle within
            :data:`archive_member.MAX_ARCHIVE_MEMBER_BYTES`.
    """
    limit = archive_member.MAX_ARCHIVE_MEMBER_BYTES
    data = pkl_file.read(limit + 1)
    try:
        return first_pickle(data[:limit])
    except ValueError as exc:
        reraise_internal(exc)
        if len(data) > limit:
            raise ModelOverCap(Cap(limit, "byte", "first-pickle")) from None
        _warn_type_unread(FICKLING_PARSE_LINE, exc)
        return None


def _fickling_get_top_class(pkl_file: IO[bytes]) -> str | None:
    """Use fickling to safely extract the top-level class name from a pickle.

    Returns the class of the pickle's top-level object (see
    :func:`_top_class`), or ``None`` if fickling is not installed or the
    class cannot be determined.  Never executes the pickle.

    Only the first pickle of *pkl_file*, at most
    :data:`~pitloom.extract.ai_model.archive_member.MAX_ARCHIVE_MEMBER_BYTES`
    and :data:`~pitloom.extract.ai_model._pickle_bounds.MAX_PICKLE_OPCODES`
    opcodes, reaches fickling (see :func:`_bounded_pickle`). What fickling
    writes to stderr is held back and summarised in one warning.

    Raises:
        ModelLimitExceeded: The pickle is over a bound.
    """
    try:
        # pylint: disable-next=import-outside-toplevel
        from fickling.fickle import Pickled
    except ImportError:
        return None

    pickle_bytes = _bounded_pickle(pkl_file)
    if pickle_bytes is None:
        return None

    failure: tuple[Line, Exception] | None = None
    type_of_model: str | None = None
    with capture_stderr() as sink:
        try:
            pkl = Pickled.load(io.BytesIO(pickle_bytes))
        # pylint: disable-next=broad-exception-caught
        except Exception as exc:
            reraise_internal(exc)
            failure = (FICKLING_PARSE_LINE, exc)
        else:
            try:
                type_of_model = _top_class(pkl)
            # pylint: disable-next=broad-exception-caught
            except Exception as exc:
                reraise_internal(exc)
                failure = (FICKLING_WALK_LINE, exc)
    if failure is not None:
        _warn_type_unread(*failure)
    if sink.text().strip():
        _relay_fickling_stderr(sink.text())
    return type_of_model


def _relay_fickling_stderr(text: str) -> None:
    """One ``WARNING:`` of what fickling wrote to stderr, *text*, after
    :data:`FICKLING_PREFIX`: its own words, on one line, a URL's credentials
    masked, cut to :data:`_FICKLING_STDERR_CHARS` characters, escaped; the
    record's kind a relay (:data:`pitloom.messages.RELAY_EXTRA`)."""
    # The prefix is a constant, the text a %s argument: the shape the
    # message inventory reads as a prefixed relay.
    # pylint: disable-next=logging-not-lazy
    log.warning(
        FICKLING_PREFIX + "%s",
        one_line(text, _FICKLING_STDERR_CHARS),
        extra=RELAY_EXTRA,
    )


def _record_top_class(
    provenance: dict[str, str], label: str, member: str | None
) -> None:
    """Record that ``type_of_model`` is the top-level class of the pickle
    *member* of the archive *label* (``None``: the file itself is the
    pickle), parsed by fickling, which runs none of it."""
    claim, _ = model_claim("type_of_model", label, member)
    claim = dataclasses.replace(claim, method=PARSED, tool=installed_tool("fickling"))
    text = f"{member} (fickling)"
    if member is None:
        text = "raw pickle (fickling)"
    record_legacy_claim(provenance, claim, LegacyForm(field=text))


def _read_pytorch_zip(
    zf: ZipFile,
    label: str,
) -> tuple[str | None, dict[str, str], SourceMetadata, dict[str, str], str | None]:
    """Read metadata from a classic ZIP-based PyTorch archive.

    Args:
        zf: Open ZipFile handle.
        label: The archive's file name, as read.

    Returns:
        Tuple of (type_of_model, properties, raw_metadata, provenance,
        the pickle member read or ``None``). The claim of the type is the
        caller's to record, after the read.
    """
    source = provenance_source(label)
    file_list = zf.namelist()
    type_of_model: str | None = None
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}

    natives = record_archive_contents(file_list, label, properties, provenance)

    # Inspect archive/data.pkl safely via fickling.
    pkl_entry = next(
        (n for n in file_list if n.endswith("/data.pkl") or n == "data.pkl"),
        None,
    )
    if pkl_entry is not None:
        try:
            type_of_model = _fickling_get_top_class(open_archive_member(zf, pkl_entry))
        except ModelLimitExceeded:
            raise
        # pylint: disable-next=broad-exception-caught
        except Exception as exc:
            reraise_internal(exc)
            emit(
                log,
                MODEL_FIELD_UNREADABLE,
                logging.WARNING,
                line=PICKLE_MEMBER_LINE,
                entry=pkl_entry,
                name=source,
                error=one_line(exc),
                fields=_TYPE_ONLY,
            )

    return (
        type_of_model,
        properties,
        source_metadata(properties, natives),
        provenance,
        pkl_entry,
    )


def read_pytorch(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a classic PyTorch model file (``.pt``, ``.pth``).

    Most modern PyTorch files are ZIP archives.  This extractor inspects the
    archive structure without executing any code, then optionally uses
    ``fickling`` for safe pickle inspection to determine the top-level class
    name (``type_of_model``).

    Supported variants:

    - **ZIP archive** (``.pt`` / ``.pth``): Contains ``archive/data.pkl``;
      class name extracted via fickling if available.
    - **Raw pickle** (old format): inspected via fickling without execution.

    .. warning::
        Raw pickle files can execute arbitrary code when loaded with
        ``pickle.load``.  This extractor never calls ``pickle.load``; it uses
        fickling's AST-based parser which is safe by design.

    Args:
        model_path: Path to a ``.pt`` or ``.pth`` file.

    Returns:
        AiModelMetadata with available fields populated.

    Raises:
        ValueError: If the file cannot be opened.
        pitloom.extract.ai_model.limits.ModelLimitExceeded: The file is over a
            bound.
    """
    # pylint: disable-next=import-outside-toplevel
    import zipfile

    label = model_path.name
    framework = "pytorch"
    type_of_model: str | None = None
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}

    try:
        is_zip = zipfile.is_zipfile(str(model_path))
    except OSError:
        is_zip = False

    if not is_zip:
        # Old-style raw pickle -- use fickling for safe, non-executing inspection.
        properties["format_detail"] = "raw pickle"
        # Told from the file's first bytes: no ZIP archive.
        record_legacy_claim(
            provenance,
            measured_claim(
                "properties.format_detail",
                content_source(label),
                TECHNIQUE_FORMAT_SIGNATURE,
            ),
            LegacyForm(field="raw pickle format"),
        )
        try:
            with model_path.open("rb") as fh:
                type_of_model = _fickling_get_top_class(fh)
        except OSError as exc:
            # The file itself couldn't be opened (not just a single field
            # failing to extract) -- same "Raises: ValueError" contract
            # every sibling extractor (hdf5.py, numpy.py, ...) honours.
            raise ValueError(
                f"Failed to read PyTorch file {quote_source(model_path)}: {exc}"
            ) from exc
        # After the read: a failure to name the tool is not the file's.
        if type_of_model:
            _record_top_class(provenance, label, None)
        raw = source_metadata(properties)
        return AiModelMetadata(
            format_info=AiModelFormatInfo(
                file_name=model_path.name,
                model_format=AiModelFormat.PYTORCH,
                framework=framework,
            ),
            type_of_model=type_of_model,
            properties=properties,
            **raw,
            provenance=provenance,
        )

    try:
        with open_model_zip(model_path) as zf:
            type_of_model, properties, raw, provenance, member = _read_pytorch_zip(
                zf, model_path.name
            )
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError(
            f"Failed to read PyTorch file {quote_source(model_path)}: {exc}"
        ) from exc
    # After the read: a failure to name the tool is not the file's.
    if type_of_model:
        _record_top_class(provenance, label, member)

    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.PYTORCH,
            framework=framework,
        ),
        type_of_model=type_of_model,
        properties=properties,
        **raw,
        provenance=provenance,
    )
