# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Printing what ``spdx3-validate`` found, for ``loom validate-wheel``,
``loom fragment validate`` and ``embed-wheel --sbom --validate``: its own
text relayed one ``ERROR:`` line per text line after
:data:`~pitloom.messages._sbom_input.VALIDATOR_PREFIX`, with no code (the
words are the validator's), then one coded ``sbom-invalid`` line per
document, or ``validation-network-failed`` (``/replaced``) when the check
itself could not run.

A relayed line has its white space collapsed (a SHACL finding's tabs), a
URL's credentials masked, is cut to :data:`VALIDATOR_LINE_CHARS`
characters and escaped (:func:`~pitloom.logging_config.one_line`); a blank
line is dropped, and a finding the validator gives twice, word for word,
is said once. A path of *names* (a temporary copy) is shown as its name
wherever the validator's text names it, a validated path as given; in a
relayed line it is escaped first
(:func:`~pitloom.logging_config.escape_controls`), so a line break in a
file name cannot split the line and start the next with a level tag of its
own. A path the validator spells another way (resolved, as a ``file:``
URI, quoted) is not found, so its line break still splits the line, but
the frame before every relayed line stays. A coded line cuts a name as
every name is (:func:`~pitloom.messages._field_writers.cut_name`).

See also: :mod:`pitloom.messages._sbom_input` (the entry),
:mod:`pitloom.cli.commands.utils` (the caller).
"""

from __future__ import annotations

import http.client
import os
import re
import ssl
import urllib.error
from collections.abc import Iterable, Mapping
from typing import Final, NamedTuple

from pitloom.logging_config import escape_controls, one_line, print_error
from pitloom.messages._field_writers import cut_name
from pitloom.messages._sbom_input import (
    DOCUMENT_INVALID_LINE,
    MERGED_INVALID_LINE,
    NONE_VALIDATED_LINE,
    NOT_VALIDATED_LINE,
    SBOM_INVALID,
    VALIDATOR_PREFIX,
)
from pitloom.messages._types import Line, Message
from pitloom.messages._validation_network import (
    GIVEN_SBOM_NOT_RUN_LINE,
    GIVEN_SBOM_REPLACED_LINE,
    VALIDATION_FILE_REPLACED,
    VALIDATION_NETWORK_FAILED,
    VALIDATION_NOT_RUN_LINE,
    VALIDATION_REPLACED_LINE,
    VALIDATIONS_NOT_RUN_LINE,
    VALIDATIONS_REPLACED_LINE,
)

#: The most characters of one relayed line of the validator's text.
VALIDATOR_LINE_CHARS: Final = 1000
#: The source ``spdx3-validate`` gives the findings of the documents merged.
MERGED_SOURCE: Final = "(merged)"


#: What a download that failed raises. A plain ``OSError`` is left out: a
#: document on disk that cannot be read raises it too.
_DOWNLOAD_ERRORS: Final = (
    urllib.error.URLError,
    http.client.HTTPException,
    ConnectionError,
    TimeoutError,
    ssl.SSLError,
)


class ValidationFileReplacedError(Exception):
    """A file ``spdx3-validate`` checks with arrived and is not the SPDX one:
    nothing was checked."""


class NotRun(NamedTuple):
    """The entry of a check that did not run, with its line for one document,
    for several, and for the SBOM of ``embed-wheel --sbom``."""

    entry: Message
    one: Line
    several: Line
    given: Line


_NOT_DOWNLOADED: Final = NotRun(
    VALIDATION_NETWORK_FAILED,
    VALIDATION_NOT_RUN_LINE,
    VALIDATIONS_NOT_RUN_LINE,
    GIVEN_SBOM_NOT_RUN_LINE,
)
_REPLACED: Final = NotRun(
    VALIDATION_FILE_REPLACED,
    VALIDATION_REPLACED_LINE,
    VALIDATIONS_REPLACED_LINE,
    GIVEN_SBOM_REPLACED_LINE,
)


def validation_not_run(exc: BaseException) -> NotRun | None:
    """What is said when *exc* means that the check had not the files it needs
    (:exc:`ValidationFileReplacedError`, :func:`was_not_downloaded`); ``None``
    when it is about the document."""
    if isinstance(exc, ValidationFileReplacedError):
        return _REPLACED
    return _NOT_DOWNLOADED if was_not_downloaded(exc) else None


def was_not_downloaded(exc: BaseException) -> bool:
    """Whether *exc*, or an error it was raised from, is a download that
    failed: ``spdx3-validate`` then had no schema, shapes or context, and
    says nothing about the document."""
    seen: set[int] = set()
    error: BaseException | None = exc
    while error is not None and id(error) not in seen:
        if isinstance(error, _DOWNLOAD_ERRORS):
            return True
        seen.add(id(error))
        error = error.__cause__ or error.__context__
    return False


def _shown(text: str, names: Mapping[str, str] | None) -> str:
    """*text* with each path of *names* replaced by its name."""
    for path, name in (names or {}).items():
        text = text.replace(path, name)
    return text


def _escaped_names(text: str, names: Mapping[str, str]) -> str:
    """*text* with each path of *names* replaced by its name, escaped
    (:func:`~pitloom.logging_config.escape_controls`), in one pass: the
    longest path is tried first at each place, so a path that starts
    another is not replaced inside it, and no name is read again as a
    path."""
    paths = sorted((path for path in names if path), key=len, reverse=True)
    if not paths:
        return text
    pattern = re.compile("|".join(map(re.escape, paths)))
    return pattern.sub(lambda found: escape_controls(names[found.group()]), text)


def _with_paths(
    names: Mapping[str, str] | None, paths: Iterable[str]
) -> dict[str, str]:
    """*names*, plus each of *paths* it does not name, as given."""
    return {**{path: path for path in paths}, **(names or {})}


def relay_validator_text(
    text: str,
    *,
    names: Mapping[str, str] | None = None,
    paths: Iterable[str] = (),
) -> int:
    """Print each line of *text*, ``spdx3-validate``'s own words, as one
    ``ERROR: spdx3-validate: <line>`` line (the command frame before it),
    no code; a blank line is dropped. A path of *names*, or one of *paths*
    (the documents validated, named as given), is written escaped before
    the text is split into lines. Returns how many lines it printed."""
    printed = 0
    for line in _escaped_names(text, _with_paths(names, paths)).splitlines():
        shown = one_line(line, VALIDATOR_LINE_CHARS, ellipsis=True)
        if shown:
            print_error(VALIDATOR_PREFIX + shown)
            printed += 1
    return printed


def say_validation_findings(
    findings: Iterable[tuple[str, str, str]],
    *,
    names: Mapping[str, str] | None = None,
    per_document: bool = True,
) -> int:
    """Print *findings*, each ``(source, kind, message)`` of
    ``spdx3-validate``'s result in the order given (a repeat of an earlier
    one dropped), as ``<source>: [<kind>] <message>`` relayed by
    :func:`relay_validator_text`, grouped by source in the order each is
    first found; after each source's findings, with *per_document*, its
    one ``sbom-invalid`` line: ``FILE=<name>: not valid SPDX 3 (N
    finding(s) above)``, or, for :data:`MERGED_SOURCE`, the documents
    merged. A source is shown as *names* names it, else as given. Returns
    the number of findings said."""
    by_source: dict[str, list[tuple[str, str]]] = {}
    for source, kind, message in dict.fromkeys(findings):
        by_source.setdefault(source, []).append((kind, message))
    said = 0
    for source, found in by_source.items():
        name = _shown(source, names)
        for kind, message in found:
            relay_validator_text(
                f"{source}: [{kind}] {message}", names=names, paths=(source,)
            )
        said += len(found)
        if not per_document:
            continue
        if source == MERGED_SOURCE:
            text = MERGED_INVALID_LINE.render({"number": len(found)})
        else:
            shown = {"file": cut_name(name), "number": len(found)}
            text = DOCUMENT_INVALID_LINE.render(shown)
        print_error(text, code=SBOM_INVALID.code)
    return said


def relay_validator_failure(
    exc: BaseException,
    *,
    names: Mapping[str, str] | None = None,
    paths: Iterable[str] = (),
) -> None:
    """Relay *exc*'s text (its class name when it has none), as
    :func:`relay_validator_text` does; nothing for a file that is not the SPDX
    one, whose text is a parser's on a page nobody asked for."""
    if not isinstance(exc, ValidationFileReplacedError):
        relay_validator_text(str(exc) or type(exc).__name__, names=names, paths=paths)


def say_validator_failure(
    exc: BaseException,
    *,
    file: str | os.PathLike[str] | None = None,
    names: Mapping[str, str] | None = None,
    paths: Iterable[str] = (),
) -> None:
    """Print why ``spdx3-validate`` could not validate: *exc*'s text by
    :func:`relay_validator_failure` (*names* and *paths*, with *file*, as it
    takes them), then one ``sbom-invalid`` line, or
    ``validation-network-failed`` (:func:`validation_not_run`), naming the
    document *file* (as *names* names it), or, with ``None`` (several
    documents), the documents."""
    given = (*paths, os.fspath(file)) if file is not None else tuple(paths)
    relay_validator_failure(exc, names=names, paths=given)
    one, several, entry = NOT_VALIDATED_LINE, NONE_VALIDATED_LINE, SBOM_INVALID
    not_run = validation_not_run(exc)
    if not_run is not None:
        entry, one, several, _ = not_run
    if file is None:
        text = several.render({})
    else:
        text = one.render({"file": cut_name(_shown(os.fspath(file), names))})
    print_error(text, code=entry.code)


def say_given_sbom_not_run(exc: BaseException, file: str | os.PathLike[str]) -> None:
    """Print that the SBOM *file* of ``embed-wheel --sbom --validate`` was not
    checked, for *exc* or its cause, and that no wheel was written."""
    entry, _, _, given = validation_not_run(exc.__cause__ or exc) or _NOT_DOWNLOADED
    print_error(given.render({"file": file}), code=entry.code)
