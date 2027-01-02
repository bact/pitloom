# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Per-file SPDX header tag parsing and content-type detection.

Two independent, pure functions, no filesystem I/O of their own -- callers
supply already-read bytes:

- :func:`parse_file_header` reads a file's leading comment block (a Python
  script decoded as Python reads it, any other file as UTF-8;
  :func:`read_file_header` warns of one that is not text) for
  ``SPDX-FileCopyrightText``/``SPDX-FileContributor``/``SPDX-FileType``/
  ``SPDX-License-Identifier`` tags
  (https://spdx.github.io/spdx-spec/v2.3.1-dev/file-tags/), falling back
  to a bare ``Copyright (c) ...`` line when no SPDX tag is present.
  Deterministic, first-party (reads the project's own files) --
  distinct from :func:`guess_content_type`, which is Pitloom's own
  detection applied to bytes/filename, not a claim the file itself makes.
- :func:`guess_content_type` detects a real IANA media type via ``magika``
  (optional dependency, ``pitloom[content-type]``) when installed, falling
  back to a stdlib ``mimetypes`` filename-extension guess. Independent of
  ``SPDX-FileType`` -- never used to derive ``software_primaryPurpose``
  (see ``working-docs/implementation/file-headers.md`` for why the two are kept
  apart).
- :func:`resolve_content_type_override` matches a file's distribution
  path against a project-configured
  ``[[tool.pitloom.content-type.override]]`` table, pre-empting
  :func:`guess_content_type` for a match -- a deterministic,
  alternative to detection, the SBOM author's own statement, for files
  the project author already knows the content type of.
- :func:`require_magika_available` raises when ``magika`` isn't
  installed -- called once, up front, when
  ``[tool.pitloom.content-type] detector = "magika"`` is explicitly
  configured, so a misconfigured project fails immediately rather than
  after silently degrading every file's ``contentType``.
"""

from __future__ import annotations

import fnmatch
import logging
import mimetypes
import re
from codecs import BOM_UTF8
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, BinaryIO, Final

from pitloom.core.content_type_config import ContentTypeOverride
from pitloom.core.content_type_failures import ContentTypeFailures
from pitloom.core.internal_error import reraise_internal
from pitloom.core.masked_cut import MASKED_AHEAD, masked_start
from pitloom.core.model_format_recognition import BY_SIGNATURE
from pitloom.core.optional_libraries import MAGIKA, import_failed, not_installed
from pitloom.extract._usage_parse import decode_text, python_encoding
from pitloom.logging_config import one_line
from pitloom.messages import emit
from pitloom.messages.files import warn_file_unreadable
from pitloom.messages.libraries import LIBRARY_UNUSABLE, LIBRARY_UNUSABLE_CONTENT_LINE

log = logging.getLogger(__name__)

#: Bound the header scan to the leading region of a file, whichever limit
#: is hit first -- bounds cost regardless of file size.
_HEADER_SCAN_MAX_BYTES = 4096
_HEADER_SCAN_MAX_LINES = 30

# Strips common comment-syntax markers from a line without any per-language
# awareness: "#"/shebang "#!", "//", "/*"/"/**", a lone "*" (Java-doc
# continuation lines), "<!--". Matched at the start of the (already
# whitespace-trimmed) line.
_COMMENT_PREFIX_RE = re.compile(r"^\s*(?:#!|#|//|/\*+|\*/?|<!--)\s*")
# Strips a trailing block-comment/HTML-comment closer, when present.
_COMMENT_SUFFIX_RE = re.compile(r"\s*(?:\*/|-->)\s*$")

# SPDX tags are case-sensitive per spec; matched against the exact
# canonical casing only.
_SPDX_COPYRIGHT_TAG_RE = re.compile(r"^SPDX-FileCopyrightText:\s*(.+?)\s*$")
_SPDX_CONTRIBUTOR_TAG_RE = re.compile(r"^SPDX-FileContributor:\s*(.+?)\s*$")
_SPDX_FILETYPE_TAG_RE = re.compile(r"^SPDX-FileType:\s*(.+?)\s*$")
_SPDX_LICENSE_TAG_RE = re.compile(r"^SPDX-License-Identifier:\s*(.+?)\s*$")

# Fallback for files that predate SPDX tagging, in a file's comment header.
# Not copyright_notices.COPYRIGHT_NOTICE_LINE_RE: that one reads a whole
# licence file, this one a source file's leading comments.
_BARE_COPYRIGHT_RE = re.compile(r"^Copyright\s+(?:\(c\)|©)?\s*\S.*$", re.IGNORECASE)
#: What marks a line as one the scan reads a header from, in ASCII: after
#: what _COMMENT_PREFIX_RE strips, an ``SPDX-`` tag or a copyright line. An
#: undecodable line with one is a header lost, one without states none.
_HEADER_MARK_RE = re.compile(
    rb"\s*(?:#!|#|//|/\*+|\*/?|<!--)?\s*(?:SPDX-|(?i:copyright))"
)
#: One line of a head, with what ends it (``\r\n``, ``\r`` or ``\n``), so a
#: character the end of the line cuts reads as invalid, not as cut short.
_LINE_RE = re.compile(rb"[^\r\n]*(?:\r\n|\r|\n)?")

# magika labels that mean "no real determination", worth falling back to
# mimetypes rather than trusting -- an empty file's "inode/x-empty" and a
# low-confidence "application/octet-stream" are both technically an
# answer, but not a useful content type for an SBOM.
_MAGIKA_INCONCLUSIVE_LABELS = frozenset({"unknown", "empty"})

#: The type of a binary file of no more specific type.
BINARY_TYPE: Final = "application/octet-stream"
#: The method of a type told by the signature of a model format.
FORMAT_SIGNATURE_METHOD: Final = "format_signature"


@dataclass(frozen=True)
class FileHeaderMetadata:
    """Facts read from a single file's own leading comment header.

    Every field is the file's own stated claim (SPDX role ``declared``) --
    nothing here is inferred or detected. ``file_type`` is the raw
    ``SPDX-FileType:`` tag value, untranslated; mapping it to SPDX 3's
    ``SoftwarePurpose`` vocabulary is an assembly-layer concern, not
    this module's -- this stays a pure text-header parser with no SPDX3
    model knowledge.
    """

    copyright_text: str | None = None
    #: ``"spdx_tag"`` or ``"bare_copyright_line"`` -- which source
    #: produced ``copyright_text``, so callers can pick the right
    #: provenance ``Field:`` string.
    copyright_source: str | None = None
    file_contributors: list[str] = field(default_factory=list)
    file_type: str | None = None
    spdx_license_identifier: str | None = None


@dataclass
class _HeaderBuilder:
    copyright_text: str | None = None
    copyright_source: str | None = None
    file_contributors: list[str] = field(default_factory=list)
    file_type: str | None = None
    spdx_license_identifier: str | None = None

    def build(self) -> FileHeaderMetadata | None:
        if (
            self.copyright_text is None
            and not self.file_contributors
            and self.file_type is None
            and self.spdx_license_identifier is None
        ):
            return None
        return FileHeaderMetadata(
            copyright_text=self.copyright_text,
            copyright_source=self.copyright_source,
            file_contributors=list(self.file_contributors),
            file_type=self.file_type,
            spdx_license_identifier=self.spdx_license_identifier,
        )


def _strip_comment_markers(line: str) -> str:
    """Strip leading/trailing comment-syntax markers, return the remainder."""
    stripped = _COMMENT_PREFIX_RE.sub("", line)
    stripped = _COMMENT_SUFFIX_RE.sub("", stripped)
    return stripped.strip()


def _find_bare_copyright(lines: list[str]) -> str | None:
    """Find a fallback bare copyright line in comment-stripped lines."""
    for raw_line in lines:
        stripped = _strip_comment_markers(raw_line)
        if stripped and _BARE_COPYRIGHT_RE.match(stripped):
            return stripped
    return None


def _parse_header_line(
    stripped: str,
    meta: _HeaderBuilder,
) -> None:
    """Parse a single comment-stripped line into _HeaderBuilder."""
    if meta.copyright_text is None:
        match = _SPDX_COPYRIGHT_TAG_RE.match(stripped)
        if match:
            meta.copyright_text = match.group(1)
            meta.copyright_source = "spdx_tag"
            return

    if meta.file_type is None:
        match = _SPDX_FILETYPE_TAG_RE.match(stripped)
        if match:
            meta.file_type = match.group(1)
            return

    if meta.spdx_license_identifier is None:
        match = _SPDX_LICENSE_TAG_RE.match(stripped)
        if match:
            meta.spdx_license_identifier = match.group(1)
            return

    match = _SPDX_CONTRIBUTOR_TAG_RE.match(stripped)
    if match:
        meta.file_contributors.append(match.group(1))


def _cut_line(text: str, raw: bytes, rest: bytes, encoding: str) -> str:
    """*text*, what a head's last line *raw* decodes to: a header line's not
    cut inside a credential (:mod:`pitloom.core.masked_cut`), as *rest*, what
    follows the head, goes on with it."""
    if raw.endswith((b"\n", b"\r")) or not _HEADER_MARK_RE.match(raw):
        return text
    line = raw + rest.splitlines()[0]
    return masked_start(line.decode(encoding, "replace"), len(text))


def _header_lines(head: bytes, *, python: bool, rest: bytes) -> list[str]:
    """The first :data:`_HEADER_SCAN_MAX_LINES` non-blank lines of *head*,
    each decoded alone: a *python* script's in :func:`python_encoding` (its
    coding cookie applies to the whole file), any other file's as UTF-8; a
    leading UTF-8 byte-order mark dropped. A line that is not text of the
    encoding is left out. *rest*: what follows *head* in a longer file; a
    character the last line's bytes only begin is left out (:func:`_cut_line`).

    Raises:
        UnicodeDecodeError: One of those lines starts, after a comment
            marker, with ``SPDX-`` or ``copyright`` (any letter case) and is
            not text of the encoding:
            a header the file states could not be read (its position in
            *head*).
    """
    encoding = python_encoding(head) if python else "utf-8"
    start = len(BOM_UTF8) if encoding == "utf-8" and head.startswith(BOM_UTF8) else 0
    lines: list[str] = []
    for match in _LINE_RE.finditer(head, start):
        if len(lines) >= _HEADER_SCAN_MAX_LINES:
            break
        raw = match[0]
        if not raw.strip():
            continue
        final = not (rest and match.end() == len(head))
        try:
            text = decode_text(raw, encoding, final=final)
        except UnicodeDecodeError as exc:
            if _HEADER_MARK_RE.match(raw):
                # Where in *head*, not in the line.
                exc.object = head
                exc.start += match.start()
                exc.end += match.start()
                raise
            lines.append("")  # one of the lines read, though unreadable
            continue
        if not final:
            text = _cut_line(text, raw, rest, encoding)
        lines.extend(part for part in text.splitlines() if part.strip())
    return [line for line in lines[:_HEADER_SCAN_MAX_LINES] if line]


def parse_file_header(data: bytes, python: bool = False) -> FileHeaderMetadata | None:
    """Parse SPDX-File* tags (and a bare copyright fallback) from *data*,
    the bytes of a file, line by line (:func:`_header_lines`; *python*: the
    file is a Python script). A binary head (a null byte) has no header.

    Raises:
        UnicodeDecodeError: A line read that holds a header mark is not
            text of its encoding: no header is recorded.
    """
    head = data[:_HEADER_SCAN_MAX_BYTES]
    if b"\x00" in head:
        return None
    rest = data[len(head) : len(head) + MASKED_AHEAD]
    lines = _header_lines(head, python=python, rest=rest)

    meta = _HeaderBuilder()
    for raw_line in lines:
        stripped = _strip_comment_markers(raw_line)
        if stripped:
            _parse_header_line(stripped, meta)

    if meta.copyright_text is None:
        bare = _find_bare_copyright(lines)
        if bare is not None:
            meta.copyright_text = bare
            meta.copyright_source = "bare_copyright_line"

    return meta.build()


def read_file_header(
    data: bytes, distribution_path: str, file: str
) -> FileHeaderMetadata | None:
    """:func:`parse_file_header` of *data*, a Python script's when
    *distribution_path* names one; ``None`` and one ``WARNING:`` naming
    *file* (``file-unreadable/not-utf8``, or ``/not-declared-encoding`` for
    the encoding a cookie names) for a header that is not text of its
    encoding."""
    python = distribution_path.endswith(".py")
    try:
        return parse_file_header(data, python)
    except UnicodeDecodeError as exc:
        warn_file_unreadable(
            log, exc, file=file, use="for its file header", by_cookie=python
        )
        return None


@lru_cache(maxsize=1)
def _get_magika() -> Any:
    """Build (and cache) a single ``Magika`` instance for process lifetime.

    ``Magika()`` loads an ONNX inference session -- expensive enough that
    re-creating it per file (once per call to :func:`guess_content_type`)
    would multiply the ~5ms/file cost this feature is gated on. Returns
    the exception raised when ``magika`` cannot be imported or cannot start
    (its model file is gone), cached the same way so the failure isn't
    retried on every call either.
    """
    try:
        # pylint: disable-next=import-outside-toplevel
        from magika import Magika

        return Magika()
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        return exc


def _warn_unusable_magika(exc: BaseException) -> None:
    """Say once a process that an installed ``magika`` failed to import or start
    (``library-unusable``), content types falling back to the extension; a
    ``magika`` that is not installed is absent data, quiet."""
    if not not_installed(MAGIKA, exc):
        emit(
            log,
            LIBRARY_UNUSABLE,
            logging.WARNING,
            line=LIBRARY_UNUSABLE_CONTENT_LINE,
            once="library-unusable:magika",
            module=MAGIKA.module,
            error=one_line(exc),
            requirement=MAGIKA.spec,
        )


def require_magika_available() -> None:
    """Raise the ``library-missing`` error
    (:class:`~pitloom.messages.CodedImportError`, ``library-unusable`` for an
    installed one) when ``magika`` isn't importable.

    Called once, up front (not per file), when
    ``[tool.pitloom.content-type] detector = "magika"`` is explicitly
    configured -- the config author demanded ``magika`` specifically, so
    silently degrading every file's ``contentType`` to the extension
    guess (as ``"auto"`` would) would hide that the SBOM's content types
    are lower-quality than requested.
    """
    found = _get_magika()
    if isinstance(found, BaseException):
        raise import_failed(MAGIKA, found) from found


def _opens_binary_model(data: bytes, filename: str) -> bool:
    """Whether *data* opens with the signature of a binary model format, as
    Pitloom's own reader tells it. A model named only by its suffix, or whose
    format is text (OpenVINO's XML), does not; nor does a text that spells a
    printable signature (GGUF, ``TFL3``): it has no NUL."""
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.ai_model.format_recognition import recognise_model_format

    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from pitloom.extract.ai_model.reader import SNIFF_BYTES

    header = data[:SNIFF_BYTES]
    if b"\0" not in header:
        return False
    found = recognise_model_format(header, filename)
    return found is not None and found.rule == BY_SIGNATURE


def _type_by_magika(
    magika: Any, data: bytes, filename: str, whole: BinaryIO | None
) -> tuple[str, str] | None:
    """What :func:`guess_content_type` returns for *data* and *whole* by the
    ``Magika`` instance *magika*, ``None`` when its answer is inconclusive."""
    if whole is None:
        output = magika.identify_bytes(data).output
    else:
        output = magika.identify_stream(whole).output
    if not output.mime_type or output.label in _MAGIKA_INCONCLUSIVE_LABELS:
        return None
    if output.is_text and _opens_binary_model(data, filename):
        return BINARY_TYPE, FORMAT_SIGNATURE_METHOD
    return output.mime_type, "magika"


def _detect_by_magika(
    data: bytes,
    filename: str,
    failures: ContentTypeFailures,
    named: str,
    whole: BinaryIO | None,
) -> tuple[str, str] | None:
    """:func:`_type_by_magika`, ``None`` too when ``magika`` cannot be used
    or raises on *data*, which *failures* gets as *named*."""
    magika_instance = _get_magika()
    if isinstance(magika_instance, BaseException):
        _warn_unusable_magika(magika_instance)
        return None
    try:
        return _type_by_magika(magika_instance, data, filename, whole)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        failures.add(named, exc)
        return None


def guess_content_type(
    data: bytes,
    filename: str,
    method: str = "auto",
    failures: ContentTypeFailures | None = None,
    named: str | None = None,
    whole: BinaryIO | None = None,
) -> tuple[str | None, str | None]:
    """Detect a real IANA media type for *data*, independent of any tag.

    *whole* is the open file *data* is only the first chunk of:
    ``magika`` seeks in it and reads its two ends, so a file of any size is
    told without holding it.

    *method* is ``"auto"`` (default), ``"magika"``, or ``"extension"``.
    Unless *method* is ``"extension"``, tries ``magika`` (byte-content-based
    ML detection) first, falling back to a stdlib ``mimetypes``
    filename-extension guess when ``magika`` isn't installed, raises on
    *data*, or its result is inconclusive -- ``"auto"`` and ``"magika"`` behave
    identically here; the difference between them is enforced by
    :func:`require_magika_available`, called separately, once, before
    any file is scanned. ``"extension"`` skips ``magika`` entirely.
    A text type ``magika`` gives a binary model, whose format it may not know
    (Safetensors, GGUF), is not taken: the model's signature makes it
    :data:`BINARY_TYPE`.
    A file ``magika`` raises on is added to *failures* as *named* (else
    *filename*), for the caller to say; without *failures* it is said here.
    Returns ``(mime_type, method)`` where ``method`` is ``"magika"``,
    :data:`FORMAT_SIGNATURE_METHOD` or ``"extension_guess"``, or
    ``(None, None)`` when neither resolves.
    This is Pitloom's own determination (SPDX role ``detected``) --
    never derived from, or used to derive,
    ``SPDX-FileType``/``software_primaryPurpose``.
    """
    if method != "extension":
        found = ContentTypeFailures() if failures is None else failures
        detected = _detect_by_magika(data, filename, found, named or filename, whole)
        if failures is None:
            found.say()
        if detected is not None:
            return detected

    guessed_mime_type, _encoding = mimetypes.guess_type(filename)
    if guessed_mime_type:
        return guessed_mime_type, "extension_guess"
    return None, None


def resolve_content_type_override(
    distribution_path: str, overrides: tuple[ContentTypeOverride, ...]
) -> ContentTypeOverride | None:
    """Return the first *overrides* entry whose ``pattern`` matches
    *distribution_path*, or ``None`` when none do.

    Patterns are plain shell-glob syntax matched via
    :func:`fnmatch.fnmatchcase` -- always case-sensitive, unlike plain
    :func:`fnmatch.fnmatch` (which case-normalises via
    ``os.path.normcase``, a no-op on POSIX but lowercasing on Windows) --
    so the same pattern behaves identically on every platform regardless
    of the host filesystem's own case-sensitivity. Matched against
    *distribution_path*, the file's full POSIX-style canonical in-package
    path (the same string that becomes the ``software_File``'s own
    ``name`` in the generated SBOM). ``*`` matches any characters,
    including ``/`` -- so ``vendor/*`` matches everything under
    ``vendor/``, not just its direct children; there is no
    ``.gitignore``-style negation or directory-boundary distinction.
    First match wins, in configuration order.
    """
    for override in overrides:
        if fnmatch.fnmatchcase(distribution_path, override.pattern):
            return override
    return None
