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
from typing import IO, Any, NamedTuple
from zipfile import ZipFile

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim import PARSED, TECHNIQUE_FORMAT_SIGNATURE
from pitloom.core.installed_tool import installed_tool
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_keys import property_key
from pitloom.core.provenance import provenance_source
from pitloom.core.quote_source import quote_source
from pitloom.core.source_metadata import SourceMetadata, source_metadata
from pitloom.extract.ai_model import archive_member
from pitloom.extract.ai_model._content_claims import (
    content_source,
    model_claim,
    record_measured_claim,
)
from pitloom.extract.ai_model._pickle_bounds import first_pickle
from pitloom.extract.ai_model.archive_member import (
    open_archive_member,
    open_model_zip,
    record_archive_contents,
)
from pitloom.extract.ai_model.coined_words import RAW_PICKLE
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


class _Read(NamedTuple):
    """What a read of a PyTorch file gives."""

    type_of_model: str | None
    properties: dict[str, str]
    raw: SourceMetadata
    provenance: dict[str, str]
    #: The pickle member read; ``None``: none, or the file is the pickle.
    member: str | None


#: What opens a ZIP archive: a local file header, or (an archive with no
#: member, as an empty ``np.savez`` writes) the end-of-central-directory
#: record. The header check of :mod:`pitloom.extract.ai_model.reader` admits
#: every ZIP format's suffix by them too.
ZIP_SIGNATURES = (b"PK\x03\x04", b"PK\x05\x06")
#: The pickle opcode PROTO and the protocols ``torch.save`` can write after
#: it (a raw pickle ``.pt`` opens with both).
PICKLE_PROTO_OPCODE = 0x80
PICKLE_PROTOCOLS = range(2, 6)


def opens_zip(opening: bytes) -> bool:
    """Whether *opening*, a file's first bytes, is a ZIP signature: the
    file is a ZIP container, whole or not (``zipfile.is_zipfile`` looks for
    the end record instead, which a cut file lacks)."""
    return opening[: len(ZIP_SIGNATURES[0])] in ZIP_SIGNATURES


def opens_pickle(opening: bytes) -> bool:
    """Whether *opening*, a file's first bytes, is a pickle's PROTO opcode
    with a protocol from 2 to 5."""
    return (
        len(opening) >= 2
        and opening[0] == PICKLE_PROTO_OPCODE
        and opening[1] in PICKLE_PROTOCOLS
    )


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
    claim = model_claim("type_of_model", label, member)
    claim = dataclasses.replace(claim, method=PARSED, tool=installed_tool("fickling"))
    record_claim(provenance, claim)


def _read_pytorch_zip(zf: ZipFile, label: str) -> _Read:
    """Read metadata from a classic ZIP-based PyTorch archive.

    Args:
        zf: Open ZipFile handle.
        label: The archive's file name, as read.

    Returns:
        What was read (:class:`_Read`). The claim of the type is the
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

    return _Read(
        type_of_model,
        properties,
        source_metadata(properties, natives),
        provenance,
        pkl_entry,
    )


def _read_raw_pickle(fh: IO[bytes], label: str) -> _Read:
    """Read the PyTorch file *label*, open as *fh*, that opens as a pickle
    (:func:`opens_pickle`): an old-style raw pickle, inspected by fickling,
    which runs none of it. The claim of the type is the caller's to record,
    after the read.

    Raises:
        OSError: The file cannot be read.
        pitloom.extract.ai_model.limits.ModelLimitExceeded: The pickle is
            over a bound.
    """
    properties: dict[str, str] = {"format_detail": RAW_PICKLE}
    provenance: dict[str, str] = {}
    # Told from the file's first bytes: a pickle's PROTO opcode.
    record_measured_claim(
        provenance,
        property_key("format_detail"),
        content_source(label),
        TECHNIQUE_FORMAT_SIGNATURE,
    )
    fh.seek(0)
    type_of_model = _fickling_get_top_class(fh)
    return _Read(
        type_of_model, properties, source_metadata(properties), provenance, None
    )


def read_pytorch(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a classic PyTorch model file (``.pt``, ``.pth``).

    Most modern PyTorch files are ZIP archives.  This extractor inspects the
    archive structure without executing any code, then optionally uses
    ``fickling`` for safe pickle inspection to determine the top-level class
    name (``type_of_model``).

    Supported variants:

    - **ZIP archive** (``.pt`` / ``.pth``): Contains ``archive/data.pkl``;
      class name extracted via fickling if available. Told by its first
      bytes (:func:`opens_zip`), so a cut archive fails as a broken ZIP.
    - **Raw pickle** (old format): a file opening with a protocol 2..5
      PROTO opcode (:func:`opens_pickle`), ``format_detail`` ``raw
      pickle``; inspected via fickling without execution.

    A file opening as neither is not read.

    .. warning::
        Raw pickle files can execute arbitrary code when loaded with
        ``pickle.load``.  This extractor never calls ``pickle.load``; it uses
        fickling's AST-based parser which is safe by design.

    Args:
        model_path: Path to a ``.pt`` or ``.pth`` file.

    Returns:
        AiModelMetadata with available fields populated.

    Raises:
        ValueError: If the file cannot be opened, opens as a ZIP archive
            that is not a readable one, or opens as neither a ZIP archive
            nor a pickle.
        pitloom.extract.ai_model.limits.ModelLimitExceeded: The file is over a
            bound, or its central directory is not one.
    """
    # pylint: disable-next=import-outside-toplevel
    import zipfile

    label = model_path.name
    read: _Read | None = None
    try:
        with model_path.open("rb") as fh:
            opening = fh.read(len(ZIP_SIGNATURES[0]))
            if not opens_zip(opening):
                if not opens_pickle(opening):
                    raise ValueError(
                        f"Failed to read PyTorch file {quote_source(model_path)}: "
                        "neither a ZIP archive nor a pickle"
                    )
                read = _read_raw_pickle(fh, label)
    except OSError as exc:
        # The file itself couldn't be opened (not just a single field
        # failing to extract) -- same "Raises: ValueError" contract
        # every sibling extractor (hdf5.py, numpy.py, ...) honours.
        raise ValueError(
            f"Failed to read PyTorch file {quote_source(model_path)}: {exc}"
        ) from exc

    if read is None:
        try:
            with open_model_zip(model_path) as zf:
                read = _read_pytorch_zip(zf, label)
        except (OSError, zipfile.BadZipFile) as exc:
            raise ValueError(
                f"Failed to read PyTorch file {quote_source(model_path)}: {exc}"
            ) from exc
    type_of_model, properties, raw, provenance, member = read
    # After the read: a failure to name the tool is not the file's.
    if type_of_model:
        _record_top_class(provenance, label, member)
    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=label,
            model_format=AiModelFormat.PYTORCH,
            framework="pytorch",
        ),
        type_of_model=type_of_model,
        properties=properties,
        **raw,
        provenance=provenance,
    )
